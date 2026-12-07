"""WP-2 (finding F-1C): inventory and reconciliation of the eligible C16 copies whose G06 derivative the site cannot find.

Read-only. For every eligible effective admission of the pinned producer generation it records the copy, every
declared derivative, the derivative the G06 receipt names, where those bytes exist locally (generation folders,
HF tree at the pinned revision, the content-addressed HF caches, the v7 package) and whether they hash correctly,
the provenance of the derivative, the source identity checks and the generation membership; then it classifies the
copy. The population is the copies that a release built from the pinned generation ships WITHOUT the G06 derivative
bytes: (a) no generation file is NAMED by the derivative sha256 (what the central build's S1 looks for, by name) and
(b) the release's v1 text for the doc is not byte-identical to that derivative (the only other place the site's
importer finds text by sha256). Condition (b) is read from a reference release bundle (the P1b pilot).

Nothing in mimamsa_contract or mimamsa_kbuild is changed or wrapped; the v7 page lists are re-serialised with the
build's own `page_format.rederive` and the committed `app/kbuild/config/page_rederive.json`.

    python -I wp2_inventory.py --repo <REPO> --generation <reconstructed generation dir> --hf-tree <trees json at the pin>
        --v7-records <file> --v7-pages <file> --cas <dir> [--cas <dir> ...] --bundle <release bundle dir>
        --out-inventory WP2_INVENTORY.jsonl --out-summary WP2_INVENTORY_SUMMARY.json [--check]
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

GEN_ID = "CG-20261206-streama-c14-e4732b81"
GEN_MANIFEST_SHA256 = "0591ee5b58fb2b4bbb93c3f37b0866f3fd6772e3a6ad3d3f8b983328ffc7806e"
HF_REVISION = "2a9eeef413b85f845af8b34748a2db59d4754906"
GEN_HF_DIR = f"legal_knowledge/producer_generations/{GEN_ID}/"
PRODUCER_COMMIT = "8c5b237b9e04cbf0ef97161e8b9f18ece291d2ec"
V7_HF_REVISION = "217020dbd969e14c2373697f4094fa00557962a6"
DERIV_PIPE = "c15-candidate-v7-pagelist"
PAGE_OCR_PIPE = "v3a-page-ocr"
DIRS = ("derivatives", "image_ocr", "page_ocr")

# dispositions (one per copy)
D_IN_GEN_MISNAMED = "IN_GENERATION_PATH_BY_COPY_SHA_REPRODUCIBLE"
D_IN_GEN_MISNAMED_NOT_REPRO = "IN_GENERATION_PATH_BY_COPY_SHA_NOT_REPRODUCED"
D_V7_ONLY_REPRO = "V7_ONLY_REPRODUCIBLE"
D_V7_ONLY_NOT_REPRO = "V7_ONLY_NOT_REPRODUCIBLE"
D_IDENTITY_MISMATCH = "SOURCE_IDENTITY_MISMATCH"
D_ABSENT = "BYTES_ABSENT"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_blob(b: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").split("\n") if x.strip()]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("repo", "generation", "hf-tree", "v7-records", "v7-pages", "bundle", "out-inventory", "out-summary"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--cas", action="append", required=True, help="content-addressed cache dir (<sha[:2]>/<sha>); repeatable")
    ap.add_argument("--check", action="store_true", help="recompute and compare with the committed outputs")
    a = ap.parse_args(argv)
    repo, gen = Path(a.repo), Path(a.generation)
    sys.path[:0] = [str(repo / "app" / "contract"), str(repo / "app" / "kbuild")]
    import pymupdf
    from mimamsa_contract.c16.evidence import split_pages
    from mimamsa_kbuild import page_format

    # ---- pinned generation (reconstruction), verified against its pins
    man_b = (gen / "exchange" / "GENERATION.json").read_bytes()
    if sha(man_b) != GEN_MANIFEST_SHA256:
        raise SystemExit("reconstructed GENERATION.json is not the pinned manifest")
    man = json.loads(man_b)
    for f in man["files"]:
        if sha((gen / "exchange" / f["path"]).read_bytes()) != f["sha256"]:
            raise SystemExit(f"exchange file {f['path']} does not hash to the manifest")
    ids = jsonl(gen / "exchange" / "identities.jsonl")
    adms = jsonl(gen / "exchange" / "admissions.jsonl")
    sup = {x.get("supersedes_admission_id") for x in adms}
    eff = {(x["subject"]["doc_id"], x["subject"]["source_copy_sha256"]): x for x in adms if x["admission_id"] not in sup}
    gen_files: dict[str, dict[str, Path]] = {d: {} for d in DIRS}      # dir -> stem -> path
    for d in DIRS:
        for p in (gen / d).rglob("*.txt"):
            gen_files[d][p.stem] = p
    tree = json.loads(Path(a.hf_tree).read_text(encoding="utf-8"))
    cas = [Path(c) for c in a.cas]

    def in_cas(h: str) -> bool:
        return any((c / h[:2] / h).is_file() for c in cas)

    def original(h: str) -> bytes | None:
        for c in cas:
            p = c / h[:2] / h
            if p.is_file():
                b = p.read_bytes()
                if sha(b) == h:
                    return b
        return None

    # ---- v7 package (pinned by the generation manifest at 217020db)
    v7_rec_b, v7_pages_b = Path(a.v7_records).read_bytes(), Path(a.v7_pages).read_bytes()
    v7_pins = {"records_sha256": sha(v7_rec_b), "pages_sha256": sha(v7_pages_b)}
    v7_by_sha = {}
    for x in v7_rec_b.decode("utf-8").split("\n"):
        if x.strip():
            r = json.loads(x)
            v7_by_sha.setdefault(r["original_sha256"], []).append(r)

    # ---- reference release bundle: what the site's importer can find by sha256 (kind text)
    rel = json.loads((Path(a.bundle) / "RELEASE.json").read_text(encoding="utf-8"))
    bundle_text = {f["sha256"]: f["path"] for f in rel["files"] if f.get("kind") == "text"}
    v1_text_of = {f["path"][len("text/"):-len(".txt")]: f["sha256"] for f in rel["files"]
                  if f.get("kind") == "text" and f["path"].startswith("text/")}
    in_bundle_gen = json.loads((Path(a.bundle) / "corpus-v2" / "GENERATION.json").read_bytes()).get("corpus_generation_id")

    page_cfg_b = (repo / "app/kbuild/config/page_rederive.json").read_bytes()
    page_cfg = page_format.load_config(page_cfg_b)
    tool_pins = {"page_format_blob_head": git(repo, "rev-parse", "HEAD:app/kbuild/mimamsa_kbuild/page_format.py"),
                 "page_format_blob_producer": git(repo, "rev-parse", f"{PRODUCER_COMMIT}:app/kbuild/mimamsa_kbuild/page_format.py"),
                 "page_rederive_config_sha256": sha(page_cfg_b),
                 "page_rederive_config_blob_producer": git(repo, "rev-parse", f"{PRODUCER_COMMIT}:app/kbuild/config/page_rederive.json"),
                 "page_rederive_config_blob_head": git(repo, "rev-parse", "HEAD:app/kbuild/config/page_rederive.json"),
                 "route_b_blob_producer": git(repo, "rev-parse", f"{PRODUCER_COMMIT}:legal_knowledge/audit_work/V3-STREAM-A/P2/build_route_b.py")}

    # population: eligible copies whose G06 derivative is (a) not named in the generation and (b) not the v1 text
    need_pages: set[str] = set()
    rows_pre = []
    eligible_total = not_named = 0
    for ident in ids:
        key = (ident["doc_id"], ident["source_copy"]["sha256"])
        adm = eff.get(key)
        if not adm or adm["application_eligible"] is not True:
            continue
        eligible_total += 1
        g06 = next(g for g in adm["gates"] if g["gate_id"] == "G06_TEXT_DERIVATIVE_VERIFIED")
        dsha = g06["receipt"]["derivative_sha256"]
        if any(dsha in gen_files[d] for d in DIRS):
            continue
        not_named += 1
        if v1_text_of.get(ident["doc_id"]) == dsha or dsha in bundle_text:
            continue
        rows_pre.append((ident, adm, g06))
        for r in v7_by_sha.get(key[1], []):
            need_pages.add(r["doc_id"])
    pages: dict[str, dict[int, str]] = {}
    with gzip.open(Path(a.v7_pages), "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                did, pg, text = json.loads(line)
                if did in need_pages:
                    pages.setdefault(did, {})[int(pg)] = text

    out_rows, counts = [], collections.Counter()
    for ident, adm, g06 in sorted(rows_pre, key=lambda t: (t[0]["doc_id"], t[0]["source_copy"]["sha256"])):
        doc, h = ident["doc_id"], ident["source_copy"]["sha256"]
        dsha = g06["receipt"]["derivative_sha256"]
        art_p = gen / "registers" / "receipts" / f"{g06['receipt']['receipt_sha256']}.json"
        art_b = art_p.read_bytes() if art_p.is_file() else None
        art = json.loads(art_b) if art_b and sha(art_b) == g06["receipt"]["receipt_sha256"] else None
        ders = []
        for t in ident["text_derivatives"]:
            ts = t["derivative_text_sha256"]
            folder = "page_ocr" if t["pipeline_name"] == PAGE_OCR_PIPE else "derivatives"
            by_name = gen_files[folder].get(ts)
            by_copy = gen_files["derivatives"].get(h) if t["pipeline_name"] == DERIV_PIPE else None
            loc = {}
            for label, p in (("generation_path_by_derivative_sha", by_name), ("generation_path_by_copy_sha", by_copy)):
                if p is not None:
                    b = p.read_bytes()
                    rel_p = p.relative_to(gen).as_posix()
                    hf = tree.get(GEN_HF_DIR + rel_p)
                    loc[label] = {"path": rel_p, "sha256_ok": sha(b) == ts,
                                  "hf_tree_at_pin": hf is not None, "hf_git_blob_ok": bool(hf and hf["blob_id"] == git_blob(b))}
            loc["hf_cas"] = in_cas(ts)
            loc["release_bundle_text"] = ts in bundle_text
            ders.append({"derivative_id": t["derivative_id"], "pipeline": f"{t['pipeline_name']}/{t['pipeline_version']}",
                         "methods": t["methods"], "sha256": ts, "coverage": t["coverage"],
                         "ocr_engine": (t.get("ocr_config") or {}).get("engine"), "named_by_g06": ts == dsha, "locations": loc})
        named = next((d for d in ders if d["named_by_g06"]), None)
        # v7 package and reproduction with the committed tool
        v7r = v7_by_sha.get(h, [])
        v7 = v7r[0] if len(v7r) == 1 else None
        repro = {"v7_records_for_copy": len(v7r), "v7_doc_id": v7["doc_id"] if v7 else None}
        rederived = None
        if v7 and v7["doc_id"] in pages:
            try:
                rb, pmap, _ = page_format.rederive(page_list=pages[v7["doc_id"]], config=page_cfg)
                rederived = rb
                want = v7.get("page_text_sha256") or []
                repro.update({"rederived_sha256": sha(rb), "rederived_equals_g06": sha(rb) == dsha,
                              "pages_equal_v7_page_text_sha256": len(want) == len(pmap) and all(
                                  sha(pmap[k].encode("utf-8")) == want[k - 1] for k in sorted(pmap))})
            except ValueError as exc:
                repro["rederive_refused"] = str(exc)[:200]
        gen_bytes = None
        if named and "generation_path_by_copy_sha" in named["locations"]:
            gen_bytes = (gen / named["locations"]["generation_path_by_copy_sha"]["path"]).read_bytes()
        repro["generation_bytes_equal_rederived"] = gen_bytes is not None and rederived is not None and gen_bytes == rederived
        units = None
        if gen_bytes is not None:
            sp = split_pages(gen_bytes.decode("utf-8")) or {}
            units = [sha(sp[n].encode("utf-8")) for n in sorted(sp)]
        receipt = {"receipt_sha256": g06["receipt"]["receipt_sha256"], "artefact_present_and_hashes": art is not None,
                   "artefact_derivative_sha256": art["derivative_sha256"] if art else None,
                   "artefact_producer": (art or {}).get("producer"),
                   "site_unit_hashes_equal_receipt_payload": bool(art and units is not None and units == art["payload"]["unit_text_sha256"])}
        # source identity
        orig = original(h)
        n_pages = None
        if orig is not None:
            with pymupdf.open(stream=orig, filetype="pdf") as pdf:
                n_pages = len(pdf)
        ident_chk = {"original_in_cas_and_rehashes": orig is not None, "original_pages": n_pages,
                     "v7_original_sha256_equal": bool(v7 and v7["original_sha256"] == h),
                     "v7_doc_id_matches": bool(v7 and v7["doc_id"].lower() == doc),
                     "v7_page_count": v7["page_count"] if v7 else None,
                     "coverage_units_total": named["coverage"]["units_total"] if named else None,
                     "receipt_subject_matches": bool(art and art["subject"] == {"doc_id": doc, "source_copy_sha256": h}),
                     "receipt_generation_matches": bool(art and art["corpus_generation_id"] == GEN_ID)}
        ident_chk["source_identity_match"] = (ident_chk["original_in_cas_and_rehashes"] and ident_chk["v7_original_sha256_equal"]
                                              and ident_chk["v7_doc_id_matches"] and ident_chk["receipt_subject_matches"]
                                              and n_pages == ident_chk["v7_page_count"] == ident_chk["coverage_units_total"])
        g07 = next(g for g in adm["gates"] if g["gate_id"] == "G07_EMBEDDED_IMAGES_ACCOUNTED")
        membership = {"generation": GEN_ID, "identity": True, "admission_id": adm["admission_id"], "admission_revision": adm["revision"],
                      "decision": adm["decision"], "application_eligible": adm["application_eligible"],
                      "in_reference_bundle_generation": in_bundle_gen == GEN_ID}
        v1 = v1_text_of.get(doc)
        other = [d for d in ders if not d["named_by_g06"]]
        served = {"v1_text_sha256": v1, "v1_text_is_g06_derivative": v1 == dsha,
                  "v1_text_is_other_derivative": next((d["pipeline"] for d in other if d["sha256"] == v1), None)}
        loc = (named or {}).get("locations", {})
        in_gen = (loc.get("generation_path_by_copy_sha") or {}).get("sha256_ok") and (loc.get("generation_path_by_copy_sha") or {}).get("hf_git_blob_ok")
        repro_ok = bool(repro.get("rederived_equals_g06") and repro.get("pages_equal_v7_page_text_sha256")
                        and repro["generation_bytes_equal_rederived"] and receipt["site_unit_hashes_equal_receipt_payload"])
        if not ident_chk["source_identity_match"]:
            disp = D_IDENTITY_MISMATCH
        elif in_gen:
            disp = D_IN_GEN_MISNAMED if repro_ok else D_IN_GEN_MISNAMED_NOT_REPRO
        elif rederived is not None:
            disp = D_V7_ONLY_REPRO if repro.get("rederived_equals_g06") else D_V7_ONLY_NOT_REPRO
        else:
            disp = D_ABSENT
        counts[disp] += 1
        f1b = g07["result"] == "PASS" and bool(ident["embedded_images"])
        counts["also_F1B_pdf_images" if f1b else "F1C_only"] += 1
        out_rows.append({"doc_id": doc, "source_copy_sha256": h, "source_copy_bytes": ident["source_copy"]["bytes"],
                         "g06_derivative_sha256": dsha, "derivatives": ders, "receipt": receipt, "reproduction": repro,
                         "source_identity": ident_chk, "membership": membership, "served_text_in_reference_release": served,
                         "embedded_images": len(ident["embedded_images"]) if isinstance(ident["embedded_images"], list) else None,
                         "also_affected_by_F1B": f1b, "disposition": disp,
                         "receipt_should_name": "UNCHANGED (the G06-verified page-rederive derivative; already in the generation)"
                         if disp == D_IN_GEN_MISNAMED else "PRODUCER_DECISION"})
    summary = {"record_kind": "v3_streamA_wp2_inventory_summary", "corpus_generation_id": GEN_ID,
               "generation_manifest_sha256": GEN_MANIFEST_SHA256, "hf_revision": HF_REVISION,
               "producer_commit": PRODUCER_COMMIT, "v7_package_hf_revision": V7_HF_REVISION, "v7_inputs": v7_pins,
               "tool_pins": tool_pins, "reference_release_id": rel.get("release_id"),
               "eligible_copies": eligible_total, "eligible_g06_derivative_not_named_in_generation": not_named,
               "population": len(out_rows), "counts": dict(sorted(counts.items())),
               "generation_derivative_files": {d: len(gen_files[d]) for d in DIRS},
               "derivatives_folder_named_by_copy_sha": len(set(gen_files["derivatives"]) & {i["source_copy"]["sha256"] for i in ids})}
    inv_b = "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in out_rows).encode("utf-8")
    summary["inventory_sha256"] = sha(inv_b)
    sum_b = (json.dumps(summary, indent=1, sort_keys=True) + "\n").encode("utf-8")
    if a.check:
        ok = Path(a.out_inventory).read_bytes() == inv_b and Path(a.out_summary).read_bytes() == sum_b
        print(json.dumps({"check": "OK" if ok else "DIFFERS"}))
        return 0 if ok else 1
    Path(a.out_inventory).write_bytes(inv_b)
    Path(a.out_summary).write_bytes(sum_b)
    print(json.dumps({k: summary[k] for k in ("eligible_copies", "eligible_g06_derivative_not_named_in_generation",
                                              "population", "counts")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
