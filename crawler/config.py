"""Load and check config/sources.yaml, and answer host-policy questions."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config" / "sources.yaml"
IST = timezone(timedelta(hours=5, minutes=30))
PLACEHOLDER_EMAIL = "CHANGE-ME@example.org"
DOC_ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

REQUIRED_DEFAULTS = {
    "user_agent": str,
    "contact_email": str,
    "min_delay_seconds": (int, float),
    "timeout_seconds": (int, float),
    "max_retries": int,
    "backoff_base_seconds": (int, float),
    "obey_robots_txt": bool,
    "follow_offsite_links": bool,
    "quiet_hours_ist": dict,
    "max_file_mb": (int, float),
}


class ConfigError(ValueError):
    pass


@dataclass
class ConfigReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


# Hosts that must never be contacted, whatever config/sources.yaml says (compromised; C13 review F02).
# This is a code-level backstop to config blocked_hosts: removing the config entry cannot re-enable them.
NEVER_CONTACT = frozenset({"aftjabalpur.in"})


def normalise_host(host: str) -> str:
    return host.strip().lower().rstrip(".")


def url_host(url: str) -> str:
    return normalise_host(urlsplit(url).hostname or "")


@dataclass
class Config:
    raw: dict[str, Any]
    path: Path

    @property
    def defaults(self) -> dict[str, Any]:
        return self.raw["defaults"]

    @property
    def sources(self) -> dict[str, dict[str, Any]]:
        return self.raw["sources"]

    @property
    def blocked_hosts(self) -> set[str]:
        return {normalise_host(h) for h in self.raw.get("blocked_hosts", [])}

    def is_blocked_host(self, host: str) -> bool:
        """True if host, or any parent domain of it, is on blocked_hosts."""
        host = normalise_host(host)
        blocked = set(self.blocked_hosts) | NEVER_CONTACT
        return any(host == b or host.endswith("." + b) for b in blocked)

    def source(self, name: str) -> dict[str, Any]:
        try:
            return self.sources[name]
        except KeyError:
            raise ConfigError(f"unknown source {name!r}; known: {', '.join(self.sources)}") from None

    def enabled_sources(self) -> list[str]:
        return [n for n, s in self.sources.items() if s.get("enabled")]

    def allowed_hosts(self, name: str) -> set[str]:
        s = self.source(name)
        hosts = set(s.get("allowed_hosts", []))
        for court in s.get("courts", []):
            hosts.update(court.get("allowed_hosts", []))
        return {normalise_host(h) for h in hosts}

    def setting(self, name: str, key: str) -> Any:
        """Per-source override, else global default."""
        s = self.source(name)
        return s.get(key, self.defaults[key])

    def requires_https(self, name: str) -> bool:
        """True if `name` may only be fetched over HTTPS. The global `defaults.require_https` and the
        per-source `require_https` can each switch it on; a source can never switch the global rule off."""
        return bool(self.defaults.get("require_https")) or bool(self.source(name).get("require_https"))

    def download_authorised(self, name: str) -> bool:
        """False when the source is marked `download_authorised: false` (prepared configuration only)."""
        return self.source(name).get("download_authorised", True) is not False

    def is_url_allowed(self, name: str, url: str) -> tuple[bool, str]:
        """Allow-list check. Returns (allowed, reason)."""
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https"):
            return False, f"scheme {parts.scheme!r} not allowed"
        host = url_host(url)
        if not host:
            return False, "no host"
        if self.is_blocked_host(host):
            return False, f"host {host} is on blocked_hosts"
        if parts.scheme != "https" and self.requires_https(name):
            return False, f"{name} requires HTTPS (require_https: true); refused {parts.scheme}:// URL"
        if host not in self.allowed_hosts(name):
            return False, f"host {host} not in allowed_hosts for {name}"
        return True, "ok"

    def user_agent_is_placeholder(self) -> bool:
        email = self.defaults["contact_email"].strip().lower()
        return email == PLACEHOLDER_EMAIL.lower() or "@" not in email

    def in_quiet_hours(self, now: datetime | None = None) -> bool:
        """True if `now` falls in the IST window when heavy sources may run."""
        q = self.defaults["quiet_hours_ist"]
        return in_window((now or datetime.now(timezone.utc)).astimezone(IST).time(),
                         _parse_hhmm(q["start"]), _parse_hhmm(q["end"]))

    def may_run_now(self, name: str, now: datetime | None = None) -> bool:
        return not self.source(name).get("heavy") or self.in_quiet_hours(now)


def _config_urls(node: Any, path: str):
    """Yield (path, value) for every http(s) URL string anywhere in a config subtree."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _config_urls(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _config_urls(v, f"{path}[{i}]")
    elif isinstance(node, str) and node.lower().startswith(("http://", "https://")):
        yield path, node


def _parse_hhmm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def in_window(t: time, start: time, end: time) -> bool:
    if start <= end:
        return start <= t < end
    return t >= start or t < end  # window crosses midnight


def load_config(path: Path | str = DEFAULT_CONFIG) -> Config:
    path = Path(path)
    with path.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    if not isinstance(raw, dict) or "defaults" not in raw or "sources" not in raw:
        raise ConfigError(f"{path}: needs top-level 'defaults' and 'sources'")
    return Config(raw=raw, path=path)


_HEX = {"expected_sha256": 64, "expected_served_sha256": 64, "expected_md5": 32}


