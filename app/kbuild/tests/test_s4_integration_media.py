"""C16 Stage 4 integration (#98 offline kit x #100 DELTA): release media exported for the offline test kit must carry
the DELTA bundles of G2 and G3, and `run --media` must refuse media that lacks them instead of silently falling back to
FULL imports (which would stop the journey exercising delta-applied generations). FIXTURE level; no build."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from mimamsa_kbuild import REPO

sys.path.insert(0, str(REPO / "app" / "b1" / "build"))
import c16_s3c_restore as rs  # noqa: E402


def _media(root: Path, with_delta: bool) -> Path:
    index = {}
    for seq, name in enumerate(("G1", "G2", "G3", "G4", "G5"), start=1):
        (root / name / "bundle").mkdir(parents=True)
        (root / name / "dev-trust").mkdir(parents=True)
        (root / name / "dev-trust" / "trust_list.json").write_text("{}", encoding="utf-8")
        index[name] = {"release_id": f"r{seq}", "release_sequence": seq, "expected_activation": "x",
                       "bundle": f"{name}/bundle", "trust": f"{name}/dev-trust/trust_list.json"}
        base = {"G2": ("G1", "active"), "G3": ("G2", "retained"), "G5": ("G4", "active")}.get(name)
        if with_delta and base:
            (root / name / "delta-bundle").mkdir()
            index[name]["delta"] = {"bundle": f"{name}/delta-bundle", "base": base[0], "policy": base[1]}
    (root / "releases.json").write_text(json.dumps(index), encoding="utf-8")
    return root


def test_load_media_resolves_delta_bundles(tmp_path):
    media = _media(tmp_path / "media", with_delta=True)
    rel = rs.load_media(media, tmp_path / "work")
    for name, base, policy in (("G2", "G1", "active"), ("G3", "G2", "retained"), ("G5", "G4", "active")):
        d = rel[name]["delta"]
        assert Path(d["bundle"]).is_absolute() and Path(d["bundle"]).is_dir()
        assert (d["base"], d["policy"]) == (base, policy)
    assert "delta" not in rel["G1"] and "delta" not in rel["G4"]
    assert (tmp_path / "work" / "keys" / "release-dev.key").is_file()


def test_load_media_refuses_media_without_deltas(tmp_path):
    media = _media(tmp_path / "media", with_delta=False)
    with pytest.raises(SystemExit, match="DELTA"):
        rs.load_media(media, tmp_path / "work")
