"""Read research files at the pinned research commit without copying them into this folder.

Order: the V3-FABLE folder in the working tree if it is present and byte-identical to the pinned commit; otherwise
`git show <commit>:<path>`. Read-only. Returns None when neither is available (callers skip, never guess).
"""
from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path

COMMIT = "9eb55bd5d0d8c6b27fec474bb0a355561a0c59b1"
ROOT = "legal_knowledge/audit_work/V3-FABLE/"
REPO = Path(__file__).resolve().parents[5]

MANIFESTS = ("pilot_arrest_custody", "pilot_hearing_of_charge", "pilot_summary_court_martial", "stage_admin_discharge",
             "stage_civil_offences_concurrent", "stage_court_of_inquiry", "stage_evidence_safeguards",
             "stage_limitation_jurisdiction", "stage_post_trial", "stage_summary_powers")
FAMILIES = ("F03", "F04", "F05", "F06", "F11", "F12")


@lru_cache(maxsize=None)
def read_bytes(rel: str, commit: str = COMMIT) -> bytes | None:
    try:
        return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{ROOT}{rel}"], capture_output=True, check=True,
                              timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def manifest_path(stage: str) -> str:
    return f"M_manual/{stage}/candidates.json"


def family_path(fam: str) -> str:
    return f"C_validation/judicial_families/{fam}.json"


def materialise(rels: list[str], dest: Path, commit: str = COMMIT) -> bool:
    """Write the named research files under dest (a scratch directory outside the repo). False if any is unavailable."""
    for rel in rels:
        b = read_bytes(rel, commit)
        if b is None:
            return False
        p = dest / ROOT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    return True
