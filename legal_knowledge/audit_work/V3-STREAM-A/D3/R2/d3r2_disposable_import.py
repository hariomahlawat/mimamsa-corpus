"""V3 Stream A D-3 R2: import a D-3 successor generation into a DISPOSABLE site with a pinned importer (IR-1/IR-2).

No build is run and no build tree is modified. The corrected MKR-2 build's unsigned S4 tree (the exact tree its S5
reference import signs and imports) is copied to scratch; only the C16 producer-generation layer is substituted:
  corpus-v2/*                the successor's exchange files (byte for byte from the stage)
  registers/receipts/*       the successor's receipt artefacts (byte for byte from the stage)
  registers/source_accounting.json   C16 row: source id and generation_manifest_sha256 of the successor; hf_revision
                             set to the all-zero sentinel (no HF revision exists before the write; the schema needs
                             40 hex); counts unchanged (same population
                             and decisions)
  RELEASE.json files         inventory entries of the substituted files (kind 'other'); every other entry unchanged
Every C16 derivative text the successor names for an eligible copy must already be in the tree (same derivatives as
the predecessor); a missing one is reported and the run refused. Then, as S5 does: SHA256SUMS over the tree, a
development signature with the build's development key, `configure_site` and `import_release(mode="development")`
into a fresh site, with the importer, contract and kbuild code taken from `git archive <importer commit>`.

IR-1 is then checked independently of the importer's own verdict: for every eligible effective admission, the set of
v1 derived-text sha256 values the bundle serves for that copy must equal {effective G06 receipt derivative_sha256}.

`--control` imports the unmodified S4 tree the same way (the predecessor generation), for the negative control.

    python -I d3r2_disposable_import.py --repo <REPO> --importer-commit <sha> --build <BUILD> --stage <successor stage>
           --dev-key <dev key file> --work <SCRATCH dir> --out <json> [--control] [--keep]
Output: numbers, ids, hashes and codes only.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
import io
import time
from pathlib import Path


NO_HF_REVISION_YET = "0" * 40


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def export(repo: Path, commit: str, dst: Path) -> None:
    """The importer, contract and kbuild packages and the restricted register at <commit>, read from git."""
    if dst.exists():
        return
    data = subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", commit, "app/importer", "app/contract",
                           "app/kbuild", "config/restricted_material.json"], capture_output=True, check=True).stdout
    dst.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        tf.extractall(dst, filter="data")


def effective(adms: list[dict]) -> dict[tuple, dict]:
    sup = {a.get("supersedes_admission_id") for a in adms}
    return {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]): a for a in adms if a["admission_id"] not in sup}


def g06_der(a: dict) -> str | None:
    g = next((g for g in a["gates"] if g["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED"), None)
    return ((g or {}).get("receipt") or {}).get("derivative_sha256")


def substitute(tree: Path, stage: Path) -> dict:
    rel = json.loads((tree / "RELEASE.json").read_text(encoding="utf-8"))
    old_c16 = [f for f in rel["files"] if f["path"].startswith(("corpus-v2/", "registers/receipts/"))]
    for f in old_c16:
        (tree / f["path"]).unlink()
    keep = [f for f in rel["files"] if not f["path"].startswith(("corpus-v2/", "registers/receipts/"))]
    new = []
    for src_dir, dst_dir in ((stage / "exchange", "corpus-v2"), (stage / "registers" / "receipts", "registers/receipts")):
        for p in sorted(src_dir.iterdir()):
            b = p.read_bytes()
            dst = tree / dst_dir / p.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(b)
            new.append({"bytes": len(b), "kind": "other", "path": f"{dst_dir}/{p.name}", "sha256": sha(b)})
    gman_b = (stage / "exchange" / "GENERATION.json").read_bytes()
    gman = json.loads(gman_b)
    acc_p = tree / "registers" / "source_accounting.json"
    acc = json.loads(acc_p.read_text(encoding="utf-8"))
    rows = [s for s in acc["sources"] if s["path"] == "C16"]
    if len(rows) != 1:
        raise SystemExit("expected exactly one C16 accounting row")
    rows[0]["source"] = "c16:" + gman["corpus_generation_id"]
    rows[0]["provenance"]["generation_manifest_sha256"] = sha(gman_b)
    # the generation has no HF revision before the write and the schema requires 40 hex: an all-zero sentinel that
    # can never be a real commit marks this disposable copy (the site does not recompute HF pins)
    rows[0]["provenance"]["hf_revision"] = NO_HF_REVISION_YET
    acc_b = (json.dumps(acc, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8") \
        if (acc_p.read_bytes().endswith(b"\n") and b"\n " not in acc_p.read_bytes()) else \
        (json.dumps(acc, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8")
    acc_p.write_bytes(acc_b)
    files = []
    for f in keep:
        if f["path"] == "registers/source_accounting.json":
            f = dict(f, sha256=sha(acc_b), bytes=len(acc_b))
        files.append(f)
    rel["files"] = sorted(files + new, key=lambda f: f["path"])
    (tree / "RELEASE.json").write_bytes((json.dumps(rel, ensure_ascii=False, sort_keys=True, indent=1) + "\n").encode("utf-8"))
    return {"replaced_files": len(old_c16), "added_files": len(new), "generation": gman["corpus_generation_id"],
            "generation_manifest_sha256": sha(gman_b)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "importer-commit", "build", "stage", "dev-key", "work", "out"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--control", action="store_true", help="import the unmodified S4 tree (predecessor generation)")
    ap.add_argument("--keep", action="store_true", help="keep the disposable tree and site")
    a = ap.parse_args(argv)
    t0 = time.time()
    work = Path(a.work)
    code = work / f"code-{a.importer_commit[:12]}"
    export(Path(a.repo), a.importer_commit, code)
    sys.path[:0] = [str(code / "app/importer"), str(code / "app/contract"), str(code / "app/kbuild")]
    from mimamsa_contract.restricted import register_from_bytes
    from mimamsa_importer import configure_site, import_release
    from mimamsa_kbuild.devkeys import dev_key_id, load_dev_key
    from mimamsa_kbuild.release import SIG, SUMS, sums_bytes

    label = "control" if a.control else "successor"
    tree, site = work / f"tree-{label}", work / f"site-{label}"
    for d in (tree, site):
        if d.exists():
            shutil.rmtree(d)
    s4 = Path(a.build) / "S4" / "tree"
    shutil.copytree(s4, tree)
    out: dict = {"record_kind": "v3_streamA_d3r2_disposable_import", "label": label,
                 "importer_commit": subprocess.run(["git", "-C", a.repo, "rev-parse", a.importer_commit], capture_output=True,
                                                   text=True, check=True).stdout.strip(),
                 "base_tree": "S4/tree of the corrected MKR-2 build (copied; the build is not modified)"}
    if not a.control:
        out["substitution"] = substitute(tree, Path(a.stage))
    rel = json.loads((tree / "RELEASE.json").read_text(encoding="utf-8"))
    listed = {f["path"]: f for f in rel["files"]}
    text_shas = {f["sha256"] for f in rel["files"] if f.get("kind") == "text"}
    adms = jl(tree / "corpus-v2" / "admissions.jsonl")
    idents = {(i["doc_id"], i["source_copy"]["sha256"]): i for i in jl(tree / "corpus-v2" / "identities.jsonl")}
    eff = effective(adms)
    elig = {k: x for k, x in eff.items() if x["application_eligible"]}
    need = set()
    for k in elig:
        need |= {d["derivative_text_sha256"] for d in idents[k].get("text_derivatives") or []}
        need |= {im["ocr_derivative_sha256"] for im in idents[k].get("embedded_images") or [] if im.get("ocr_state") == "DONE"}
        need.add(g06_der(elig[k]))
    missing = sorted(x for x in need if x not in text_shas)
    out["eligible"] = len(elig)
    out["derivatives_needed_for_eligible"] = len(need)
    out["derivatives_missing_in_tree"] = len(missing)
    if missing:
        out["refused"] = "a derivative the generation names for an eligible copy is not in the tree"
        Path(a.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
        return 1
    # independent IR-1 check: served v1 derived texts per copy vs the effective G06 derivative
    served = collections.defaultdict(set)
    for t in jl(tree / "data" / "derived_text.jsonl"):
        served[(t["doc_id"], t["source_copy_sha256"])].add(t["text_sha256"])
    eq = [k for k in elig if served.get(k) == {g06_der(elig[k])}]
    out["ir1_independent"] = {"eligible": len(elig), "served_text_equals_g06_derivative": len(eq),
                              "not_equal": len(elig) - len(eq),
                              "not_equal_copies": sorted(k[1] for k in elig if k not in set(eq))[:200]}
    # sign as S5 does, import into a fresh disposable site
    sums = sums_bytes(tree)
    (tree / SUMS).write_bytes(sums)
    sk, pub = load_dev_key(Path(a.dev_key))
    if dev_key_id(pub) != rel["signature"]["key_id"]:
        raise SystemExit("the development key is not the build's signing key")
    (tree / SIG).write_bytes(sk.sign(sums))
    register = register_from_bytes((code / "config/restricted_material.json").read_bytes())
    configure_site(site, exclusion_channel="none")
    res = import_release(tree, site, trusted_public_key=pub, mode="development", register=register)
    c16 = res.c16 or {}
    copies = c16.get("copies") or []
    elig_keys = {(k[0], k[1]) for k in elig}
    ec = [c for c in copies if (c["doc_id"], c["sha256"]) in elig_keys]
    out["import"] = {"activated": res.activated, "refused_reasons": res.refused_reasons[:20], "release_id": res.release_id,
                     "c16_contract": c16.get("contract"), "c16_generation": c16.get("corpus_generation_id"),
                     "c16_codes": c16.get("codes"),
                     "copies": len(copies), "eligible_copies_reported": len(ec),
                     "eligible_served": sum(1 for c in ec if c["served"]),
                     "eligible_not_served_codes": dict(collections.Counter(
                         ",".join(sorted(c.get("codes") or [])) for c in ec if not c["served"])),
                     "served_text_not_g06_bound": sum(1 for c in copies if "C16_SERVED_TEXT_NOT_G06_BOUND" in (c.get("codes") or [])),
                     "image_ocr_derivative_missing": sum(1 for c in copies if "C16_IMAGE_OCR_DERIVATIVE_MISSING" in (c.get("codes") or [])),
                     "verified": {k: len(v) for k, v in sorted(res.verified.items())}}
    out["seconds"] = round(time.time() - t0, 1)
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if not a.keep:
        shutil.rmtree(tree, ignore_errors=True)
        shutil.rmtree(site, ignore_errors=True)
    print(json.dumps({k: out[k] for k in ("label", "eligible", "ir1_independent", "import")}, indent=1)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