def pin_format_problems(doc: dict[str, Any]) -> list[str]:
    """Malformed integrity pins on a `documents` entry (a pin that cannot be checked must not pass silently)."""
    out = []
    for key, n in _HEX.items():
        v = doc.get(key)
        if v is not None and not re.fullmatch(rf"[0-9a-fA-F]{{{n}}}", str(v)):
            out.append(f"{key} must be {n} hex characters")
    v = doc.get("expected_bytes")
    if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v <= 0):
        out.append("expected_bytes must be a positive integer")
    return out


def _iter_urls(src: dict[str, Any]):
    for key in ("seeds", "benches"):
        for item in src.get(key, []) or []:
            if item.get("url"):
                yield key, item["url"]
    if src.get("base_url"):
        yield "base_url", src["base_url"]


def _iter_targets(src: dict[str, Any]):
    for key in ("targets", "also_search"):
        for item in src.get(key, []) or []:
            yield key, item


def check_config(cfg: Config) -> ConfigReport:
    """Static checks. Errors block any run; warnings are shown in dry-run."""
    r = ConfigReport()
    d = cfg.defaults
    for key, typ in REQUIRED_DEFAULTS.items():
        if key not in d:
            r.errors.append(f"defaults.{key} missing")
        elif not isinstance(d[key], typ) or (typ is int and isinstance(d[key], bool)):
            r.errors.append(f"defaults.{key} has wrong type {type(d[key]).__name__}")
    if r.errors:
        return r
    if d["min_delay_seconds"] < 1:
        r.errors.append("defaults.min_delay_seconds below 1 s is not polite")
    if not d["obey_robots_txt"]:
        r.errors.append("defaults.obey_robots_txt must be true")
    if d["follow_offsite_links"]:
        r.errors.append("defaults.follow_offsite_links must be false")
    for k in ("start", "end"):
        try:
            _parse_hhmm(d["quiet_hours_ist"][k])
        except Exception:
            r.errors.append(f"defaults.quiet_hours_ist.{k} must be HH:MM")
    if cfg.user_agent_is_placeholder():
        r.warnings.append("contact_email is still the placeholder; real runs will refuse to start")

    seen_ids: dict[str, str] = {}
    for name, src in cfg.sources.items():
        where = f"sources.{name}"
        if not isinstance(src.get("phase"), int):
            r.errors.append(f"{where}.phase must be an integer")
        for flag in ("require_https", "download_authorised"):
            if flag in src and not isinstance(src[flag], bool):
                r.errors.append(f"{where}.{flag} must be true or false")
        for i, doc in enumerate(src.get("documents") or []):
            for why in pin_format_problems(doc):
                r.errors.append(f"{where}.documents[{i}] ({doc.get('doc_id', '?')}): {why}")
        hosts = cfg.allowed_hosts(name)
        if src.get("enabled") and not hosts:
            r.errors.append(f"{where} is enabled but has no allowed_hosts")
        for h in sorted(hosts):
            if cfg.is_blocked_host(h):
                r.errors.append(f"{where}: allowed host {h} is also on blocked_hosts")
        for path, url in _config_urls(src, where):
            host = url_host(url)
            if host and cfg.is_blocked_host(host):
                r.errors.append(f"{path}: URL host {host} is on blocked_hosts")
        if "min_delay_seconds" in src and src["min_delay_seconds"] < d["min_delay_seconds"]:
            # Only a bulk-access open-data bucket may go below the floor that protects government servers.
            if not (src.get("open_data_bucket") and src["min_delay_seconds"] >= 0.1):
                r.errors.append(f"{where}.min_delay_seconds lower than the global minimum")
        for i, term in enumerate(src.get("party_terms") or []):
            try:
                re.compile(term)
            except re.error as e:
                r.errors.append(f"{where}.party_terms[{i}] is not a valid pattern: {e}")
        for key, url in _iter_urls(src):
            ok, why = cfg.is_url_allowed(name, url)
            if not ok:
                r.errors.append(f"{where}.{key}: {url}: {why}")
        for key, t in _iter_targets(src):
            did = t.get("doc_id", "")
            if not DOC_ID_RE.match(did):
                r.errors.append(f"{where}.{key}: bad doc_id {did!r}")
            if not t.get("title"):
                r.errors.append(f"{where}.{key}: {did} has no title")
            if did in seen_ids and seen_ids[did] != name:
                r.warnings.append(f"{did} is targeted by both {seen_ids[did]} and {name} (first hit wins)")
            seen_ids.setdefault(did, name)
        ru = src.get("robots_unreachable")
        r5 = src.get("robots_5xx")
        if r5 not in (None, "allow", "disallow"):
            r.errors.append(f"{where}.robots_5xx must be 'allow' or 'disallow'")
        elif r5 == "allow":
            if not str(src.get("robots_unreachable_reason") or "").strip():
                r.errors.append(f"{where}.robots_5xx: allow needs a robots_unreachable_reason")
            else:
                r.warnings.append(f"{where} has the robots-5xx exception (crawls if robots.txt answers 5xx)")
        if ru not in (None, "allow", "disallow"):
            r.errors.append(f"{where}.robots_unreachable must be 'allow' or 'disallow'")
        elif ru == "allow":
            if not str(src.get("robots_unreachable_reason") or "").strip():
                r.errors.append(f"{where}.robots_unreachable: allow needs a robots_unreachable_reason")
            else:
                r.warnings.append(f"{where} has the robots-unreachable exception "
                                  "(crawls if robots.txt cannot be fetched)")
        if src.get("enabled") and src.get("verify"):
            r.warnings.append(f"{where} is enabled but marked verify: true (unchecked against live site)")
    return r
