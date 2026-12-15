"""R2-B7-PREP: guards of app/b1/build/v3r2_lifecycle_site.py (the corpus-scale two-generation site preparation for
the lifecycle harness). Only the refusals and the dry-run plan are tested here; nothing is imported."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "app" / "b1" / "build"))
import v3r2_lifecycle_site as ls  # noqa: E402


def fake_build(root: Path, name: str, release_id: str, base: str | None = None) -> Path:
    b = root / name
    (b / "S8" / "bundle").mkdir(parents=True, exist_ok=True)
    (b / "S8" / "dev-trust").mkdir(parents=True, exist_ok=True)
    (b / "S8" / "bundle" / "RELEASE.json").write_text(json.dumps({"release_id": release_id}), encoding="utf-8")
    (b / "S8" / "dev-trust" / "trust_list.json").write_text("{}", encoding="utf-8")
    if base is not None:
        (b / "S8" / "bundle" / "KNOWLEDGE_RELEASE.json").write_text(json.dumps({"base": {"base_release_id": base}}), encoding="utf-8")
    return b


def args(tmp_path: Path, **kw) -> list[str]:
    a = {"--build-a": str(fake_build(tmp_path, "ba", "R-A")), "--build-b": str(fake_build(tmp_path, "bb", "R-B", base="R-A")),
         "--site": str(tmp_path / "v3r2_site_corpus"), "--work": str(tmp_path / "work")}
    a.update(kw)
    return [x for k, v in a.items() for x in (k, v)] + ["--dry-run"]


def code(argv) -> str:
    with pytest.raises(SystemExit) as e:
        ls.main(argv)
    return e.value.refusal if isinstance(e.value, ls.Refused) else "NOT_A_REFUSAL: " + str(e.value.code)


def test_dry_run_plans_a_full_then_delta_pair(tmp_path, capsys):
    assert ls.main(args(tmp_path)) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["dry_run"] is True
    assert (out["generation_a"], out["generation_b"], out["b_is_delta_on_a"]) == ("R-A", "R-B", True)
    assert not (tmp_path / "v3r2_site_corpus").exists() and not (tmp_path / "work").exists()


@pytest.mark.parametrize("site, expect", [
    ("site_corpus", "TARGET_NOT_DISPOSABLE"),
    ("V3R2_site", "TARGET_NOT_DISPOSABLE"),
    ("v3r2_mimamsa_b1", "TARGET_PROTECTED"),
    ("mimamsa_b1/v3r2_x", "TARGET_PROTECTED"),
])
def test_site_must_be_a_new_v3r2_folder(tmp_path, site, expect):
    assert code(args(tmp_path, **{"--site": str(tmp_path / site)})) == expect


def test_existing_site_is_refused(tmp_path):
    (tmp_path / "v3r2_site_corpus").mkdir()
    assert code(args(tmp_path)) == "TARGET_EXISTS"


def test_paths_inside_the_repository_are_refused(tmp_path):
    assert code(args(tmp_path, **{"--site": str(REPO / "v3r2_in_repo")})) == "TARGET_NOT_DISPOSABLE"
    assert code(args(tmp_path, **{"--work": str(REPO / "work")})) == "TARGET_NOT_DISPOSABLE"
    assert code(args(tmp_path, **{"--site": "v3r2_relative"})) == "BAD_ARGUMENT"


def test_build_pair_is_checked(tmp_path):
    assert code(args(tmp_path, **{"--build-b": str(fake_build(tmp_path, "bx", "R-X", base="R-OTHER"))})) == "BAD_ARGUMENT"
    assert code(args(tmp_path, **{"--build-a": str(fake_build(tmp_path, "bd", "R-D", base="R-A"))})) == "BAD_ARGUMENT"
    assert code(args(tmp_path, **{"--build-b": str(fake_build(tmp_path, "bs", "R-A"))})) == "BAD_ARGUMENT"
    (tmp_path / "empty").mkdir()
    assert code(args(tmp_path, **{"--build-b": str(tmp_path / "empty")})) == "BAD_ARGUMENT"


def test_full_b_is_accepted(tmp_path, capsys):
    assert ls.main(args(tmp_path, **{"--build-b": str(fake_build(tmp_path, "bf", "R-F"))})) == 0
    assert json.loads(capsys.readouterr().out)["b_is_delta_on_a"] is False


@pytest.mark.skipif(sys.platform != "win32", reason="drive-letter floors are Windows-only (the harness runs on the Windows build host)")
def test_disk_floor(tmp_path, monkeypatch):
    class U:
        free = 6 << 30
    monkeypatch.setattr(ls.shutil, "disk_usage", lambda p: U)
    with pytest.raises(SystemExit) as e:
        ls.disk_check(Path("E:/x/v3r2_s"), 1 << 30)
    assert e.value.refusal == "DISK_FLOOR"
    assert ls.disk_check(Path("C:/x/v3r2_s"), 1 << 30)["floor_gib"] == 5
