"""R2-ACQ controlled acquisition helper (owner decisions B4, C1, C2 of 2026-12-10).

Extends the C4 R4 helper (V3-C4/ACQUISITION_R4/tools/acquire_r4.py; its controls are inherited unchanged:
HTTPS only, allow-list from config/sources.yaml, blocked hosts, robots.txt obeyed, >= 2 s per host, backoff
4/8/16/32 s, max 5 tries, config User-Agent with no From header and no e-mail, TLS verification on with the
pinned egazette intermediates, login/CAPTCHA detection, request cap, disk floor, storage by sha256 with a
provenance JSON). Added here:

  * every response's FULL header set, the request headers sent, md5 and sha256 of the body, and the redirect
    chain are written to responses.jsonl (one line per request, robots.txt included);
  * redirects are never followed automatically; `--follow` follows a 3xx hop only if the Location passes the
    same allow-list / scope check, and every hop is logged;
  * C1 item scopes: an archive.org storage node may be contacted only for the exact path
    /<n>/items/<identifier>/<file> of an item in config sources.archive.item_scopes, and only on a node that
    archive.org's metadata API named for that item in this run (state: archive_nodes). Downloads are checked
    against the pinned md5 and size;
  * C2 form post-backs: `post` sends an application/x-www-form-urlencoded POST (ASP.NET post-back) with the
    session cookies kept for that host (cookie jar in <root>/cookies/, never committed). Any page that looks
    like a CAPTCHA or login is flagged STOP_LOGIN_OR_CAPTCHA and the caller must stop that source.

    python -I acquire_r2.py --root <DATA>/v3-fable/acquisition/r2-acq-2026-12-10 --config <REPO>/config/sources.yaml \
        get|dry <url> --target ID --purpose robots|discovery|document [--accept MIME] [--follow] [--note TEXT]
    python -I acquire_r2.py ... post <url> --form <json file> --target ID --purpose discovery [--note TEXT]
"""
from __future__ import annotations

import argparse
import hashlib
import http.cookiejar
import json
import pathlib
import re
import shutil
import ssl
import sys
import time
from urllib.parse import urljoin, urlsplit

import httpx
import yaml

HERE = pathlib.Path(__file__).resolve().parent
R4_TOOLS = HERE.parents[3] / "V3-C4" / "ACQUISITION_R4" / "tools"
sys.path.insert(0, str(R4_TOOLS))
import acquire_r4 as R4  # noqa: E402

MIN_DELAY = 2.5          # a little slower than the 2.0 s floor
MAX_REQUESTS = 150
NODE_RE = re.compile(r"^(ia\d+\.us|dn\d+\.(ca|us|eu))\.archive\.org$")
CAPTCHA_RE = re.compile(rb"(captcha|type=[\"']password[\"']|sign in to continue|login required|txtPassword|txtUserName)", re.I)
R4.MIN_DELAY = MIN_DELAY
R4.MAX_REQUESTS = MAX_REQUESTS


def load_scopes(config: pathlib.Path) -> dict[tuple[str, str], dict]:
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    out = {}
    for s in cfg["sources"]["archive"].get("item_scopes", []) or []:
        out[(s["identifier"], s["file"])] = s
    return out


