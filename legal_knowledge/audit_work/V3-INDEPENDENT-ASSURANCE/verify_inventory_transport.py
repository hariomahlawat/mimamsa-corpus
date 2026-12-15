"""Independent checks of P1, source files and receipt transport. Emits aggregates only."""

import argparse
import collections
import csv
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile

AUDIT = "legal_knowledge/audit_work/V3-STREAM-A"
STREAM = "4e3cfc03cf8fd9b237792bbcac1e906caafd63e8"
PIN_RE = re.compile(r"registers/receipts/([0-9a-f]{64})\.json")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git_blob(repo, path):
    return subprocess.check_output(["git", "-C", str(repo), "show", f"{STREAM}:{path}"])


def rows(data):
    return [json.loads(line) for line in data.splitlines()]


def unique(records, key):
    mapped = {row[key]: row for row in records}
    assert len(records) == len(mapped), key
    return mapped


def inventory(repo, live, paths, checkout):
    def evidence(name):
        return git_blob(repo, f"{AUDIT}/P1/{name}")

    pins = json.loads(evidence("P1_INVENTORY_SUMMARY.json"))
    for name, pin in pins["outputs"].items():
        blob = evidence(name)
        assert (sha(blob), len(blob), blob.count(b"\n")) == (
            pin["sha256"], pin["bytes"], pin["rows"])
    bins = unique(rows(evidence("BINARY_REGISTER.jsonl")), "sha256")
    obs = rows(evidence("OBSERVATION_REGISTER.jsonl"))
    locations = {json.dumps(r["locator"], sort_keys=True) + r["observation_source"] + r["sha256"] for r in obs}
    assert len(locations) == len(obs)
    counts = collections.Counter(x["sha256"] for x in obs)
    assert counts == {digest: row["observations"] for digest, row in bins.items()}
    local = unique(rows(evidence("LOCAL_DISPOSITION_RECONCILIATION.jsonl")), "sha256")
    assert set(local) == {k for k, v in bins.items() if "LOCAL_ORIGINAL_COLLECTION" in v["memberships"]}
    f1_rows = [x for x in obs if x["register"] != "C16_CORPUS_ENGINEERING_HANDOVER"]
    prior = {x["sha256"] for x in obs if x["register"] == "C16_CORPUS_ENGINEERING_HANDOVER"}
    paths_cfg = json.loads(paths.read_bytes())
    gen = Path(paths_cfg["GEN_V5"])
    prev = unique(rows((gen / "reports/LOCAL_INVENTORY.jsonl").read_bytes()), "sha256")
    later = unique(rows((gen / "LEGAL_IDENTITY_ASSESSMENT.jsonl").read_bytes()), "sha256")
    r2 = unique(rows((gen / "access-screening-r2/DOCUMENT_ACCESS_REGISTER.jsonl").read_bytes()), "source_sha256")
    assert local.keys() == prev.keys() == later.keys() == r2.keys()
    hold_count = restore_count = differences = held_differences = 0
    for digest, row in local.items():
        a, b, c = prev[digest], later[digest], r2[digest]
        assert (row["disposition_27nov"], row["disposition_28nov"], row["access_r2"], row["r2_hold_reasons"]) == (
            a["disposition"], b["disposition"], c["document_access_disposition"], c["hold_reasons"] or [])
        held = c["document_access_disposition"].startswith("HELD")
        changed = a["disposition"] != b["disposition"]
        differences += changed
        hold_count += held
        held_differences += held and changed
        assert row["held"] == held and row["custody"] == "LOCAL_OFFLINE_ONLY"
        if held or not changed:
            assert row["reconciled_disposition"] == b["disposition"]
        else:
            assert c["document_access_disposition"] == "SCREENED_NO_MARKING_DETECTED" and not c["hold_reasons"]
            assert set(b["secondary_flags"]) == set(a["secondary_flags"] or []) | {"ACCESS_SCREENING_INCOMPLETE"}
            ignored = {"disposition", "secondary_flags", "access_disposition"}
            assert {k:v for k,v in a.items() if k not in ignored} == {k:v for k,v in b.items() if k not in ignored}
            assert not a["parsing_error"] and a["processing_status"] == "INVENTORIED"
            assert not a.get("restricted") and not b.get("restricted")
            assert row["reconciled_disposition"] == a["disposition"]
            assert row["review"]["decision"] == "RESTORE_27NOV_DISPOSITION"
            restore_count += 1
    live_paths = [p for p in live.rglob("*") if p.is_file()]
    physical = collections.Counter(file_sha(p) for p in live_paths)
    handover = json.loads(Path(paths_cfg["HANDOVER_MANIFEST"]).read_bytes())
    handover_hashes = {x["original_sha256"] for x in handover["document_records"]}
    preservation = {r["sha256"] for r in json.loads(git_blob(repo, f"{AUDIT}/SA_F1_DRAFT_DISPOSITIONS.json"))["rows"]}
    assert set(bins) == handover_hashes | preservation
    assert prior == handover_hashes and {r["sha256"] for r in f1_rows} == preservation
    assert physical == collections.Counter(local.keys())
    source = checkout / AUDIT / "P1/build_p1_inventory.py"
    spec = importlib.util.spec_from_file_location("p1_review_input", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rebuilt = module.render(module.build(paths_cfg, checkout))
    blob_match = {name: rebuilt[name] == evidence(name) for name in rebuilt}
    checkout_match = {name: rebuilt[name] == (source.parent/name).read_bytes() for name in rebuilt}
    assert all(blob_match.values())
    return dict(binaries=len(bins), observations=len(obs), physical=len(live_paths),
                local_bytes=sum(p.stat().st_size for p in live_paths), local_unique=len(physical),
                held_total=hold_count, held_differences=held_differences, differences=differences,
                restored=restore_count, handover=len(handover_hashes), sa_f1_observations=len(f1_rows),
                sa_f1_new=len(preservation-handover_hashes), git_blob_match=blob_match, checkout_match=checkout_match)


def read_tsv(data):
    result = {}
    for digest, length, path in csv.reader(data.decode().splitlines(), delimiter="\t"):
        assert path not in result
        result[path] = (digest, int(length))
    return result


def transport(download, stage, config, receipt_list, upload_list, fresh=None):
    cfg = json.loads(config)
    archive = (download / cfg["archive_path"]).read_bytes()
    assert sha(archive) == cfg["archive_sha256"]
    if fresh:
        assert archive == (fresh / cfg["archive_path"]).read_bytes()
        assert receipt_list == (fresh / cfg["receipt_list_path"]).read_bytes()
    assert sha(receipt_list) == cfg["receipt_list_sha256"]
    assert sha(upload_list) == cfg["logical_manifest_sha256"]
    expected = read_tsv(receipt_list)
    logical = {path.removeprefix(cfg["generation_dir"]): item for path, item in read_tsv(upload_list).items()
               if path.startswith(cfg["generation_dir"])}
    prefix = cfg["generation_dir"]
    enumerated = set()
    repacked = io.BytesIO()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as reader, \
            tarfile.open(fileobj=repacked, mode="w:", format=tarfile.USTAR_FORMAT) as writer:
        last = ""
        for member in reader:
            key = prefix + member.name
            match = PIN_RE.fullmatch(member.name)
            assert match and key in expected and member.name > last
            last = member.name
            data = reader.extractfile(member).read()
            assert (sha(data), len(data)) == expected[key] == logical[member.name]
            assert match[1] == expected[key][0]
            assert isinstance(json.loads(data), dict)
            info = tarfile.TarInfo(member.name)
            info.size = len(data)
            writer.addfile(info, io.BytesIO(data))
            enumerated.add(key)
    assert enumerated == set(expected) and len(enumerated) == cfg["receipt_count"]
    assert repacked.getvalue() == archive
    loose_dir = download / prefix / "registers/receipts"
    loose = list(loose_dir.glob("*.json"))
    for path in loose:
        assert (file_sha(path), path.stat().st_size) == expected[prefix + f"registers/receipts/{path.name}"]
    actual = {p.relative_to(stage).as_posix(): p for p in stage.rglob("*") if p.is_file()}
    sums = {}
    for line in actual.pop("SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, path = line.split("  ", 1)
        assert path not in sums
        sums[path] = digest
    staging = {f"exchange/{path}" if "/" not in path else path: item for path, item in logical.items()}
    assert actual.keys() == staging.keys() == sums.keys()
    for path, (digest, length) in staging.items():
        assert (file_sha(actual[path]), actual[path].stat().st_size) == (digest, length)
        assert sums[path] == digest
    return dict(generation=cfg["corpus_generation_id"], archive_sha256=sha(archive),
                receipt_list_sha256=sha(receipt_list), receipt_count=len(enumerated), logical_count=len(logical),
                canonical_repack_equal=True, loose_equal=len(loose), logical_match=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "checkout", "paths", "judgements", "predecessor", "predecessor-stage",
                 "successor", "successor-stage"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--fresh", type=Path)
    a = p.parse_args()
    print(json.dumps({"inventory": inventory(a.repo, a.judgements, a.paths, a.checkout)}, sort_keys=True), flush=True)
    for directory, batch, physical, logical in [
        ("P2", "v3a_2026-12-07", a.predecessor, a.predecessor_stage),
        ("WP2", "wp2_2026-12-07", a.successor, a.successor_stage),
    ]:
        def blob(stem, ext):
            return git_blob(a.repo, f"{AUDIT}/{directory}/{stem}_{batch}.{ext}")

        revision = "2a9eeef4" if directory == "P2" else "78d21136"
        result = transport(physical, logical, blob("HF_TRANSPORT", "json"),
                           blob("HF_TRANSPORT_RECEIPTS", "tsv"), blob("HF_UPLOAD_MANIFEST", "tsv"),
                           a.fresh / revision if a.fresh else None)
        print(json.dumps({"transport": result}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
