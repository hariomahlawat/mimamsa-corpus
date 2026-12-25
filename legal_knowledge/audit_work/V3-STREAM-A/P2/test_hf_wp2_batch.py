"""Tests for the generation-only WP-2 successor batch: plan (new paths only, git-held SHA256SUMS), physical list and
the receipts transport build for it. Synthetic tiny stage; no network.

Run: python -I -m pytest -q test_hf_wp2_batch.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hf_branch_write as hbw  # noqa: E402
import hf_receipts_transport as hrt  # noqa: E402

REPO = HERE.parents[3]
BATCH = "wp2_2026-12-07"
GEN = "CG-test-successor"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------ helpers

def test_parse_sums_lf_crlf_and_refusals():
    h = "a" * 64
    assert hbw.parse_sums(f"{h}  x/y.txt\n".encode()) == {"x/y.txt": h}
    assert hbw.parse_sums(f"{h}  x/y.txt\r\n{h}  z\r\n".encode()) == {"x/y.txt": h, "z": h}
    for bad in (f"{h} x\n", f"{'g' * 64}  x\n", f"{h}  x\n{h}  x\n", "short  x\n"):
        with pytest.raises(SystemExit):
            hbw.parse_sums(bad.encode())


def test_absence_problems():
    tree = {"legal_knowledge/producer_generations/OLD/GENERATION.json": {}, "a/b.txt": {}}
    assert hbw.absence_problems(["new/x"], tree, ["legal_knowledge/producer_generations/NEW/"]) == []
    assert len(hbw.absence_problems(["a/b.txt"], tree, [])) == 1
    assert len(hbw.absence_problems([], tree, ["legal_knowledge/producer_generations/OLD/"])) == 1


def test_stage_to_hf_and_area():
    assert hbw.stage_to_hf("exchange/GENERATION.json") == "GENERATION.json"
    assert hbw.stage_to_hf("derivatives/ab/x.txt") == "derivatives/ab/x.txt"
    assert hbw.area("registers/receipts/x.json") == "receipts"
    assert hbw.area("GENERATION.json") == "exchange"
    assert hbw.area("image_ocr/x.txt") == "image_ocr"


def test_physical_entries_drop_receipts_and_append_transport():
    g = "legal_knowledge/producer_generations/G/"
    ents = [{"path": g + "registers/receipts/" + "1" * 64 + ".json", "sha256": "1", "bytes": 1},
            {"path": g + "GENERATION.json", "sha256": "2", "bytes": 2},
            {"path": g + "registers/other.json", "sha256": "3", "bytes": 3}]
    t = [{"path": "legal_knowledge/producer_generations_transport/G/registers_receipts.tar", "sha256": "4", "bytes": 4}]
    out = [e["path"] for e in hbw.physical_entries(ents, g, t)]
    assert out == [g + "GENERATION.json", g + "registers/other.json", t[0]["path"]]


def test_batch_is_generation_only_and_lives_in_wp2():
    cfg = hbw.BATCHES[BATCH]
    assert cfg["generation_only"] and cfg["receipts_via_transport"] and not cfg["update_from"]
    assert cfg["parent"] == "2a9eeef413b85f845af8b34748a2db59d4754906"
    assert hbw.batch_dir(BATCH).name == "WP2" and hbw.batch_dir("v3a_2026-12-07") == HERE


def test_select_batch_requires_verified_parent_batch():
    # the real batch-2 record ends at 2a9eeef4 and is verified, so selection succeeds and points into WP2
    hbw.select_batch(BATCH)
    assert hbw.PHYSICAL.parent.name == "WP2" and hbw.MANIFEST.name == f"HF_UPLOAD_MANIFEST_{BATCH}.tsv"


# ------------------------------------------------------------------ tiny stage

def make_stage(tmp: Path, nrec: int = 3) -> tuple[Path, dict]:
    stage = tmp / "stage"
    files: dict[str, bytes] = {}
    ident = {"doc_id": "test-doc-1", "source_copy": {"sha256": "c" * 64}}
    files["exchange/identities.jsonl"] = (json.dumps(ident) + "\n").encode()
    files["exchange/admissions.jsonl"] = b'{"a":1}\n'
    files["derivatives/ab/" + "d" * 64 + ".txt"] = b"[[page 1]] text"
    for i in range(nrec):
        b = json.dumps({"receipt": i}).encode()
        files[f"registers/receipts/{sha(b)}.json"] = b
    declared = [{"path": p[len("exchange/"):], "sha256": sha(b)} for p, b in sorted(files.items())
                if p.startswith("exchange/")]
    files["exchange/GENERATION.json"] = json.dumps({"corpus_generation_id": GEN, "files": declared}).encode()
    for p, b in files.items():
        f = stage / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b)
    sums = "".join(f"{sha(b)}  {p}\n" for p, b in sorted(files.items())).encode()
    (stage / "SHA256SUMS").write_bytes(sums)
    return stage, {"files": files, "sums": sums}


@pytest.fixture
def batch(tmp_path, monkeypatch):
    audit = tmp_path / "audit"
    (audit / "WP2").mkdir(parents=True)
    stage, st = make_stage(tmp_path)
    (audit / "WP2/SUCCESSOR_SHA256SUMS").write_bytes(st["sums"])
    gm = st["files"]["exchange/GENERATION.json"]
    (audit / "WP2/SUCCESSOR_REPORT.json").write_text(json.dumps(
        {"corpus_generation_id": GEN, "generation_manifest_sha256": sha(gm)}), encoding="utf-8")
    monkeypatch.setattr(hbw, "AUDIT", audit)
    monkeypatch.setattr(hbw, "BATCH_ID", BATCH)
    monkeypatch.setattr(hbw, "PARENT", hbw.BATCHES[BATCH]["parent"])
    s = hbw.BATCHES[BATCH]["suffix"]
    d = audit / "WP2"
    for k, v in {"MANIFEST": d / f"HF_UPLOAD_MANIFEST{s}.tsv", "PLAN": d / f"HF_UPLOAD_PLAN{s}.json",
                 "RECORD": d / f"HF_WRITE_RECORD{s}.json", "UPDATES": d / f"HF_UPDATE_PATHS{s}.tsv",
                 "PHYSICAL": d / f"HF_UPLOAD_PHYSICAL{s}.tsv"}.items():
        monkeypatch.setattr(hbw, k, v)
    tree = tmp_path / "tree.json"
    tree.write_text(json.dumps({"legal_knowledge/producer_generations/CG-old/GENERATION.json": {"blob_id": "x"}}))
    args = argparse.Namespace(repo=str(REPO), stage_b=str(stage), parent_tree=str(tree), parent_tree_kind="provided",
                              work=str(tmp_path / "work"), check=False)
    return args, stage, tmp_path


def test_plan_generation_clean(batch):
    a, stage, _ = batch
    entries, summary, updates = hbw.plan_generation(a)
    assert summary["problems"] == [] and updates == []
    assert summary["files"] == 7 and summary["by_area"]["receipts"]["files"] == 3
    assert summary["physical_files_excluding_transport"] == 4
    assert summary["parent_tree"]["kind"] == "provided" and summary["dry_run"] is True
    g = f"legal_knowledge/producer_generations/{GEN}/"
    assert g + "GENERATION.json" in {e["path"] for e in entries}           # exchange files at the folder root


def test_plan_generation_refuses_existing_path_and_folder(batch, tmp_path):
    a, _, _ = batch
    g = f"legal_knowledge/producer_generations/{GEN}/"
    Path(a.parent_tree).write_text(json.dumps({g + "GENERATION.json": {"blob_id": "x"}}))
    _, summary, _ = hbw.plan_generation(a)
    assert any("already exists" in p for p in summary["problems"])
    assert any("folder already present" in p for p in summary["problems"])
    t = f"legal_knowledge/producer_generations_transport/{GEN}/registers_receipts.tar"
    Path(a.parent_tree).write_text(json.dumps({t: {"blob_id": "x"}}))
    _, summary, _ = hbw.plan_generation(a)
    assert any("producer_generations_transport" in p for p in summary["problems"])


def test_plan_generation_refuses_changed_or_extra_staged_file(batch):
    a, stage, _ = batch
    (stage / "derivatives/ab/" ).joinpath("d" * 64 + ".txt").write_bytes(b"changed")
    _, summary, _ = hbw.plan_generation(a)
    assert any("differ" in p for p in summary["problems"])
    (stage / "extra.txt").write_bytes(b"x")
    _, summary, _ = hbw.plan_generation(a)
    assert any("exactly the files" in p for p in summary["problems"])


def test_plan_generation_requires_parent_tree_kind(batch):
    a, _, _ = batch
    a.parent_tree_kind = None
    with pytest.raises(SystemExit):
        hbw.plan_generation(a)


def test_transport_build_and_physical_list(batch):
    a, stage, tmp = batch
    assert hbw.cmd_plan(a) == 0
    assert hbw.cmd_plan(argparse.Namespace(**{**vars(a), "check": True})) == 0
    b = argparse.Namespace(stage=str(stage), work=a.work)
    assert hrt.cmd_build(b) == 0
    man = json.loads(hrt.paths_for(BATCH)[0].read_text(encoding="utf-8"))
    assert man["receipt_count"] == 3 and man["loose_receipts"]["status"] == "NONE"
    phys = hbw.load_manifest(hbw.PHYSICAL)
    t = f"legal_knowledge/producer_generations_transport/{GEN}/"
    assert [e["path"] for e in phys][-3:] == [t + "HF_TRANSPORT.json", t + "HF_TRANSPORT_RECEIPTS.tsv",
                                             t + "registers_receipts.tar"]
    assert not any("/registers/receipts/" in e["path"] for e in phys) and len(phys) == 4 + 3
    dry = json.loads((hbw.PHYSICAL.parent / f"HF_UPLOAD_DRYRUN_{BATCH}.json").read_text(encoding="utf-8"))
    assert dry["totals"]["physical_files"] == 7 and dry["totals"]["logical_files"] == 7
    assert dry["totals"]["commits"] == 1 and dry["physical"]["manifest_sha256"] == hbw.sha_file(hbw.PHYSICAL)
    # the transport manifest's own entry in the physical list carries its real bytes
    assert {e["path"]: e["sha256"] for e in phys}[t + "HF_TRANSPORT.json"] == hbw.sha_file(hrt.paths_for(BATCH)[0])
    m2, tfiles = hrt._transport_files(b)
    assert set(tfiles) == {t + "HF_TRANSPORT.json", t + "HF_TRANSPORT_RECEIPTS.tsv", t + "registers_receipts.tar"}
    # deterministic: a rebuild writes identical files
    before = {p: hbw.sha_file(f) for p, f in tfiles.items()} | {"phys": hbw.sha_file(hbw.PHYSICAL)}
    assert hrt.cmd_build(b) == 0
    assert before == {p: hbw.sha_file(f) for p, f in tfiles.items()} | {"phys": hbw.sha_file(hbw.PHYSICAL)}
    # a tampered physical list is refused
    hbw.PHYSICAL.write_bytes(hbw.PHYSICAL.read_bytes() + b"0" * 64 + b"\t1\tx\n")
    with pytest.raises(hrt.TransportError):
        hrt._transport_files(b)


def test_transport_upload_and_branch_verify_refused_for_generation_only(batch):
    a, _, _ = batch
    with pytest.raises(SystemExit, match="hf_branch_write.py upload"):
        hrt.cmd_upload(argparse.Namespace(work=a.work))
    with pytest.raises(SystemExit, match="hf_receipts_transport.py verify"):
        hbw.cmd_verify(argparse.Namespace(work=a.work, download_root="x", parent_tree="x", resume=False))


def test_branch_upload_refuses_provided_parent_tree(batch, monkeypatch):
    a, stage, _ = batch
    assert hbw.cmd_plan(a) == 0
    monkeypatch.setattr(hbw, "ipv4_only", lambda: None)
    with pytest.raises(SystemExit, match="live"):
        hbw.cmd_upload(argparse.Namespace(work=a.work))


# ------------------------------------------------------------------ D-3 R2 (owner decisions Q1-Q4, 2026-12-09)

def test_d3r2_batch_is_generation_only_on_the_wp2_head_in_d3_r2():
    cfg = hbw.BATCHES["d3r2_2026-12-09"]
    assert cfg["generation_only"] and cfg["receipts_via_transport"] and not cfg["update_from"]
    # parent re-pinned to the verified copy-links commit fc51640c, which sits on the WP-2 head 78d21136
    assert cfg["parent"] == "fc51640c9abbd1b6adc44c43015f2030ffcf4b91" and cfg["parent_batch"] == BATCH
    assert not cfg.get("create_branch") and not cfg.get("withdrawn")
    assert hbw.batch_dir("d3r2_2026-12-09") == HERE.parent / "D3" / "R2"
    assert "streama-route-b-admission 1.2" in cfg["commit_description"] and "not legal" in cfg["commit_description"]
    ir = json.loads((HERE.parent / cfg["intervening_record"]).read_text(encoding="utf-8"))
    assert ir["parent_revision"] == "78d211362c7b41e16929c8e9497c3d5a82b6eaf6" and ir["final_revision"] == cfg["parent"]
    assert ir["verification"]["all_ok"] is True and ir["verification"]["parent_paths_changed_or_missing"] == 0
    hbw.select_batch("d3r2_2026-12-09")       # WP-2 record ends at 78d21136 (verified); copy-links record bridges to fc51640c
    assert hbw.PHYSICAL == HERE.parent / "D3" / "R2" / "HF_UPLOAD_PHYSICAL_d3r2_2026-12-09.tsv"


def test_d3r2_refuses_an_intervening_record_that_is_not_paths_added_only(tmp_path, monkeypatch):
    cfg = dict(hbw.BATCHES["d3r2_2026-12-09"])
    good = json.loads((HERE.parent / cfg["intervening_record"]).read_text(encoding="utf-8"))
    for mutate in (lambda r: r["verification"].__setitem__("all_ok", False),
                   lambda r: r["verification"].__setitem__("parent_paths_changed_or_missing", 3),
                   lambda r: r.__setitem__("parent_revision", "0" * 40),
                   lambda r: r.__setitem__("final_revision", "1" * 40)):
        bad = json.loads(json.dumps(good)); mutate(bad)
        p = tmp_path / "iv.json"; p.write_text(json.dumps(bad), encoding="utf-8")
        monkeypatch.setitem(hbw.BATCHES, "d3r2_2026-12-09", {**cfg, "intervening_record": str(p)})
        with pytest.raises(SystemExit):
            hbw.select_batch("d3r2_2026-12-09")


def test_withdrawn_d3_batch_upload_is_refused(tmp_path, monkeypatch):
    """The c16-admission-labelled 1.2.0 preparation (d3_2026-12-08) can never be written."""
    assert hbw.BATCHES["d3_2026-12-08"].get("withdrawn")
    hbw.select_batch("d3_2026-12-08")

    def no_network():
        raise AssertionError("network touched")
    monkeypatch.setattr(hbw, "ipv4_only", no_network)
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"problems": [], "manifest_sha256": sha(b"")}), encoding="utf-8")
    man = tmp_path / "man.tsv"
    man.write_bytes(b"")
    monkeypatch.setattr(hbw, "PLAN", plan)
    monkeypatch.setattr(hbw, "MANIFEST", man)
    with pytest.raises(SystemExit, match="withdrawn"):
        hbw.cmd_upload(argparse.Namespace(work=str(tmp_path)))


def test_part1_batch_needs_a_tree_comparison_that_shows_nothing_lost(tmp_path, monkeypatch):
    name = "part1_2026-12-25"
    cfg = dict(hbw.BATCHES[name])
    good = json.loads((HERE.parent / cfg["carried_record"]).read_text(encoding="utf-8"))
    hbw.select_batch(name)
    assert hbw.MAIN_REV == good["main"] != hbw.FIRST_MAIN and hbw.PARENT == good["to"]
    p = tmp_path / "carried.json"
    monkeypatch.setitem(hbw.BATCHES, name, {**cfg, "carried_record": str(p)})
    with pytest.raises(SystemExit, match="carried"):                 # no record at all
        hbw.select_batch(name)
    for change in ({"changed_or_missing": ["data/raw/x.pdf"]}, {"from": "0" * 40}, {"to": "1" * 40}, {"paths_from": 0},
                   {"attributes_append_only": False}, {"main": None}, {"branch": "main"}, {"record_kind": "other"}):
        p.write_text(json.dumps({**good, **change}), encoding="utf-8")
        with pytest.raises(SystemExit, match="carried"):
            hbw.select_batch(name)
    p.write_text(json.dumps(good), encoding="utf-8")
    hbw.select_batch(name)
    hbw.select_batch(BATCH)                                          # an earlier batch keeps the head of main it was written for
    assert hbw.MAIN_REV == hbw.FIRST_MAIN