class Run(R4.Run):
    def __init__(self, root: pathlib.Path, config: pathlib.Path):
        super().__init__(root, config)
        self.scopes = load_scopes(config)
        self.st.setdefault("archive_nodes", {})
        self.resp_path = root / "responses.jsonl"
        (root / "cookies").mkdir(exist_ok=True)

    # ---------------------------------------------------------------- scope
    def scope_for(self, url: str):
        """Return the item scope if url is an in-scope storage-node path, else None."""
        p = urlsplit(url)
        m = re.match(r"^/\d+/items/([^/]+)/([^/]+)$", p.path)
        if not m or p.query:
            return None
        return self.scopes.get((m.group(1), m.group(2)))

    def check(self, url: str) -> str | None:
        p = urlsplit(url)
        h = (p.hostname or "").lower()
        if p.scheme == "https" and NODE_RE.match(h) and not any(h == b or h.endswith("." + b) for b in self.blocked):
            sc = self.scope_for(url)
            if sc is None:
                return "REFUSED_NODE_PATH_NOT_IN_ITEM_SCOPE"
            if h not in self.st["archive_nodes"].get(sc["identifier"], []):
                return "REFUSED_NODE_NOT_NAMED_BY_ITEM_METADATA"
            return None
        return super().check(url)

    def register_archive_metadata(self, identifier: str, body: bytes) -> dict:
        """Record the nodes that archive.org's metadata API names for an in-scope item."""
        if not any(k[0] == identifier for k in self.scopes):
            raise SystemExit(f"REFUSED: {identifier} is not in archive.item_scopes")
        md = json.loads(body)
        nodes = sorted({n for n in (md.get("server"), md.get("d1"), md.get("d2")) if n and NODE_RE.match(n)})
        self.st["archive_nodes"][identifier] = nodes
        self.save()
        files = {f["name"]: f for f in md.get("files", [])}
        return {"identifier": identifier, "dir": md.get("dir"), "nodes": nodes, "is_dark": md.get("is_dark"),
                "files": {k: {"md5": v.get("md5"), "size": v.get("size"), "format": v.get("format")}
                          for k, v in files.items() if k.lower().endswith(".pdf")}}

    # ---------------------------------------------------------------- cookies
    def _jar_path(self, host: str) -> pathlib.Path:
        return self.root / "cookies" / f"{host}.txt"

    def _jar(self, host: str) -> http.cookiejar.LWPCookieJar:
        jar = http.cookiejar.LWPCookieJar(str(self._jar_path(host)))
        if self._jar_path(host).exists():
            jar.load(ignore_discard=True, ignore_expires=True)
        return jar

    # ---------------------------------------------------------------- one request
    def _once(self, url: str, mode: str, note: str, method: str = "GET", form: dict | None = None,
              accept: str | None = None, referer: str | None = None):
        host = urlsplit(url).hostname.lower()
        if self.st["count"] >= MAX_REQUESTS:
            raise SystemExit("REFUSED: request cap reached")
        wait = MIN_DELAY - (time.time() - self.st["last"].get(host, 0))
        if wait > 0:
            time.sleep(wait)
        t = R4.now()
        self.st["count"] += 1
        self.st["last"][host] = time.time()
        self.save()
        jar = self._jar(host)
        headers = {"User-Agent": self.defaults["user_agent"]}
        if accept:
            headers["Accept"] = accept
        if referer:
            headers["Referer"] = referer
        verify = R4.egazette_ctx() if host == "egazette.gov.in" else R4.certifi.where()
        sent = {}
        try:
            with httpx.Client(follow_redirects=False, timeout=90.0, verify=verify, headers=headers, cookies=jar) as c:
                req = c.build_request(method, url, data=form)
                sent = {k: v for k, v in req.headers.items() if k.lower() != "cookie"}
                sent["cookie_names"] = sorted(c.cookies.keys())
                r = c.send(req, stream=True)
                body = b""
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > R4.MAX_BYTES:
                        raise ValueError("larger than 200 MB cap")
                r.close()
                status, rh = r.status_code, [(k, v) for k, v in r.headers.multi_items()]
                for ck in c.cookies.jar:
                    jar.set_cookie(ck)
                jar.save(ignore_discard=True, ignore_expires=True)
        except (httpx.HTTPError, ValueError, ssl.SSLError, OSError) as e:
            self.st["last"][host] = time.time(); self.save()
            err = f"{type(e).__name__}: {str(e)[:200]}"
            self.log([t, mode, url, "", "", "", "", "", "", err, note])
            self._resp({"utc_time": t, "method": method, "url": url, "error": err, "request_headers": sent, "note": note})
            return t, None, None, None, err
        self.st["last"][host] = time.time(); self.save()
        self._resp({"utc_time": t, "method": method, "url": url, "status": status, "response_headers": rh,
                    "request_headers": sent, "form_fields": sorted(form) if form else None, "bytes": len(body),
                    "sha256": hashlib.sha256(body).hexdigest(), "md5": hashlib.md5(body).hexdigest(), "note": note})
        return t, status, {k.lower(): v for k, v in rh}, body, None

    def _resp(self, row: dict):
        with self.resp_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True) + "\n")

    def fetch(self, url, mode, note, method="GET", form=None, accept=None, referer=None):
        for attempt in range(1, R4.MAX_TRIES + 1):
            t, status, headers, body, err = self._once(url, mode, note if attempt == 1 else f"{note} [retry {attempt}]",
                                                       method, form, accept, referer)
            transient = (err is not None and "CERTIFICATE_VERIFY_FAILED" not in err) or (status is not None and (status >= 500 or status == 429))
            if not transient or attempt == R4.MAX_TRIES or method == "POST":
                return t, status, headers, body, err, attempt
            if err is None:
                self.log([t, mode, url, status, len(body), headers.get("content-type", ""),
                          hashlib.sha256(body).hexdigest(), "", headers.get("location", ""), "transient; retrying", note])
            time.sleep(R4.BACKOFF * 2 ** (attempt - 1))
        return t, status, headers, body, err, R4.MAX_TRIES

    # ---------------------------------------------------------------- public
    def get(self, url, target, purpose, note, dry=False, method="GET", form=None, accept=None, follow=False, referer=None):
        chain = []
        for hop in range(6):
            res = self._get1(url, target, purpose, note if hop == 0 else f"{note} [redirect hop {hop}]",
                             dry, method if hop == 0 else "GET", form if hop == 0 else None, accept, referer)
            chain.append({k: res.get(k) for k in ("url", "status", "location")})
            loc = res.get("location")
            if not (follow and loc and res["status"].startswith("HTTP_3")):
                res["redirect_chain"] = chain
                return res
            url = urljoin(url, loc)
            bad = self.check(url)
            if bad:
                res["redirect_chain"] = chain + [{"url": url, "status": bad}]
                res["status"] = f"REDIRECT_{bad}"
                return res
        res["redirect_chain"] = chain
        return res

    def _get1(self, url, target, purpose, note, dry, method, form, accept, referer):
        bad = self.check(url)
        if bad:
            if not dry:
                self.log([R4.now(), purpose, url, "", "", "", "", "", "", bad, f"target={target}; {note}; not sent"])
            return {"status": bad, "url": url}
        if dry:
            return {"status": "WOULD_FETCH" if method == "GET" else "WOULD_POST", "url": url, "target": target, "purpose": purpose}
        free = shutil.disk_usage(self.root).free
        if free < R4.DISK_FLOOR:
            raise SystemExit(f"REFUSED: disk floor ({free} bytes free)")
        ok, rdesc = self.robots_decision(url)
        if not ok:
            self.log([R4.now(), purpose, url, "", "", "", "", "", "", "robots.txt disallows", f"target={target}; {note}"])
            return {"status": "ROBOTS_DISALLOWED", "url": url, "robots": rdesc}
        t, status, headers, body, err, tries = self.fetch(url, purpose, f"target={target}; {note}", method, form, accept, referer)
        if err:
            return {"status": "NETWORK_ERROR", "url": url, "error": err, "tries": tries, "robots": rdesc}
        host = urlsplit(url).hostname.lower()
        ctype = headers.get("content-type", "")
        sha, md5 = hashlib.sha256(body).hexdigest(), hashlib.md5(body).hexdigest()
        saved, flag = "", ""
        if status == 200 and not body.startswith(b"%PDF-") and CAPTCHA_RE.search(body[:400000]):
            flag = "STOP_LOGIN_OR_CAPTCHA"
        if status == 200 and not flag:
            ext = "pdf" if body.startswith(b"%PDF-") else R4.EXT.get(ctype.split(";")[0].strip().lower(), "bin")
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
                prov = {"target_id": target, "source_url": url, "method": method, "retrieved_at": t, "sha256": sha,
                        "md5": md5, "size": len(body), "content_type": ctype, "http_status": status,
                        "response_headers": headers, "robots": rdesc, "tries": tries,
                        "user_agent": self.defaults["user_agent"], "stored_as": saved, "note": note,
                        "raw_never_modified": True}
                sc = self.scope_for(url) if NODE_RE.match(host) else None
                if sc:
                    prov["item_scope"] = sc
                    prov["pinned_md5_match"] = md5 == sc["md5"]
                    prov["pinned_size_match"] = len(body) == int(sc["size"])
                pp = prov_dir / f"{sha}.json"
                if pp.exists():
                    old = json.loads(pp.read_text())
                    old["other_sightings"] = old.get("other_sightings", []) + [prov]
                    pp.write_text(json.dumps(old, indent=1))
                else:
                    pp.write_text(json.dumps(prov, indent=1))
        meta_note = (f"target={target}; {note}; method={method}; md5={md5}; etag={headers.get('etag','')}; "
                     f"last_modified={headers.get('last-modified','')}; content_length={headers.get('content-length','')}; "
                     f"content_md5={headers.get('content-md5','')}")
        self.log([t, purpose, url, status, len(body), ctype, sha, saved, headers.get("location", ""), flag, meta_note])
        return {"status": flag or f"HTTP_{status}", "url": url, "sha256": sha, "md5": md5, "bytes": len(body),
                "content_type": ctype, "saved": saved, "location": headers.get("location", ""), "retrieved_at": t,
                "tries": tries, "robots": rdesc, "requests_so_far": self.st["count"],
                "headers": {k: headers.get(k) for k in ("etag", "last-modified", "content-length", "content-md5",
                                                         "content-disposition", "date", "server", "x-cache")}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, type=pathlib.Path)
    ap.add_argument("--config", required=True, type=pathlib.Path)
    ap.add_argument("cmd", choices=["get", "dry", "post"])
    ap.add_argument("url")
    ap.add_argument("--target", required=True)
    ap.add_argument("--purpose", choices=["discovery", "document"], required=True)
    ap.add_argument("--form", type=pathlib.Path)
    ap.add_argument("--accept")
    ap.add_argument("--referer")
    ap.add_argument("--follow", action="store_true")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    run = Run(a.root, a.config)
    form = json.loads(a.form.read_text(encoding="utf-8")) if a.form else None
    res = run.get(a.url, a.target, a.purpose, a.note, dry=(a.cmd == "dry"), method="POST" if a.cmd == "post" else "GET",
                  form=form, accept=a.accept, follow=a.follow, referer=a.referer)
    res.pop("robots", None)
    print(json.dumps(res))


if __name__ == "__main__":
    main()
