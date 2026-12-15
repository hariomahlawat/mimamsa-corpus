"""V3 C4 R4 targeted acquisition helper (owner approval 2026-12-09; scope = C4_ACQUISITION_TARGETS_R4_2026-12-09.csv).

One polite request per invocation (plus robots.txt the first time a host is met). Run with:

    python -I acquire_r4.py --root <DATA>/v3-fable/acquisition/miml-r4-2026-12-09 --config <REPO>/config/sources.yaml \
        get <url> --target T07 --purpose discovery|document [--note TEXT]
    python -I acquire_r4.py --root ... --config ... dry <url> --target T07 --purpose ...   (no network: checks only)

Controls enforced (derived from crawler/http.py, the V3 Fable fetch_scoped.py and C13 a7net.py):
  * HTTPS only; host must be in some source's allowed_hosts in config/sources.yaml and not in blocked_hosts
    (nor a subdomain of one). Redirects are NOT followed: a 3xx is logged and returned for review.
  * robots.txt is fetched once per host and obeyed. 200 -> parsed and obeyed (Crawl-delay honoured);
    4xx -> no robots file (RFC 9309); 5xx or unreachable -> DISALLOW, except for hosts whose source in
    config/sources.yaml carries robots_5xx: allow / robots_unreachable: allow (India Code only).
  * at least 2.0 s between requests to one host (state kept on disk); timeouts / 5xx / 429 retried with
    exponential backoff (4, 8, 16, 32 s), at most 5 tries, then given up and logged.
  * User-Agent = config defaults.user_agent. No From header and no e-mail address is sent.
  * TLS verification always on. egazette.gov.in omits its Let's Encrypt intermediates; the two public
    intermediates pinned by SHA-256 in C13-A7-ACQUISITION/allowlist/egazette_intermediates.pem are added as
    lookup certificates (same fix as C13; partial chains are not accepted).
  * a response that looks like a login / CAPTCHA page is flagged STOP_LOGIN_OR_CAPTCHA and not stored as a
    document.
  * every request (robots.txt included) is appended to request_log.csv in the existing V3 Fable format
    (utc_time, mode, url, http_status, bytes, content_type, sha256, saved_as, location, error, note).
  * documents: original bytes written once to raw/<host>/<sha256>.<ext> (never modified) with
    provenance/<sha256>.json (source_url, retrieved_at, sha256, size, content-type, ETag, Last-Modified,
    Content-Length, Content-Disposition, robots decision, target id). Discovery answers go to index/<host>/.
  * hard caps: MAX_REQUESTS for the whole run, 200 MB per file, disk floor 10 GiB free on the data drive.
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime
import hashlib
import json
import pathlib
import re
import shutil
import ssl
import sys
import time
import urllib.robotparser
from urllib.parse import urlsplit

import certifi
import httpx
import yaml

HERE = pathlib.Path(__file__).resolve().parent
EGAZETTE_INTERMEDIATES = HERE.parents[2] / "C13-A7-ACQUISITION" / "allowlist" / "egazette_intermediates.pem"
EGAZETTE_PINS = {
    "13949634d99cd6fd6aa80bc034fefacceb1969feef986586713ecdbb05758d3f",  # Let's Encrypt YR1
    "072639d0b140d5bffae16ad9c3f6cc6086040621f51ee61a6d46a8915c07cf76",  # ISRG Root YR cross-signed by ISRG Root X1
}
MIN_DELAY = 2.0
MAX_TRIES = 5
BACKOFF = 4.0
MAX_REQUESTS = 150
MAX_BYTES = 200 * 1024 * 1024
DISK_FLOOR = 10 * 1024 ** 3
ROBOTS_AGENT = "Mimamsa-Corpus"
LOG_COLS = ["utc_time", "mode", "url", "http_status", "bytes", "content_type", "sha256", "saved_as", "location", "error", "note"]
EXT = {"application/pdf": "pdf", "text/html": "html", "application/xml": "xml", "text/xml": "xml",
       "application/json": "json", "application/hal+json": "json", "text/plain": "txt"}
LOGIN_RE = re.compile(rb"(captcha|type=[\"']password[\"']|sign in to continue|login required)", re.I)


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_cfg(path: pathlib.Path):
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    allowed, robots_exc = set(), set()
    for s in cfg["sources"].values():
        hosts = {h.lower() for h in s.get("allowed_hosts", [])}
        allowed |= hosts
        if s.get("robots_5xx") == "allow" and s.get("robots_unreachable") == "allow":
            robots_exc |= hosts
    blocked = {h.lower() for h in cfg.get("blocked_hosts", [])}
    return cfg["defaults"], allowed, blocked, robots_exc


def egazette_ctx() -> ssl.SSLContext:
    pem = EGAZETTE_INTERMEDIATES.read_text()
    found = {hashlib.sha256(base64.b64decode("".join(b.split()))).hexdigest()
             for b in re.findall(r"-----BEGIN CERTIFICATE-----(.+?)-----END CERTIFICATE-----", pem, re.S)}
    if found != EGAZETTE_PINS:
        raise RuntimeError("egazette intermediates file does not match the pinned SHA-256 set")
    ctx = ssl.create_default_context(cafile=certifi.where())
    ctx.load_verify_locations(str(EGAZETTE_INTERMEDIATES))
    ctx.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN
    return ctx


class Run:
    def __init__(self, root: pathlib.Path, config: pathlib.Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.defaults, self.allowed, self.blocked, self.robots_exc = load_cfg(config)
        self.log_path = root / "request_log.csv"
        self.state_path = root / "fetch_state.json"
        self.st = json.loads(self.state_path.read_text()) if self.state_path.exists() else {"count": 0, "last": {}, "robots": {}}

    def save(self):
        self.state_path.write_text(json.dumps(self.st, indent=1))

    def log(self, row):
        new = not self.log_path.exists()
        with self.log_path.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(LOG_COLS)
            w.writerow(row)

    def check(self, url: str) -> str | None:
        p = urlsplit(url)
        h = (p.hostname or "").lower()
        if p.scheme != "https":
            return "REFUSED_NOT_HTTPS"
        if any(h == b or h.endswith("." + b) for b in self.blocked):
            return "REFUSED_BLOCKED_HOST"
        if h not in self.allowed:
            return "REFUSED_HOST_NOT_ALLOW_LISTED"
        return None

    def client(self, host: str) -> httpx.Client:
        verify = egazette_ctx() if host == "egazette.gov.in" else certifi.where()
        return httpx.Client(follow_redirects=False, timeout=90.0, verify=verify,
                            headers={"User-Agent": self.defaults["user_agent"]})

    def _once(self, url: str, mode: str, note: str):
        host = urlsplit(url).hostname.lower()
        if self.st["count"] >= MAX_REQUESTS:
            raise SystemExit("REFUSED: request cap reached")
        wait = MIN_DELAY - (time.time() - self.st["last"].get(host, 0))
        if wait > 0:
            time.sleep(wait)
        t = now()
        self.st["count"] += 1
        self.st["last"][host] = time.time()
        self.save()
        try:
            with self.client(host) as c, c.stream("GET", url) as r:
                body = b""
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise ValueError("larger than 200 MB cap")
                status, headers = r.status_code, dict(r.headers)
        except (httpx.HTTPError, ValueError, ssl.SSLError, OSError) as e:
            self.st["last"][host] = time.time(); self.save()
            err = f"{type(e).__name__}: {str(e)[:200]}"
            self.log([t, mode, url, "", "", "", "", "", "", err, note])
            return t, None, None, None, err
        self.st["last"][host] = time.time(); self.save()
        return t, status, headers, body, None

    def fetch(self, url: str, mode: str, note: str):
        """GET with retries on timeout / 5xx / 429 (exponential backoff, max 5 tries)."""
        for attempt in range(1, MAX_TRIES + 1):
            t, status, headers, body, err = self._once(url, mode, note if attempt == 1 else f"{note} [retry {attempt}]")
            transient = (err is not None and "CERTIFICATE_VERIFY_FAILED" not in err) or (status is not None and (status >= 500 or status == 429))
            if not transient or attempt == MAX_TRIES:
                return t, status, headers, body, err, attempt
            # log the transient HTTP answer before retrying
            if err is None:
                self.log([t, mode, url, status, len(body), headers.get("content-type", ""),
                          hashlib.sha256(body).hexdigest(), "", headers.get("location", ""), "transient; retrying", note])
            time.sleep(BACKOFF * 2 ** (attempt - 1))
        return t, status, headers, body, err, MAX_TRIES

    def robots(self, host: str):
        rb = self.st["robots"].get(host)
        if rb is not None:
            return rb
        url = f"https://{host}/robots.txt"
        t, status, headers, body, err, _ = self.fetch(url, "robots", "robots.txt")
        d = self.root / "index" / host
        d.mkdir(parents=True, exist_ok=True)
        rb = {"fetched": t, "status": status, "error": err}
        if body is not None:
            (d / "robots.txt").write_bytes(body)
            rb["file"] = str((d / "robots.txt").relative_to(self.root))
            self.log([t, "robots", url, status, len(body), headers.get("content-type", ""), hashlib.sha256(body).hexdigest(),
                      "<DATA>/" + rb["file"].replace("\\", "/"), headers.get("location", ""), "", "robots.txt"])
        self.st["robots"][host] = rb
        self.save()
        return rb

    def robots_decision(self, url: str) -> tuple[bool, str]:
        host = urlsplit(url).hostname.lower()
        rb = self.robots(host)
        st = rb.get("status")
        if st == 200:
            txt = (self.root / rb["file"]).read_text(encoding="utf-8", errors="replace")
            if "<html" in txt[:500].lower():
                return True, "robots.txt 200 but HTML (no rules served): treated as no robots file"
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(txt.splitlines())
            ok = rp.can_fetch(ROBOTS_AGENT, url)
            return ok, "robots.txt 200 parsed; " + ("allowed" if ok else "DISALLOWED")
        if st is not None and 400 <= st < 500:
            return True, f"robots.txt HTTP {st}: no robots file (RFC 9309)"
        if host in self.robots_exc:
            return True, f"robots.txt {st or rb.get('error','unreachable')}: config exception robots_5xx/robots_unreachable=allow for this source"
        return False, f"robots.txt {st or rb.get('error','unreachable')}: DISALLOW (fail closed)"

    def get(self, url: str, target: str, purpose: str, note: str, dry: bool = False) -> dict:
        bad = self.check(url)
        if bad:
            self.log([now(), purpose, url, "", "", "", "", "", "", bad, f"target={target}; {note}; not sent"]) if not dry else None
            return {"status": bad, "url": url}
        if dry:
            return {"status": "WOULD_FETCH", "url": url, "target": target, "purpose": purpose}
        free = shutil.disk_usage(self.root).free
        if free < DISK_FLOOR:
            raise SystemExit(f"REFUSED: disk floor ({free} bytes free)")
        ok, rdesc = self.robots_decision(url)
        if not ok:
            self.log([now(), purpose, url, "", "", "", "", "", "", "robots.txt disallows", f"target={target}; {note}"])
            return {"status": "ROBOTS_DISALLOWED", "url": url, "robots": rdesc}
        t, status, headers, body, err, tries = self.fetch(url, purpose, f"target={target}; {note}")
        if err:
            return {"status": "NETWORK_ERROR", "url": url, "error": err, "tries": tries, "robots": rdesc}
        host = urlsplit(url).hostname.lower()
        ctype = headers.get("content-type", "")
        sha = hashlib.sha256(body).hexdigest()
        saved, flag = "", ""
        if status == 200 and LOGIN_RE.search(body[:200000]) and not body.startswith(b"%PDF-"):
            flag = "STOP_LOGIN_OR_CAPTCHA"
        if status == 200 and not flag:
            ext = "pdf" if body.startswith(b"%PDF-") else EXT.get(ctype.split(";")[0].strip().lower(), "bin")
            sub = "raw" if purpose == "document" else "index"
            d = self.root / sub / host
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{sha}.{ext}"
            if not p.exists():
                p.write_bytes(body)
            saved = "<DATA>/" + str(p.relative_to(self.root)).replace("\\", "/")
            if purpose == "document":
                prov_dir = self.root / "provenance"
                prov_dir.mkdir(exist_ok=True)
                prov = {"target_id": target, "source_url": url, "retrieved_at": t, "sha256": sha, "size": len(body),
                        "content_type": ctype, "http_status": status,
                        "response_headers": {k: headers.get(k) for k in ("etag", "last-modified", "content-length",
                                                                          "content-disposition", "date", "server")},
                        "robots": rdesc, "tries": tries, "user_agent": self.defaults["user_agent"],
                        "stored_as": saved, "note": note, "raw_never_modified": True}
                pp = prov_dir / f"{sha}.json"
                if pp.exists():  # same bytes from another URL / target: keep every sighting
                    old = json.loads(pp.read_text())
                    sightings = old.get("other_sightings", []) + [prov]
                    old["other_sightings"] = sightings
                    pp.write_text(json.dumps(old, indent=1))
                else:
                    pp.write_text(json.dumps(prov, indent=1))
        meta_note = f"target={target}; {note}; etag={headers.get('etag','')}; last_modified={headers.get('last-modified','')}; content_length={headers.get('content-length','')}"
        self.log([t, purpose, url, status, len(body), ctype, sha, saved, headers.get("location", ""), flag, meta_note])
        return {"status": flag or f"HTTP_{status}", "url": url, "sha256": sha, "bytes": len(body), "content_type": ctype,
                "saved": saved, "location": headers.get("location", ""), "retrieved_at": t, "tries": tries,
                "robots": rdesc, "requests_so_far": self.st["count"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("cmd", choices=["get", "dry"])
    ap.add_argument("url")
    ap.add_argument("--target", required=True)
    ap.add_argument("--purpose", choices=["discovery", "document"], required=True)
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    run = Run(a.root, a.config)
    print(json.dumps(run.get(a.url, a.target, a.purpose, a.note, dry=(a.cmd == "dry"))))


if __name__ == "__main__":
    main()
