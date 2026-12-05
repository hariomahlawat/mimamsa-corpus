"""Consumer-controlled re-projection of a producer exchange package (owner decision OD-C16-B01-CLS-01, 2026-12-05).

A producer exchange whose label-based classifications are not the contract's (R6: `c16_exchange_v21.py` at
`61256c56`, B01 classification report section 1) is refused by the strict `classification_issues` check, correctly.
The owner's resolution is on the CONSUMER side and leaves that check exactly as it is:

1. **Admitted set.** Every label-based relationship (basis FOLDER_PATH or FILENAME_PATTERN) is replaced by the output
   of the pinned adapter `adapters.classify_path` for every local observation of every identity; the local subject
   taxonomy comes from `adapters.local_subject_nodes`, and provision/instrument nodes the pinned targets need are
   carried over from the producer taxonomy with their parents. Relationships on any other basis, and every
   identity, admission, anchor, reviewed record, receipt and derivative, are kept byte for byte. GENERATION.json's
   file list is recomputed and the accounting register's bound generation digest is rebound (and nothing else in it).
2. **Supplementary register (reference only).** The producer's own label-based relationships and taxonomy nodes are
   kept verbatim, with provenance back to the producer record, in a separate file outside the exchange and outside
   `registers/` (`supplementary/producer_classifications/`). It is never admitted, served or used for eligibility:
   no importer path reads it (the B01 C16 stage reads only `corpus-v2/` and `registers/`, and materialises nothing
   else), and in a signed bundle its bytes are covered by SHA256SUMS like every file.

Nothing here writes to the producer's package: it is read, and the re-projection is written to a new directory.
The output records the producer's transfer inventory digest and the digests of every replaced file (REPROJECTION.json)
and carries its own SHA256SUMS over the whole re-projected package (REPROJECTED_SHA256SUMS).

Tamper policy for the supplementary register: **refused, never partially used.** `supplement_issues` checks the
manifest, the entries digest, the per-entry producer-record digest, the schema and the NONE effects; any difference
refuses the register (`load_supplement` raises). Admission is unaffected either way, because admission never reads
it; inside a signed bundle any byte change is a CHECKSUM_MISMATCH of the whole bundle (existing bundle integrity).
"""
from __future__ import annotations

import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

from . import KBUILD_DIR

FORMAT = "mimamsa-producer-classification-supplement/1"
SUPPLEMENT_DIR = "supplementary/producer_classifications"
SUPPLEMENT_MANIFEST = f"{SUPPLEMENT_DIR}/SUPPLEMENT.json"
SUPPLEMENT_ENTRIES = f"{SUPPLEMENT_DIR}/entries.jsonl"
SCHEMA_PATH = KBUILD_DIR / "schemas" / "PRODUCER_CLASSIFICATION_SUPPLEMENT_SCHEMA.json"
LABEL_BASES = ("FOLDER_PATH", "FILENAME_PATTERN")   # the bases `classification_issues` recomputes (importer c16.py)
NO_EFFECT = {"admission_effect": "NONE", "serving_effect": "NONE", "eligibility_effect": "NONE"}
REPLACED = ("exchange/relationships.jsonl", "exchange/taxonomy.jsonl", "exchange/GENERATION.json", "registers/source_accounting.json")
ACCOUNTING = "registers/source_accounting.json"


class ReprojectionRefused(Exception):
    def __init__(self, code: str, message: str, details=None):
        super().__init__(f"{code}: {message}")
        self.code, self.message, self.details = code, message, details or []


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def _contract():
    from mimamsa_contract.c16 import adapters, canonical
    return adapters, canonical


# ===================================================================================== the admitted set

def pinned_classifications(identities: list[dict]) -> tuple[list[dict], dict[str, list[str]]]:
    """The pinned adapter's relationships for every local observation, and the observed paths per collection."""
    adapters, _ = _contract()
    rels, paths = [], {}
    for d in identities:
        for o in d["provenance"].get("observations") or []:
            coll = str(o.get("collection", ""))
            if not coll.startswith("local:"):
                continue
            paths.setdefault(coll, []).append(o["relative_path"])
            rels += adapters.classify_path(o["relative_path"], doc_id=d["doc_id"], sha=d["source_copy"]["sha256"],
                                           subject_node=d["work_identity"]["graph_node_ref"], collection=coll,
                                           inventory_id=o.get("inventory_id"))
    return rels, paths


