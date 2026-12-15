from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Issue:
    code: str
    message: str
    where: str = ""
    severity: str = "error"  # "error" rejects; "warning" is reported only

    def __str__(self) -> str:  # pragma: no cover - formatting only
        loc = f" [{self.where}]" if self.where else ""
        return f"{self.severity.upper()} {self.code}{loc}: {self.message}"


class MediaChanged(RuntimeError):
    """Bundle bytes read after validation are not the bytes the validated snapshot covers (fail closed)."""


@dataclass(frozen=True)
class ValidatedSnapshot:
    """The exact signed inputs one successful `validate_bundle` run checked (C16-IR97-02): the SHA256SUMS bytes the
    signature was verified over, the RELEASE.json bytes that were checksummed AND parsed, the detached signature bytes
    and the verifying key id (None for an accepted unsigned development bundle). Consumers take every identity,
    sequence, inventory and binding decision from here, never from a fresh read of the media; component files read
    later go through `read`, which checks them against these sums at the moment of use."""
    sums_bytes: bytes
    manifest_bytes: bytes
    signature_bytes: bytes | None
    signer_key_id: str | None
    entries: Mapping[str, str]

    @property
    def sums_sha256(self) -> str:
        return hashlib.sha256(self.sums_bytes).hexdigest()

    @property
    def manifest_sha256(self) -> str:
        return hashlib.sha256(self.manifest_bytes).hexdigest()

    def manifest(self) -> dict:
        """A fresh parse of the validated RELEASE.json bytes (callers may not mutate the snapshot)."""
        return json.loads(self.manifest_bytes.decode("utf-8"))

    def read(self, root, rel: str) -> bytes:
        """The bytes of bundle file `rel`, which must hash to its validated SHA256SUMS entry now."""
        want = self.entries.get(rel)
        if want is None:
            raise MediaChanged(f"{rel}: not in the validated SHA256SUMS")
        try:
            data = (Path(root) / rel).read_bytes()
        except OSError as exc:
            raise MediaChanged(f"{rel}: unreadable after validation ({type(exc).__name__})") from exc
        if hashlib.sha256(data).hexdigest() != want:
            raise MediaChanged(f"{rel}: bytes changed after validation")
        return data


@dataclass
class ValidationReport:
    issues: list[Issue] = field(default_factory=list)
    checked_records: int = 0
    checked_files: int = 0
    signature_verified: bool = False
    # set by validate_bundle only when the whole bundle validated (report.ok); see ValidatedSnapshot
    snapshot: ValidatedSnapshot | None = field(default=None, compare=False, repr=False)

    def add(self, issue: Issue) -> None:
        self.issues.append(issue)

    def extend(self, issues) -> None:
        self.issues.extend(issues)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.severity == "error"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def codes(self) -> set[str]:
        return {i.code for i in self.issues}
