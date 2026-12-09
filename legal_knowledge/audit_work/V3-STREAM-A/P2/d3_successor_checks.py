"""V3 Stream A D-3: producer-side checks of a D-3 successor generation (route B 1.2.1), beyond strict contract 2.1.

The unchanged strict validator (WP2/wp2_validate_generation.py) proves the generation is contract-valid and that every
site-recomputable receipt verifies. These checks prove the D-3/D-4/D-5/R2 properties the owner decided, fail closed:

  D3_G06_NOT_SERVED             an eligible copy's effective G06 receipt names a derivative other than the served one
                                (G06 rule 2.0: page-OCR derivative where declared, else page-rederive)
  D3_SERVED_BYTES_MISSING       the served derivative is not in the generation at <dir>/<sha[:2]>/<sha>.txt
  D3_SERVED_BYTES_MISMATCH      a derivative file's bytes do not hash to its name / the receipt's derivative_sha256
  D3_SERVED_UNITS_MISMATCH      the served bytes' [[page N]] unit hashes differ from the G06 receipt payload
  D3_NATIVE_PROVENANCE_MISSING  a retained (non-served) derivative has no processing step saying it is retained and why
  D3_NATIVE_BYTES_MISSING       a retained derivative's bytes are not in the generation
  D3_NATIVE_RECEIPT_MISSING     an eligible copy whose binding changed lacks the superseded rule 1.0 G06 receipt
  D3_SERVED_PROVENANCE_MISSING  the served derivative's processing step does not say it is served
  D3_REVISION_RECORD_MISSING    a changed binding without an admission revision under the producer rule set
                                streama-route-b-admission 1.2 (owner decision Q2, 2026-12-09)
  D3_EXTRACTION_RUNTIME_MISSING GENERATION.json pinned_inputs.tools lacks the PyMuPDF and MuPDF entries
  D3_EXTRACTION_RUNTIME_UNPINNED  the recorded versions are not the pinned pair
  D3_G07_RUNTIME_UNRECORDED     IMAGE_ACCOUNTING receipts in a generation that does not record the extraction runtime
  D3_RECEIPT_CONFIG_UNRESOLVED  a receipt's (or the producer tool's) config_sha256 has no producer_config/<sha>.json
  D3_PREDECESSOR_POINTER_MISSING  no machine-readable succession record naming the predecessor and the original, or
                                they are not pinned in pinned_inputs.hf
  D3_G06_RULE_UNDEFINED         the bound producer configuration does not carry the G06 rule 2.0 definition
  D3_RULE_DISAGREES_WITH_BUNDLE (with --bundle) the rule's selection differs from the text a release actually serves

    python -I d3_successor_checks.py --repo <REPO> --stage <generation stage> [--bundle <release bundle>] --out <json>
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIRS = ("derivatives", "page_ocr", "image_ocr")
PAGE_OCR_PIPELINE = "v3a-page-ocr"
REDERIVE_PIPELINE = "c15-candidate-v7-pagelist"
SERVED_TAG = "G06 rule 2.0: served derivative. "
RETAINED_TAG = "G06 rule 2.0: retained, not served. "
EXPECTED_RUNTIME = {"PyMuPDF": "1.26.6", "MuPDF": "1.26.11"}
G06 = "G06_TEXT_DERIVATIVE_VERIFIED"
RULE_SET_D3 = {"id": "streama-route-b-admission", "version": "1.2"}    # owner decision Q2 (2026-12-09)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def split_pages(text: str) -> dict[int, str] | None:
    from mimamsa_contract.c16.evidence import split_pages as sp
    return sp(text)


def served_derivative(ident: dict) -> dict | None:
    ders = ident.get("text_derivatives") or []
    return (next((d for d in ders if d["pipeline_name"] == PAGE_OCR_PIPELINE), None)
            or next((d for d in ders if d["pipeline_name"] == REDERIVE_PIPELINE), None))


def load_stage(stage: Path) -> dict:
    ex = stage / "exchange"
    load = lambda n: [json.loads(x) for x in (ex / n).read_text(encoding="utf-8").splitlines() if x.strip()]  # noqa: E731
    receipts = {}
    rdir = stage / "registers/receipts"
    for p in sorted(rdir.glob("*.json")) if rdir.is_dir() else []:
        receipts[p.stem] = json.loads(p.read_bytes())
    configs = {}
    cdir = stage / "producer_config"
    for p in sorted(cdir.glob("*.json")) if cdir.is_dir() else []:
        configs[p.stem] = p.read_bytes()
    texts = {}
    for d in DIRS:
        for p in sorted((stage / d).rglob("*.txt")) if (stage / d).is_dir() else []:
            texts.setdefault(p.stem, (d, p.read_bytes()))
    return {"manifest": json.loads((ex / "GENERATION.json").read_bytes()), "identities": load("identities.jsonl"),
            "admissions": load("admissions.jsonl"), "receipts": receipts, "configs": configs, "texts": texts}


def check(g: dict, *, bundle_served: dict | None = None, expected_runtime: dict | None = EXPECTED_RUNTIME) -> dict:
    """g: load_stage() output (or an equivalent in-memory generation). Returns {"ok", "issues", "counts"}."""
    issues: list[dict] = []
    c = collections.Counter()

    def bad(code, where, msg=""):
        issues.append({"code": code, "where": where, "message": msg})

    man = g["manifest"]
    tools = man["pinned_inputs"]["tools"]
    # ---- R2 / D-5: extraction runtime recorded in GENERATION.json (the only place; never in receipts)
    rt = {t["name"]: t for t in tools if t["name"] in ("PyMuPDF", "MuPDF")}
    runtime_ok = set(rt) == {"PyMuPDF", "MuPDF"} and all(
        t.get("version") and t.get("commit") is None and t.get("config_sha256") is None for t in rt.values()) \
        and sum(1 for t in tools if t["name"] in ("PyMuPDF", "MuPDF")) == 2
    if not runtime_ok:
        bad("D3_EXTRACTION_RUNTIME_MISSING", "GENERATION.json", "pinned_inputs.tools needs one PyMuPDF and one MuPDF entry")
    elif expected_runtime and any(rt[k]["version"] != v for k, v in expected_runtime.items()):
        bad("D3_EXTRACTION_RUNTIME_UNPINNED", "GENERATION.json", str({k: rt[k]["version"] for k in rt}))
    g07 = [s for s, r in g["receipts"].items() if r["receipt_kind"] == "IMAGE_ACCOUNTING"]
    c["g07_receipts"] = len(g07)
    if g07 and not runtime_ok:
        bad("D3_G07_RUNTIME_UNRECORDED", "GENERATION.json", f"{len(g07)} IMAGE_ACCOUNTING receipts")
    # ---- producer configuration bound by config_sha256 (tool entry and every receipt)
    producer = [t for t in tools if t["name"] not in ("PyMuPDF", "MuPDF")]
    cfg = None
    for t in producer:
        cb = g["configs"].get(t.get("config_sha256") or "")
        if cb is None or sha(cb) != t.get("config_sha256"):
            bad("D3_RECEIPT_CONFIG_UNRESOLVED", f"tool {t['name']}", "producer configuration not in producer_config/")
        else:
            cfg = json.loads(cb)
    for s, r in g["receipts"].items():
        cb = g["configs"].get(r["config_sha256"] or "")
        if cb is None or sha(cb) != r["config_sha256"]:
            bad("D3_RECEIPT_CONFIG_UNRESOLVED", s, "receipt config_sha256 not in producer_config/")
    # ---- D-4 succession record
    succ = (cfg or {}).get("succession") or {}
    pins = {(h["revision"], h["purpose"]) for h in man["pinned_inputs"]["hf"]}
    ok_ptr = True
    for key, word in (("predecessor_generation", "predecessor generation"), ("original_generation", "original generation")):
        ref = succ.get(key) or {}
        if not (ref.get("corpus_generation_id") and len(ref.get("generation_manifest_sha256") or "") == 64
                and len(ref.get("hf_revision") or "") == 40
                and any(rev == ref["hf_revision"] and p.startswith(f"{word} {ref['corpus_generation_id']}") for rev, p in pins)):
            ok_ptr = False
    if not ok_ptr or not succ.get("supersedes"):
        bad("D3_PREDECESSOR_POINTER_MISSING", "GENERATION.json", "succession record or its HF pins missing")
    g06rule = (cfg or {}).get("g06_rule") or {}
    if g06rule.get("version") != "2.0" or not g06rule.get("text"):
        bad("D3_G06_RULE_UNDEFINED", "producer configuration", "")
    # ---- G06 binds the served derivative; native provenance
    sup = {a.get("supersedes_admission_id") for a in g["admissions"]}
    eff = {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]): a for a in g["admissions"] if a["admission_id"] not in sup}
    by_copy = collections.defaultdict(list)
    for a in g["admissions"]:
        by_copy[(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"])].append(a)
    rec_by = collections.defaultdict(list)
    for s, r in g["receipts"].items():
        rec_by[(r["subject"]["source_copy_sha256"], r["gate_id"])].append(r)
    for ident in g["identities"]:
        key = (ident["doc_id"], ident["source_copy"]["sha256"])
        where = f"{key[0]}:{key[1][:12]}"
        sv = served_derivative(ident)
        hist = ident["provenance"]["processing_history"]
        step_for = lambda s: [h for h in hist if s in h["outputs"]]  # noqa: E731
        for d in ident["text_derivatives"]:
            ds = d["derivative_text_sha256"]
            steps = step_for(ds)
            if sv is not None and ds == sv["derivative_text_sha256"]:
                if not any((h.get("note") or "").startswith(SERVED_TAG) for h in steps):
                    bad("D3_SERVED_PROVENANCE_MISSING", where, ds[:12])
            else:
                c["retained_derivatives"] += 1
                if not any((h.get("note") or "").startswith(RETAINED_TAG) and len(h["note"]) > len(RETAINED_TAG) + 10
                           for h in steps):
                    bad("D3_NATIVE_PROVENANCE_MISSING", where, ds[:12])
                t = g["texts"].get(ds)
                if t is None or sha(t[1]) != ds:
                    bad("D3_NATIVE_BYTES_MISSING", where, ds[:12])
        a = eff.get(key)
        if a is None or not a["application_eligible"]:
            continue
        c["eligible"] += 1
        gate = next(x for x in a["gates"] if x["gate_id"] == G06)
        rd = (gate.get("receipt") or {}).get("derivative_sha256")
        want = sv["derivative_text_sha256"] if sv else None
        if bundle_served is not None and key in bundle_served:
            c["bundle_compared"] += 1
            if bundle_served[key] != want:
                bad("D3_RULE_DISAGREES_WITH_BUNDLE", where, f"rule {str(want)[:12]} bundle {str(bundle_served[key])[:12]}")
        if rd != want:
            bad("D3_G06_NOT_SERVED", where, f"receipt {str(rd)[:12]} served {str(want)[:12]}")
            continue
        c["g06_binds_served"] += 1
        t = g["texts"].get(rd)
        if t is None:
            bad("D3_SERVED_BYTES_MISSING", where, rd[:12])
            continue
        if sha(t[1]) != rd:
            bad("D3_SERVED_BYTES_MISMATCH", where, rd[:12])
            continue
        art = g["receipts"].get(gate["receipt"]["receipt_sha256"])
        pages = split_pages(t[1].decode("utf-8")) or {}
        units = [sha(pages[k].encode("utf-8")) for k in sorted(pages)]
        if art is None or art["derivative_sha256"] != rd or art["payload"]["unit_text_sha256"] != units:
            bad("D3_SERVED_UNITS_MISMATCH", where, rd[:12])
        rule1 = next((d for d in ident["text_derivatives"] if d["pipeline_name"] == REDERIVE_PIPELINE), None)
        if rule1 is not None and rule1["derivative_text_sha256"] != rd:
            c["binding_changed"] += 1
            if a["rule_set"] != RULE_SET_D3 or not any("G06 rule 2.0" in r for r in a["reasons"]):
                bad("D3_REVISION_RECORD_MISSING", where, "")
            olds = [r for r in rec_by[(key[1], G06)] if r["derivative_sha256"] == rule1["derivative_text_sha256"]
                    and r["rule"]["version"] == "1.0"]
            if not olds or (art or {}).get("supersedes_receipt_sha256") is None:
                bad("D3_NATIVE_RECEIPT_MISSING", where, "")
    out = {"ok": not issues, "issues": issues[:200], "issue_counts": dict(collections.Counter(i["code"] for i in issues)),
           "counts": dict(sorted(c.items()))}
    return out


def bundle_served_map(bundle: Path) -> dict:
    """(doc_id, copy sha256) -> sha256 of the text the release serves for that document (text/<doc_id>.txt)."""
    out = {}
    for line in (bundle / "data/documents.jsonl").read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        p = bundle / "text" / f"{d['doc_id']}.txt"
        if p.is_file():
            out[(d["doc_id"], d["source_copy"]["sha256"])] = sha(p.read_bytes())
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--stage", required=True)
    ap.add_argument("--bundle")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    sys.path[:0] = [str(Path(a.repo) / "app/contract")]
    g = load_stage(Path(a.stage))
    res = check(g, bundle_served=bundle_served_map(Path(a.bundle)) if a.bundle else None)
    res = {"record_kind": "v3_streamA_d3_successor_checks", "corpus_generation_id": g["manifest"]["corpus_generation_id"],
           "bundle_cross_check": bool(a.bundle), **res}
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: res[k] for k in ("corpus_generation_id", "ok", "issue_counts", "counts")}, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