def _node_ids(obj) -> set[str]:
    """Every taxonomy node id a record refers to (target/subject node ids and graph_node_ref strings)."""
    out: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("node_id", "graph_node_ref") and isinstance(v, str):
                out.add(v)
            else:
                out |= _node_ids(v)
    elif isinstance(obj, list):
        for v in obj:
            out |= _node_ids(v)
    return out


def reproject_exchange(identities: list[dict], relationships: list[dict], taxonomy: list[dict]) -> tuple[list[dict], list[dict], dict]:
    """(relationships, taxonomy, stats) of the admitted set. Pure; the inputs are not modified."""
    adapters, canonical = _contract()
    kept = [r for r in relationships if r.get("evidentiary_basis") not in LABEL_BASES]
    pinned, paths = pinned_classifications(identities)
    rels = kept + pinned
    ids = [r["relationship_id"] for r in rels]
    if len(ids) != len(set(ids)):
        raise ReprojectionRefused("REPROJECTION_DUPLICATE_RELATIONSHIP", "a kept relationship has the id of a pinned-adapter relationship")
    tax: dict[str, dict] = {}
    for coll, ps in sorted(paths.items()):
        for t in adapters.local_subject_nodes(ps, coll):
            tax[t["node_id"]] = t
    old = {t["node_id"]: t for t in taxonomy}

    def bring(nid: str) -> None:
        if nid in tax or nid not in old:
            return
        tax[nid] = old[nid]
        for p in old[nid].get("parent_ids") or []:
            bring(p)
    for r in pinned:
        n = r["target"].get("node_id") if r["target"].get("resolved") else None
        if n and n.startswith("PROV:"):
            bring("INSTCODE:" + n.split(":")[1])
            bring(n)
    for rec in kept + identities:   # nodes that kept records and identities refer to stay available
        for n in sorted(_node_ids(rec)):
            bring(n)
    # the consumer never invents taxonomy: a resolved pinned target must be a producer (or local subject) node
    absent = sorted({r["target"]["node_id"] for r in pinned if r["target"].get("resolved") and r["target"].get("node_id") not in tax})
    if absent:
        raise ReprojectionRefused("REPROJECTION_TAXONOMY_MISSING",
                                  f"{len(absent)} node(s) the pinned adapter resolves are not in the producer taxonomy", absent[:20])
    taxonomy_out = [tax[k] for k in sorted(tax)]
    stats = {"relationships": len(rels), "kept_non_label_relationships": len(kept), "pinned_relationships": len(pinned),
             "pinned_provision_relationships": sum(r["category"] == "associated_with_provision" for r in pinned),
             "pinned_provision_unresolved_candidates": sum(r["category"] == "associated_with_provision" and not r["target"]["resolved"] for r in pinned),
             "taxonomy_nodes": len(taxonomy_out), "producer_label_relationships": len(relationships) - len(kept),
             "producer_taxonomy_nodes": len(taxonomy)}
    return sorted(rels, key=lambda r: r["relationship_id"]), taxonomy_out, stats


# ===================================================================================== supplementary register

def supplement_entries(producer_rels_bytes: bytes, producer_tax_bytes: bytes, admitted_rels: list[dict], admitted_tax: list[dict],
                       provenance: dict) -> list[dict]:
    """Every producer label-based relationship and every producer taxonomy node, verbatim, as reference-only entries."""
    _, canonical = _contract()
    admitted = {canonical.canonical_bytes(r) for r in admitted_rels} | {canonical.canonical_bytes(t) for t in admitted_tax}
    out = []
    for kind, data, fname in (("relationship", producer_rels_bytes, "exchange/relationships.jsonl"),
                              ("taxonomy_node", producer_tax_bytes, "exchange/taxonomy.jsonl")):
        for n, line in enumerate(data.decode("utf-8").splitlines(), 1):
            if not line.strip():
                continue
            rec = json.loads(line)
            if kind == "relationship" and rec.get("evidentiary_basis") not in LABEL_BASES:
                continue   # kept in the admitted set unchanged; nothing to supplement
            rsha = canonical.record_sha256(rec)
            out.append({"record_kind": "producer_classification_supplement_entry", "format": FORMAT,
                        "entry_id": "PCS-" + _sha(f"{kind}|{fname}|{n}|{rsha}".encode())[:32], "entry_kind": kind,
                        "status": "REFERENCE_ONLY_NOT_ADMITTED", **NO_EFFECT,
                        "pinned_adapter_equivalent": canonical.canonical_bytes(rec) in admitted,
                        "producer_record": rec, "producer_record_sha256": rsha,
                        "provenance": dict(provenance, producer_file=fname, producer_line=n,
                                           producer_file_sha256=_sha(data))})
    return sorted(out, key=lambda e: e["entry_id"])


