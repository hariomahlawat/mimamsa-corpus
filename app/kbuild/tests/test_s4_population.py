"""S4-03 step 1: the population dry run (`mimamsa_kbuild real-corpus --dry-run`). No network: the HF API is the
in-memory pinned tree of fake_hf. Synthetic, fictional documents only."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import pytest

KBUILD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KBUILD))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_hf  # noqa: E402
import mimamsa_kbuild  # noqa: E402,F401
from mimamsa_kbuild import cli, population  # noqa: E402
from mimamsa_kbuild.errors import BuildRefused  # noqa: E402
from mimamsa_kbuild.hf_fetch import Transfer  # noqa: E402

REV = "1" * 40
V7REV = "2" * 40
RESTRICTED_ID = "rm-synthetic-restricted"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Reg:
    def is_restricted(self, *, sha256=None, doc_id=None, path=None):
        return doc_id == RESTRICTED_ID or (path or "").endswith(f"/{RESTRICTED_ID}.json")

    def deep_match(self, _):
        return None


def _csv(rows):
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return s.getvalue().encode()


def corpus():
    """Seven base documents, one per decision, and one additions-only document."""
    files, rows, raws = {}, [], []
    v7_original = b"%PDF synthetic v7 overlap"
    spec = {   # doc_id: (meta edits, has text, original bytes)
        "sc-2020-eligible": ({}, True, b"%PDF eligible"),
        "hc-delhi-2015-marked": ({"access_marking": "For Official Use Only"}, True, b"%PDF marked"),
        "hc-ph-2001-notext": ({"text_method": None, "page_count": None}, False, b"%PDF notext"),
        "hc-jkl-2019-needsocr": ({"needs_ocr": True, "text_method": None}, True, b"%PDF needsocr"),
        "sc-1985-v7": ({}, True, v7_original),
        RESTRICTED_ID: ({}, True, b"%PDF restricted"),
        "act-synthetic-1950": ({"doc_type": "schedule", "court": None, "source": "indiacode", "issue_date": "1950-01-26"}, True, b"%PDF act"),
    }
    for did, (edit, text, orig) in spec.items():
        h = sha(orig)
        raw = f"data/raw/syn/{h}.pdf"
        files[raw] = orig
        if text:
            files[f"data/text/{did}.txt"] = b"[[page 1]]\nsynthetic\n"
        meta = {"doc_id": did, "sha256": h, "raw_path": raw, "text_path": f"data/text/{did}.txt", "mime_type": "application/pdf",
                "doc_type": "judgment", "source": "sci" if did.startswith("sc-") else "hc", "court": "Synthetic Court",
                "issue_date": f"{did.split('-')[1]}-01-01" if did.split("-")[1].isdigit() else None, "page_count": 2,
                "text_method": "pdf_text", "needs_ocr": False, "text_quality": "ok", "pages_without_text": [], "access_marking": None}
        meta.update(edit)
        files[f"data/meta/{did}.json"] = json.dumps(meta, sort_keys=True).encode()
        rows.append({"doc_id": did, "type": meta["doc_type"], "status": "unknown", "source_url": "https://example.invalid/x", "sha256": h,
                     "retrieved_at": "2026-11-01T00:00:00Z"})
        raws.append({"sha256": h, "raw_path": raw, "bytes": len(orig), "content_type": "application/pdf"})
    files["data/manifest.csv"] = _csv(rows)
    files["data/raw_manifest.csv"] = _csv(raws)
    add = b"%PDF addition"
    files[f"data/raw/syn/{sha(add)}.pdf"] = add
    files["data/meta/hc-ph-2024-addition.json"] = json.dumps({"doc_id": "hc-ph-2024-addition", "sha256": sha(add), "raw_path": f"data/raw/syn/{sha(add)}.pdf",
                                                             "mime_type": "application/pdf", "page_count": 1, "needs_ocr": True}).encode()
    files["data/manifest_additions/c12_2026-11-24_manifest.csv"] = _csv([{"doc_id": "hc-ph-2024-addition", "type": "judgment", "status": "unknown",
                                                                          "source_url": "https://example.invalid/a", "sha256": sha(add), "retrieved_at": "2026-11-24T00:00:00Z"}])
    files["data/manifest_additions/c13_2026-11-25_ocr_overlays.csv"] = _csv([{"doc_id": "hc-ph-2024-addition", "pages": "1"}])
    files["data/manifest_additions/README.md"] = b"synthetic"
    files["legal_knowledge/preservation/c14_synthetic/v1/x.pdf"] = b"%PDF c14"
    rec = (json.dumps({"doc_id": "AFT-SYN-1", "original_sha256": sha(v7_original), "application_eligible": False}) + "\n").encode()
    v7 = {f"{fake_hf.V7_NS}/records.jsonl": rec}
    return files, v7


@pytest.fixture
def env(tmp_path):
    canon, v7 = corpus()
    fake = fake_hf.FakeHF({(fake_hf.REPO, REV): canon, (fake_hf.REPO, V7REV): v7})
    plan = {"v7": [{"name": "syn-v7", "repo": fake_hf.REPO, "revision": V7REV, "namespace": fake_hf.V7_NS,
                    "expected_sha256": {"records.jsonl": sha(v7[f"{fake_hf.V7_NS}/records.jsonl"])}}]}
    pp = tmp_path / "plan.json"
    pp.write_text(json.dumps(plan), encoding="utf-8")
    lister, opener = fake.routed()
    kw = dict(cache_root=tmp_path / "cache", register=Reg(), transfer=Transfer(max_workers=1, max_bytes_per_second=0, min_free_disk_bytes=1, retries=0),
              lister=lister, opener=opener, plan_path=pp, now="2026-12-05T00:00:00Z")
    return fake, kw


def test_population_decisions_follow_the_rules(env):
    fake, kw = env
    r = population.dry_run(revision=REV, **kw)
    ns = {k: v["documents"] for k, v in r["not_served"].items()}
    assert ns == {"EXCLUDED_RESTRICTED": 1, "UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER": 1, "HELD_PRINTED_ACCESS_MARKING": 1,
                  "HELD_V7_CANDIDATE_SG1": 1, "NO_USABLE_TEXT": 1, "NEEDS_OCR_NOT_SERVED": 1}
    assert r["canonical"]["documents"] == 8 and r["eligible"]["documents"] == 2
    assert r["eligible_doc_ids"] == ["act-synthetic-1950", "sc-2020-eligible"]
    assert r["eligible"]["by_doc_type"] == {"act": 1, "judgment": 1}    # build_sample's doc_type mapping
    assert r["eligible"]["by_year_band"] == {"1950-1989": 1, "2020-2029": 1}
    assert r["not_served"]["UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER"]["with_c13_ocr_overlay"] == 1
    assert r["revision"]["commit"] == REV and "NOT PINNED" in r["revision"]["status"]
    assert r["network"]["hf_writes"] == 0
    assert r["codex_material"]["in_first_release_population"] == 0
    assert r["codex_material"]["hf_main_codex_cycle14_preservation_packages"]["files"] == 1


def test_only_metadata_is_downloaded_and_nothing_restricted_is_named(env):
    fake, kw = env
    r = population.dry_run(revision=REV, **kw)
    assert fake.opened and all(population.METADATA_ONLY.match(p) for p in fake.opened)
    assert not any(p.startswith(("data/raw/", "data/text/")) for p in fake.opened)
    assert f"data/meta/{RESTRICTED_ID}.json" not in fake.opened
    assert RESTRICTED_ID not in json.dumps(r) and RESTRICTED_ID not in population.render_markdown(r)
    assert r["not_served"]["EXCLUDED_RESTRICTED"]["doc_ids"] is None
    assert r["not_served"]["HELD_PRINTED_ACCESS_MARKING"]["doc_ids"] is None and "hc-delhi-2015-marked" not in json.dumps(r)


def test_non_metadata_paths_are_refused_before_any_request(env):
    fake, kw = env
    from mimamsa_kbuild.hf_fetch import PinnedRepo
    repo = PinnedRepo(fake_hf.REPO, REV, kw["cache_root"], transfer=kw["transfer"], lister=kw["lister"], opener=kw["opener"])
    for bad in ("data/raw/syn/x.pdf", "data/text/sc-2020-eligible.txt", "legal_knowledge/preservation/c14_synthetic/v1/x.pdf",
                "data/meta/../raw/x.pdf"):
        with pytest.raises(BuildRefused) as e:
            population.fetch_metadata(repo, [bad], Reg())
        assert e.value.code == "DRY_RUN_NOT_METADATA"
    assert fake.opened == []


def test_head_is_resolved_once_recorded_and_never_a_branch_name(env):
    fake, kw = env
    r = population.dry_run(refs={"main": REV}, **kw)
    assert r["revision"] == {"repo": population.CANONICAL_REPO, "commit": REV, "resolved_from": "refs/heads/main",
                             "status": r["revision"]["status"]}
    with pytest.raises(BuildRefused):
        population.dry_run(refs={"main": "main"}, **kw)
    with pytest.raises(BuildRefused):
        population.dry_run(revision="main", **kw)


def test_second_run_is_offline_and_identical(env):
    fake, kw = env
    a = population.dry_run(revision=REV, **kw)
    fake.opened.clear()
    b = population.dry_run(revision=REV, **kw)
    assert fake.opened == []
    for k in ("canonical", "eligible", "not_served", "eligible_doc_ids", "comparison"):
        assert a[k] == b[k]


def test_estimates_are_linear_in_the_s3a_rates():
    e1 = population.estimates({"documents": 100, "original_bytes": 10**8, "text_bytes": 10**7, "meta_bytes": 10**5})
    e2 = population.estimates({"documents": 200, "original_bytes": 2 * 10**8, "text_bytes": 2 * 10**7, "meta_bytes": 2 * 10**5})
    assert e2["cap_2_of_12"]["build_seconds_excluding_fetch"][1] == pytest.approx(2 * e1["cap_2_of_12"]["build_seconds_excluding_fetch"][1], abs=2)
    lo, hi = e1["half_cpu_window_6_of_12"]["build_seconds_excluding_fetch"]
    assert lo < hi == e1["cap_2_of_12"]["build_seconds_excluding_fetch"][1]
    assert "ESTIMATE" in e1["label"]


def test_cli_implements_only_the_dry_run(tmp_path, capsys):
    assert cli.main(["real-corpus", "--hf-cache", str(tmp_path), "--out-json", str(tmp_path / "x.json")]) == 2
    assert "DRY_RUN_ONLY" in capsys.readouterr().err
    assert not (tmp_path / "x.json").exists()


def test_committed_dry_run_evidence_is_consistent():
    """The committed result: aggregates add up, the revision is a commit id, nothing restricted is named."""
    ev = KBUILD.parents[0] / "b1" / "evidence" / "c16_s4_corpus"
    r = json.loads((ev / "DRY_RUN_POPULATION.json").read_text(encoding="utf-8"))
    assert population.HEX40.match(r["revision"]["commit"])
    assert r["eligible"]["documents"] + sum(v["documents"] for v in r["not_served"].values()) == r["canonical"]["documents"]
    assert len(r["eligible_doc_ids"]) == r["eligible"]["documents"]
    assert hashlib.sha256("".join(i + "\n" for i in r["eligible_doc_ids"]).encode()).hexdigest() == r["eligible"]["doc_ids_sha256"]
    assert r["not_served"].get("EXCLUDED_RESTRICTED", {}).get("doc_ids") is None
    assert r["not_served"].get("HELD_PRINTED_ACCESS_MARKING", {}).get("doc_ids") is None
    assert r["network"]["hf_writes"] == 0 and r["codex_material"]["in_first_release_population"] == 0


def test_owner_pin_is_recorded_in_the_evidence_spec_and_fetch_plan():
    """Owner, 2026-12-05: "Pin f8a46dfa" for the first full candidate release. The spec pins the fetch plan by
    config_sha256; the plan selects exactly the dry run's eligible ids at that revision; the pin is not build
    authorisation and leaves the additions-only documents and the page-marker question undecided."""
    from mimamsa_kbuild import real_corpus
    from mimamsa_contract.c16 import build_spec as bs
    rev = "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9"
    specs = KBUILD / "specs"
    ev = json.loads((KBUILD.parents[0] / "b1" / "evidence" / "c16_s4_corpus" / "DRY_RUN_POPULATION.json").read_text(encoding="utf-8"))
    pin = json.loads((specs / "real-full-f8a46dfa.pin.json").read_text(encoding="utf-8"))
    spec = json.loads((specs / "real-full-f8a46dfa.spec.json").read_text(encoding="utf-8"))
    assert ev["revision_status"] == pin["revision_status"] == "pinned_by_owner"
    assert ev["revision"]["commit"] == pin["revision"] == rev and pin["decided_on"] == "2026-12-05"
    assert "NOT authorisation to start the build" in pin["not_authorised"] and len(pin["undecided"]) == 2
    assert bs.spec_issues(spec) == []
    assert spec["inputs"]["hf"][0]["revision"] == rev
    plan, data = real_corpus.load_plan(specs / "real-full-f8a46dfa.fetch.json", spec)
    assert hashlib.sha256(data).hexdigest() == real_corpus.plan_pin(spec) == ev["owner_pin"]["fetch_plan_sha256"]
    assert plan["canonical"]["revision"] == rev and plan["canonical"]["doc_ids"] == ev["eligible_doc_ids"]
    assert plan["canonical"]["pin_record"] == pin
    assert not set(plan["canonical"]["doc_ids"]) & set(ev["not_served"]["UNRESOLVED_ADDITION_NOT_READ_BY_ADAPTER"]["doc_ids"])
