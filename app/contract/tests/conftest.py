"""Test fixtures. The restricted-material register is always read from config/restricted_material.json.

Resolution order (no list is ever hard-coded here):
1. $MIMAMSA_RESTRICTED_MATERIAL_CONFIG, if set;
2. <repository root>/config/restricted_material.json (present once the governance branch is integrated);
3. pre-integration only: the same file read from the governance branch with `git show claude/c13-gov:config/...`.
If none is available the tests FAIL (they never skip): the exclusion rule cannot be shown to work without the register.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

CONTRACT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CONTRACT_DIR))

from mimamsa_contract.restricted import ENV_OVERRIDE, load_register, repository_root  # noqa: E402

EXAMPLES = CONTRACT_DIR / "examples"
GOV_BRANCH_REFS = ("claude/c13-gov:config/restricted_material.json", "origin/claude/c13-gov:config/restricted_material.json")


def _resolve_register_path(tmp_dir: Path) -> Path:
    env = os.environ.get(ENV_OVERRIDE)
    if env:
        return Path(env)
    repo_copy = repository_root() / "config" / "restricted_material.json"
    if repo_copy.is_file():
        return repo_copy
    data = None
    for ref in GOV_BRANCH_REFS:
        try:
            data = subprocess.run(["git", "-C", str(repository_root()), "show", ref],
                                  check=True, capture_output=True, timeout=30).stdout
            break
        except (OSError, subprocess.SubprocessError):
            continue
    if data is None:
        pytest.fail("config/restricted_material.json not found in the repository or on the governance branch; "
                    "the restricted-material tests cannot run without the register (they fail rather than skip)")
    p = tmp_dir / "restricted_material.json"
    p.write_bytes(data)
    return p


@pytest.fixture(scope="session")
def register_path(tmp_path_factory) -> Path:
    return _resolve_register_path(tmp_path_factory.mktemp("register"))


@pytest.fixture(scope="session")
def register(register_path):
    return load_register(register_path)


@pytest.fixture(autouse=True)
def _pin_register_env(register_path, monkeypatch):
    # Make every default load_register() call in the code under test use the resolved register.
    monkeypatch.setenv(ENV_OVERRIDE, str(register_path))


def load_example(name: str) -> dict:
    return json.loads((EXAMPLES / f"{name}.example.json").read_text(encoding="utf-8"))


@pytest.fixture
def example():
    return lambda name: copy.deepcopy(load_example(name))


# ---------------------------------------------------------------- C16 S4-02 differential check (always on)
def _issues(rep):
    return [(i.code, i.message, i.where, i.severity) for i in rep.issues], rep.checked_records, rep.checked_files, rep.signature_verified


def streaming_differential(real):
    """validate_bundle run twice: the in-memory reference and the streaming record path (record store on disk). The
    issue lists (code, message, location, severity, order) and the counters must be identical; the reference report is
    returned, so every existing assertion still tests the reference."""
    import tempfile

    from mimamsa_contract.recordstore import RecordStore

    def both(root, **kw):
        ref = real(root, **kw)
        if kw.get("record_store") is None:
            with tempfile.TemporaryDirectory(prefix="mimamsa-s4-") as d:
                with RecordStore(Path(d) / "records.sqlite") as store:
                    new = real(root, record_store=store, **kw)
            assert _issues(new) == _issues(ref), "streaming validation differs from the in-memory reference"
            STREAMING_COMPARED.append(str(root))
        return ref
    return both


STREAMING_COMPARED: list[str] = []


@pytest.fixture(autouse=True)
def _streaming_differential(request, monkeypatch):
    mod = request.module
    if request.node.name in ("test_sums_read_once",):   # counts SHA256SUMS reads: one call only
        return
    if getattr(mod, "validate_bundle", None) is not None and getattr(mod.validate_bundle, "__name__", "") == "validate_bundle":
        monkeypatch.setattr(mod, "validate_bundle", streaming_differential(mod.validate_bundle))