def _entries_bytes(entries: list[dict]) -> bytes:
    _, canonical = _contract()
    return b"".join(canonical.canonical_bytes(e) + b"\n" for e in entries)


def _schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def schema_sha256() -> str:
    """Digest of the schema's canonical JSON (independent of line endings in a checkout)."""
    _, canonical = _contract()
    return canonical.record_sha256(_schema())


def supplement_issues(pkg: Path) -> list[dict]:
    """Every reason to refuse the supplementary register of a re-projected package (empty when sound)."""
    import jsonschema
    _, canonical = _contract()
    pkg = Path(pkg)
    out = []

    def bad(code, msg, where=""):
        out.append({"code": code, "message": msg, "where": where})
    try:
        man = json.loads((pkg / SUPPLEMENT_MANIFEST).read_text(encoding="utf-8"))
        data = (pkg / SUPPLEMENT_ENTRIES).read_bytes()
    except (OSError, ValueError, UnicodeDecodeError):
        bad("SUPPLEMENT_MISSING", "SUPPLEMENT.json or entries.jsonl is absent or unreadable")
        return out
    schema = _schema()
    v = jsonschema.Draft202012Validator(dict(schema, **{"$ref": "#/$defs/manifest"}))
    for e in v.iter_errors(man):
        bad("SUPPLEMENT_SCHEMA", e.message[:200], "SUPPLEMENT.json")
    if man.get("schema_sha256") != schema_sha256():
        bad("SUPPLEMENT_SCHEMA", "schema_sha256 is not the committed schema", "SUPPLEMENT.json")
    if man.get("entries_sha256") != _sha(data):
        bad("SUPPLEMENT_DIGEST", "entries.jsonl does not hash to the manifest's entries_sha256", "entries.jsonl")
    ev = jsonschema.Draft202012Validator(dict(schema, **{"$ref": "#/$defs/entry"}))
    entries = []
    for n, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
        try:
            e = json.loads(line)
        except ValueError:
            bad("SUPPLEMENT_SCHEMA", "entry is not JSON", f"entries.jsonl:{n}")
            continue
        entries.append(e)
        for err in ev.iter_errors(e):
            bad("SUPPLEMENT_SCHEMA", err.message[:200], f"entries.jsonl:{n}")
            break
        if isinstance(e, dict) and isinstance(e.get("producer_record"), dict):
            if canonical.record_sha256(e["producer_record"]) != e.get("producer_record_sha256"):
                bad("SUPPLEMENT_ENTRY_DIGEST", "producer_record does not hash to producer_record_sha256", f"entries.jsonl:{n}")
    if man.get("entries") != len(entries):
        bad("SUPPLEMENT_COUNT", "entry count differs from the manifest", "SUPPLEMENT.json")
    return out


def load_supplement(pkg: Path) -> list[dict]:
    """The verified entries (reference only). Refuses the whole register on any issue; never returns a partial one."""
    issues = supplement_issues(pkg)
    if issues:
        raise ReprojectionRefused(issues[0]["code"], issues[0]["message"], issues)
    return [json.loads(x) for x in (Path(pkg) / SUPPLEMENT_ENTRIES).read_text(encoding="utf-8").splitlines() if x.strip()]


# ===================================================================================== package

def _files(root: Path) -> dict[str, Path]:
    return {p.relative_to(root).as_posix(): p for p in sorted(root.rglob("*")) if p.is_file()}


