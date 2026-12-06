"""Scoped, owner-approved acquisition helper (V3 Fable, 2026-12-07).

Polite single-request fetcher. Run with:  python -I fetch_scoped.py <mode> <url> [--note TEXT]
  mode = robots   fetch <origin>/robots.txt for the URL's host, cache it, log it
  mode = index    fetch a listing / metadata index; saved under index/<host>/  (not a corpus document)
  mode = doc      fetch a document; original bytes saved unmodified under raw/<host>/<sha256>.<ext>

Rules enforced here:
  - host must be in an allowed_hosts list of config/sources.yaml and not in blocked_hosts
  - User-Agent and From are read from the config (never hard-coded here)
  - robots.txt must have been fetched for the host (mode robots) and must allow the URL
  - at least MIN_DELAY seconds between requests to one host (state kept on disk)
  - redirects are NOT followed; a redirect is logged and reported
  - TLS verification is never disabled
  - hard cap on the total number of requests for the task
Every request is appended to request_log.csv (UTC time, URL, status, bytes, content-type).
"""
import csv, hashlib, json, sys, time, datetime, pathlib, urllib.robotparser
from urllib.parse import urlsplit
import requests, yaml

ROOT = pathlib.Path(r"E:\Mimamsa-Data\v3-fable\acquisition")
CONFIG = pathlib.Path(r"E:\Dot Net Web Development\Mimamsa\.claude\worktrees\c-drive-cleanup-870c8f\config\sources.yaml")
LOG = ROOT / "request_log.csv"
STATE = ROOT / "fetch_state.json"
MIN_DELAY = 2.0
MAX_REQUESTS = 60
MAX_BYTES = 200 * 1024 * 1024
ROBOTS_AGENT = "Mimamsa-Corpus"
EXT = {"application/pdf": "pdf", "text/html": "html", "application/xml": "xml", "text/xml": "xml",
       "application/x-tar": "tar", "application/json": "json", "text/plain": "txt"}


def load_cfg():
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    allowed = set()
    for s in cfg["sources"].values():
        allowed.update(h.lower() for h in s.get("allowed_hosts", []))
    blocked = set(h.lower() for h in cfg.get("blocked_hosts", []))
    return cfg["defaults"], allowed, blocked


def state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"count": 0, "last": {}, "robots": {}}


def log_row(row):
    new = not LOG.exists()
    with LOG.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["utc_time", "mode", "url", "http_status", "bytes", "content_type", "sha256", "saved_as", "location", "error", "note"])
        w.writerow(row)


def main():
    mode, url = sys.argv[1], sys.argv[2]
    note = sys.argv[sys.argv.index("--note") + 1] if "--note" in sys.argv else ""
    defaults, allowed, blocked = load_cfg()
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https":
        sys.exit("REFUSED: https only")
    if host in blocked or any(host.endswith("." + b) for b in blocked) or host not in allowed:
        sys.exit(f"REFUSED: host not allow-listed: {host}")
    st = state()
    if st["count"] >= MAX_REQUESTS:
        sys.exit("REFUSED: request cap reached")
    origin = f"https://{host}"
    if mode == "robots":
        url = origin + "/robots.txt"
    else:
        rb = st["robots"].get(host)
        if rb is None:
            sys.exit("REFUSED: fetch robots.txt for this host first")
        if rb["status"] == 200:
            rp = urllib.robotparser.RobotFileParser()
            rp.parse((ROOT / rb["file"]).read_text(encoding="utf-8", errors="replace").splitlines())
            if not rp.can_fetch(ROBOTS_AGENT, url):
                log_row([datetime.datetime.now(datetime.timezone.utc).isoformat(), mode, url, "", "", "", "", "", "", "robots.txt disallows", note])
                sys.exit("REFUSED: robots.txt disallows this URL")
        elif not (400 <= rb["status"] < 500):
            sys.exit(f"REFUSED: robots.txt status {rb['status']} (not 200 and not 4xx) -> treated as disallow")
    wait = MIN_DELAY - (time.time() - st["last"].get(host, 0))
    if wait > 0:
        time.sleep(wait)
    headers = {"User-Agent": defaults["user_agent"], "From": defaults["contact_email"]}
    t = datetime.datetime.now(datetime.timezone.utc).isoformat()
    st["count"] += 1
    st["last"][host] = time.time()
    STATE.write_text(json.dumps(st, indent=1))
    try:
        r = requests.get(url, headers=headers, timeout=60, allow_redirects=False, stream=True)
        body = b""
        for chunk in r.iter_content(65536):
            body += chunk
            if len(body) > MAX_BYTES:
                raise RuntimeError("file larger than max_file_mb")
    except Exception as e:  # logged, never retried automatically
        log_row([t, mode, url, "", "", "", "", "", "", f"{type(e).__name__}: {str(e)[:200]}", note])
        st["last"][host] = time.time(); STATE.write_text(json.dumps(st, indent=1))
        print(json.dumps({"url": url, "error": f"{type(e).__name__}: {str(e)[:300]}", "requests_so_far": st["count"]}))
        return
    ctype = r.headers.get("content-type", "")
    sha = hashlib.sha256(body).hexdigest()
    saved = ""
    if mode == "robots":
        d = ROOT / "index" / host; d.mkdir(parents=True, exist_ok=True)
        p = d / "robots.txt"; p.write_bytes(body)
        st["robots"][host] = {"status": r.status_code, "file": str(p.relative_to(ROOT)), "fetched": t}
        saved = str(p)
    elif r.status_code == 200:
        ext = EXT.get(ctype.split(";")[0].strip().lower(), "bin")
        if body[:5] == b"%PDF-":
            ext = "pdf"
        d = ROOT / ("raw" if mode == "doc" else "index") / host
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{sha}.{ext}"
        if not p.exists():
            p.write_bytes(body)
        saved = str(p)
    st["last"][host] = time.time()
    STATE.write_text(json.dumps(st, indent=1))
    log_row([t, mode, url, r.status_code, len(body), ctype, sha, saved, r.headers.get("location", ""), "", note])
    print(json.dumps({"url": url, "status": r.status_code, "bytes": len(body), "content_type": ctype, "sha256": sha,
                      "saved": saved, "location": r.headers.get("location", ""), "retrieved_at": t,
                      "requests_so_far": st["count"]}))


if __name__ == "__main__":
    main()
