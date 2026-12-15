"""make_fetch_plan.py: per-transport HF revision (`FILE@REVISION`) for a successor generation at a later commit."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "specs" / "make_fetch_plan.py"
_spec = importlib.util.spec_from_file_location("make_fetch_plan_under_test", _P)
mfp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mfp)

DEFAULT = "2" * 40
LATER = "78d211362c7b41e16929c8e9497c3d5a82b6eaf6"


def test_plain_file_takes_the_canonical_revision():
    assert mfp.parse_transport_arg("a/HF_TRANSPORT_x.json", DEFAULT) == (Path("a/HF_TRANSPORT_x.json"), DEFAULT)


def test_file_at_revision_takes_its_own_revision():
    assert mfp.parse_transport_arg(f"a/HF_TRANSPORT_x.json@{LATER}", DEFAULT) == (Path("a/HF_TRANSPORT_x.json"), LATER)


@pytest.mark.parametrize("rev", ["stream-a-mkr2", "main", LATER[:8], LATER.upper(), LATER + "0", ""])
def test_branch_names_and_short_or_malformed_ids_are_refused(rev):
    with pytest.raises(SystemExit):
        mfp.parse_transport_arg(f"a/HF_TRANSPORT_x.json@{rev}", DEFAULT)