def reproject_package(src: Path, dst: Path) -> dict:
    """Re-project the producer package at `src` into the new directory `dst` (read-only on `src`). Returns a report of
    counts and digests only (no paths, labels or names from the producer's collection)."""
    _, canonical = _contract()
    src, dst = Path(src).resolve(), Path(dst).resolve()
    if dst.exists() and any(dst.iterdir()):
        raise ReprojectionRefused("REPROJECTION_OUTPUT_NOT_EMPTY", "the output directory must be new or empty")
    if dst == src or src in dst.parents:
        raise ReprojectionRefused("REPROJECTION_OUTPUT_INSIDE_INPUT", "the output must be outside the producer package")
    before = {rel: _sha(p.read_bytes()) for rel, p in _files(src).items()}
    ex = src / "exchange"
    for need in ("GENERATION.json", "identities.jsonl", "relationships.jsonl", "taxonomy.jsonl"):
        if not (ex / need).is_file():
            raise ReprojectionRefused("REPROJECTION_INPUT", f"the producer package has no exchange/{need}")
    if not (src / ACCOUNTING).is_file():
        raise ReprojectionRefused("REPROJECTION_INPUT", f"the producer package has no {ACCOUNTING}")
    rels_b, tax_b, gen_b = (ex / "relationships.jsonl").read_bytes(), (ex / "taxonomy.jsonl").read_bytes(), (ex / "GENERATION.json").read_bytes()
    ids = _jl(ex / "identities.jsonl")
    rels, tax, stats = reproject_exchange(ids, [json.loads(x) for x in rels_b.decode("utf-8").splitlines() if x.strip()],
                                          [json.loads(x) for x in tax_b.decode("utf-8").splitlines() if x.strip()])
    new_rels_b, new_tax_b = canonical.dumps_jsonl(rels), canonical.dumps_jsonl(tax)
    man = json.loads(gen_b)
    files = {"relationships.jsonl": new_rels_b, "taxonomy.jsonl": new_tax_b}
    for f in man.get("files") or []:
        b = files.get(f["path"])
        if b is None:
            b = (ex / f["path"]).read_bytes()
        f["sha256"], f["records"] = _sha(b), sum(1 for x in b.split(b"\n") if x)
    new_gen_b = json.dumps(man, indent=1, sort_keys=True).encode() + b"\n"
    old_gen, new_gen = _sha(gen_b), _sha(new_gen_b)
    # the producer generation digest may be bound in exactly one place we rebind: the accounting register
    acc_b = (src / ACCOUNTING).read_bytes()
    if acc_b.count(old_gen.encode()) != 1:
        raise ReprojectionRefused("REPROJECTION_ACCOUNTING_BINDING", "the accounting register does not bind the producer GENERATION.json digest exactly once")
    # only files that travel to a site matter (the exchange and registers/); the producer's own reports and its
    # TRANSFER_SHA256SUMS describe the producer's bytes and are kept as they are
    elsewhere = sorted(rel for rel, p in _files(src).items()
                       if rel.startswith(("exchange/", "registers/")) and rel not in REPLACED and old_gen.encode() in p.read_bytes())
    if elsewhere:
        raise ReprojectionRefused("REPROJECTION_GENERATION_BOUND_ELSEWHERE",
                                  f"{len(elsewhere)} other file(s) bind the producer GENERATION.json digest; rebinding them is not defined")
    new_acc_b = acc_b.replace(old_gen.encode(), new_gen.encode())
    transfer = src / "TRANSFER_SHA256SUMS"
    provenance = {"producer_generation_manifest_sha256": old_gen,
                  "producer_transfer_inventory_sha256": _sha(transfer.read_bytes()) if transfer.is_file() else None}
    entries = supplement_entries(rels_b, tax_b, rels, tax, provenance)
    entries_b = _entries_bytes(entries)
    supp = {"record_kind": "producer_classification_supplement", "format": FORMAT, "schema_sha256": schema_sha256(),
            "entries_path": "entries.jsonl", "entries_sha256": _sha(entries_b), "entries": len(entries),
            "by_kind": dict(sorted(Counter(e["entry_kind"] for e in entries).items())),
            "pinned_adapter_equivalent": sum(e["pinned_adapter_equivalent"] for e in entries),
            "status": "REFERENCE_ONLY_NOT_ADMITTED", **NO_EFFECT,
            "producer": dict(provenance, relationships_sha256=_sha(rels_b), taxonomy_sha256=_sha(tax_b)),
            "reprojected": {"generation_manifest_sha256": new_gen, "relationships_sha256": _sha(new_rels_b), "taxonomy_sha256": _sha(new_tax_b)},
            "adapter": {"module": "mimamsa_contract.c16.adapters", "functions": ["classify_path", "local_subject_nodes"],
                        "rules": ["C16-FN-PROVLIST@1.1", "C16-FOLDER-PROVLIST@1.1", "C16-FOLDER-SUBJECT@1.1"]},
            "contract_status": "PROPOSED_ADDITIVE_2_1_ITEM_12_UNDER_INDEPENDENT_REVIEW"}
    shutil.copytree(src, dst, dirs_exist_ok=True)
    (dst / "exchange" / "relationships.jsonl").write_bytes(new_rels_b)
    (dst / "exchange" / "taxonomy.jsonl").write_bytes(new_tax_b)
    (dst / "exchange" / "GENERATION.json").write_bytes(new_gen_b)
    (dst / ACCOUNTING).write_bytes(new_acc_b)
    (dst / SUPPLEMENT_DIR).mkdir(parents=True, exist_ok=True)
    (dst / SUPPLEMENT_ENTRIES).write_bytes(entries_b)
    (dst / SUPPLEMENT_MANIFEST).write_bytes(json.dumps(supp, indent=1, sort_keys=True).encode() + b"\n")
    record = {"record_kind": "consumer_reprojection", "decision": "OD-C16-B01-CLS-01 (owner, 2026-12-05)",
              "tool": "mimamsa_kbuild.reprojection", "producer": provenance,
              "replaced": {rel: {"producer_sha256": before[rel], "reprojected_sha256": _sha((dst / rel).read_bytes())} for rel in REPLACED},
              "added": [SUPPLEMENT_MANIFEST, SUPPLEMENT_ENTRIES], "stats": stats,
              "note": "every other file is byte-identical to the producer package (TRANSFER_SHA256SUMS describes the producer's bytes)"}
    (dst / "REPROJECTION.json").write_bytes(json.dumps(record, indent=1, sort_keys=True).encode() + b"\n")
    sums = "".join(f"{_sha(p.read_bytes())}  {rel}\n" for rel, p in _files(dst).items() if rel != "REPROJECTED_SHA256SUMS")
    (dst / "REPROJECTED_SHA256SUMS").write_text(sums, encoding="utf-8", newline="\n")
    after_src = {rel: _sha(p.read_bytes()) for rel, p in _files(src).items()}
    if after_src != before:
        raise ReprojectionRefused("REPROJECTION_INPUT_CHANGED", "the producer package changed during re-projection")
    unchanged = sorted(rel for rel in before if rel not in REPLACED and _sha((dst / rel).read_bytes()) == before[rel])
    return {"stats": stats, "producer_generation_manifest_sha256": old_gen, "reprojected_generation_manifest_sha256": new_gen,
            "files_unchanged": len(unchanged), "files_replaced": len(REPLACED), "files_added": 4,
            "supplement": {k: supp[k] for k in ("entries", "by_kind", "pinned_adapter_equivalent", "entries_sha256")}}


