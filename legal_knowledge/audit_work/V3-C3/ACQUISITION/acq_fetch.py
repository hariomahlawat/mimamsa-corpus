"""Polite, auditable scoped fetcher for the C3 acquisition (stdlib only).

Rules enforced here (CLAUDE.md crawler rules):
  * allow-list: hosts read from config/sources.yaml `allowed_hosts` lines (no other host is ever contacted; redirects off the
    list are refused)
  * robots.txt obeyed per host: 200 -> parsed; 404 -> none exists, allowed; 5xx/unreachable -> disallow, UNLESS the host is in
    ROBOTS_UNAVAILABLE_ALLOWED (India Code only: the documented, owner-approved exception in config/sources.yaml)
  * at most one request per MIN_DELAY seconds per host (default 2.0), including robots.txt and metadata/API requests
  * generic User-Agent, no contact e-mail, no From header
  * every request logged: time (UTC), method, URL, status, bytes, purpose, note
  * raw bytes stored by sha256 under RAW_DIR (outside the repository); nothing is written to Git by this module
  * no login, no CAPTCHA handling, no paywall; a 401/403/CAPTCHA response ends that item (caller records the reason)
"""
from __future__ import annotations

import csv
import hashlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path

USER_AGENT = "Mimamsa-Corpus/0.1 (research collection of public military-law texts)"
MIN_DELAY = 2.0
ROBOTS_UNAVAILABLE_ALLOWED = {"indiacode.gov.in", "www.indiacode.gov.in"}
import os
RAW_DIR = Path(os.environ.get("MIMAMSA_ACQ_RAW", "./acq_raw"))  # raw bytes named by sha256; keep outside Git
MAX_BYTES = 200 * 1024 * 1024


def allowed_hosts(config_path: Path) -> set[str]:
    hosts: set[str] = set()
    for line in config_path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*allowed_hosts:\s*\[(.*?)\]", line)
        if m:
            hosts |= {h.strip() for h in m.group(1).split(",") if h.strip()}
    return hosts


class Refused(Exception):
    pass


class Fetcher:
    def __init__(self, config_path: Path, log_path: Path):
        self.hosts = allowed_hosts(config_path)
        self.log_path = log_path
        self.last: dict[str, float] = {}
        self.robots: dict[str, tuple[str, urllib.robotparser.RobotFileParser | None]] = {}
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        if not log_path.exists():
            with open(log_path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(["time_utc", "method", "url", "status", "bytes", "purpose", "note"])

    def _log(self, method, url, status, nbytes, purpose, note=""):
        with open(self.log_path, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([datetime.now(timezone.utc).isoformat(timespec="seconds"), method, url, status, nbytes, purpose, note])

    def _wait(self, host):
        d = MIN_DELAY - (time.monotonic() - self.last.get(host, -1e9))
        if d > 0:
            time.sleep(d)
        self.last[host] = time.monotonic()

    def _raw(self, url, purpose, accept="*/*"):
        host = urllib.parse.urlsplit(url).hostname
        if host not in self.hosts:
            raise Refused(f"host {host} not on the allow-list")
        self._wait(host)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None

        opener = urllib.request.build_opener(NoRedirect)
        try:
            with opener.open(req, timeout=60) as r:
                body = r.read(MAX_BYTES + 1)
                return r.status, dict(r.headers), body, None
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location") if e.code in (301, 302, 303, 307, 308) else None
            body = b"" if loc else e.read(200000)
            return e.code, dict(e.headers), body, loc
        except Exception as e:  # network/TLS error
            return 0, {}, b"", f"{type(e).__name__}: {e}"[:200]

    def robots_ok(self, url) -> tuple[bool, str]:
        sp = urllib.parse.urlsplit(url)
        host = sp.hostname
        if host not in self.robots:
            ru = f"{sp.scheme}://{host}/robots.txt"
            st, h, body, err = self._raw(ru, "robots.txt")
            self._log("GET", ru, st, len(body), "robots.txt", err or "")
            if st == 200:
                rp = urllib.robotparser.RobotFileParser()
                rp.parse(body.decode("utf-8", "replace").splitlines())
                self.robots[host] = ("parsed", rp)
            elif st == 404:
                self.robots[host] = ("none", None)
            elif host in ROBOTS_UNAVAILABLE_ALLOWED and (st >= 500 or st == 0):
                self.robots[host] = ("exception_allow", None)
            else:
                self.robots[host] = (f"disallow(status {st})", None)
        kind, rp = self.robots[host]
        if kind == "parsed":
            return rp.can_fetch(USER_AGENT, url), kind
        if kind in ("none", "exception_allow"):
            return True, kind
        return False, kind

    def get(self, url, purpose, accept="*/*", hops=0):
        ok, why = self.robots_ok(url)
        if not ok:
            self._log("GET", url, "SKIPPED", 0, purpose, f"robots: {why}")
            raise Refused(f"robots/{why}")
        st, h, body, extra = self._raw(url, purpose, accept)
        if st in (301, 302, 303, 307, 308) and extra:
            nxt = urllib.parse.urljoin(url, extra)
            self._log("GET", url, st, 0, purpose, f"redirect to {nxt}")
            if hops >= 4:
                raise Refused("too many redirects")
            return self.get(nxt, purpose, accept, hops + 1)
        self._log("GET", url, st, len(body), purpose, extra if isinstance(extra, str) and st == 0 else h.get("Content-Type", ""))
        return st, h, body

    def save(self, body: bytes) -> tuple[str, Path]:
        sha = hashlib.sha256(body).hexdigest()
        p = RAW_DIR / sha
        if not p.exists():
            p.write_bytes(body)
        return sha, p
