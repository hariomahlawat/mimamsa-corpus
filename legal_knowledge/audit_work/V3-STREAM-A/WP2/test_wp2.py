"""WP-2 tests: derivative layout, successor generation id, the B01 by-hash lookup, and the LF export.

Run: python -I -m pytest -q test_wp2.py
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path[:0] = [str(HERE), str(HERE.parent / "P2"), str(REPO / "app/contract"), str(REPO / "app/kbuild")]
import build_route_b as rb  # noqa: E402
import reproduce_route_b as rr  # noqa: E402
from mimamsa_kbuild.release import c16_derivative_needs  # noqa: E402

GEN_ID = re.compile(r"^CG-[0-9]{8}-[a-z0-9-]{1,40}-[0-9a-f]{8}$")   # CORPUS_GENERATION_MANIFEST_SCHEMA pattern


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


COPY_A, COPY_B = "a" * 64, "b" * 64
TEXTS = {COPY_A: b"[[page 1]]\nalpha\n", COPY_B: b"[[page 1]]\nbeta\n[[page 2]]\n\n"}


def test_legacy_layout_names_by_source_copy():
    p = rb.derivative_paths(TEXTS, by_own_sha256=False)
    assert set(p) == {f"derivatives/aa/{COPY_A}.txt", f"derivatives/bb/{COPY_B}.txt"}
    # the defect: no file is named by the sha256 its bytes hash to (what G06, S1 and the site look up)
    assert all(Path(k).stem != sha(v) for k, v in p.items())


def test_successor_layout_names_by_own_sha256():
    p = rb.derivative_paths(TEXTS, by_own_sha256=True)
    assert len(p) == 2
    for k, v in p.items():
        s = sha(v)
        assert k == f"derivatives/{s[:2]}/{s}.txt"


def test_successor_layout_is_content_addressed():
    p = rb.derivative_paths({COPY_A: b"same", COPY_B: b"same"}, by_own_sha256=True)
    assert list(p) == [f"derivatives/{sha(b'same')[:2]}/{sha(b'same')}.txt"]


def test_build_s1_finds_successor_layout_only():
    """The central build's S1 rule: a needed derivative is fetched from <dir>/**/<sha>.txt (stem = sha256)."""
    ident = {"doc_id": "d", "source_copy": {"sha256": COPY_A}, "embedded_images": [],
             "text_derivatives": [{"derivative_text_sha256": sha(TEXTS[COPY_A])}]}
    adm = {"admission_id": "ADM-1", "supersedes_admission_id": None, "application_eligible": True,
           "subject": {"doc_id": "d", "source_copy_sha256": COPY_A},
           "gates": [{"gate_id": "G06_TEXT_DERIVATIVE_VERIFIED", "receipt": {"derivative_sha256": sha(TEXTS[COPY_A])}}]}
    need = c16_derivative_needs([ident], [adm])
    stems = lambda paths: {Path(k).stem for k in paths}  # noqa: E731
    assert not need & stems(rb.derivative_paths({COPY_A: TEXTS[COPY_A]}, by_own_sha256=False))
    assert need <= stems(rb.derivative_paths({COPY_A: TEXTS[COPY_A]}, by_own_sha256=True))


def test_successor_generation_id():
    pred = json.dumps({"corpus_generation_id": "CG-20261206-streama-c14-e4732b81"}).encode()
    g1 = rb.successor_generation_id(b"inputs", pred, "1.1.0")
    assert GEN_ID.match(g1) and g1 != "CG-20261206-streama-c14-e4732b81"
    assert g1 == rb.successor_generation_id(b"inputs", pred, "1.1.0")           # deterministic
    assert g1 != rb.successor_generation_id(b"inputs", pred, "1.2.0")           # tool version enters the id
    assert g1 != rb.successor_generation_id(b"inputs", pred + b" ", "1.1.0")    # predecessor manifest enters the id


def test_export_is_lf_git_blob(tmp_path):
    rel = "legal_knowledge/audit_work/V3-STREAM-A/P2/IMAGE_OCR_SUMMARY.json"
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    rr.export(REPO, head, tmp_path / "x")
    blob = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"HEAD:{rel}"], capture_output=True, check=True).stdout
    assert (tmp_path / "x" / rel).read_bytes() == blob and b"\r" not in blob


def test_reproduce_refuses_producer_repo_override():
    with pytest.raises(SystemExit):
        rr.main(["--repo", str(REPO), "--commit", "HEAD", "--workdir", "unused"])     # no "--" separator