def bundle_extra_files(pkg: Path) -> dict[str, tuple[bytes, str]]:
    """The files a signed development bundle carries for a re-projected package (all kind 'other' except texts):
    corpus-v2/<exchange>, registers/*, text/<derivatives>, and the reference-only supplementary register."""
    pkg = Path(pkg)
    extra = {f"corpus-v2/{p.name}": (p.read_bytes(), "other") for p in sorted((pkg / "exchange").iterdir()) if p.is_file()}
    # the register files a site reads (contract 2.1 transport): the accounting register, typed receipt artefacts and
    # v7 candidate sets. Producer-side summaries kept in the package (e.g. a typed-gate receipt register or a candidate
    # set digest file) are not transport files: under registers/ a site refuses them as stray receipt artefacts.
    from mimamsa_contract.c16 import receipts
    for rel, p in _files(pkg / "registers").items():
        path = f"registers/{rel}"
        if path == ACCOUNTING or receipts.RECEIPT_PATH.match(path) or (rel.startswith("candidate_sets/") and rel.endswith(".txt")):
            extra[path] = (p.read_bytes(), "other")
    for p in sorted((pkg / "derivatives").glob("*.txt")) if (pkg / "derivatives").is_dir() else []:
        extra[f"text/{p.name}"] = (p.read_bytes(), "text")
    for rel in (SUPPLEMENT_MANIFEST, SUPPLEMENT_ENTRIES):
        if (pkg / rel).is_file():
            extra[rel] = ((pkg / rel).read_bytes(), "other")
    return extra
