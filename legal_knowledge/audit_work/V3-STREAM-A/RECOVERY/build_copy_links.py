"""Copy links: each truncated original of TRUNCATED_RECOVERY_REGISTER.jsonl with disposition RECOVERED_IN_CORPUS, linked
(never merged) to its verified complete copy. Owner directive 2026-12-08: link the truncated originals to their verified
complete alternate copies, preserving original identities, hashes, provenance and withdrawal history.

Read-only over the build tree and the content-addressed HF caches; no network. Every link is re-verified from the bytes,
independently of the register's own verdict, and the run FAILS (exit 1, nothing written) if any check fails:

  - both files are found locally and hash to the register's sha256 and byte counts;
  - the truncated bytes are a strict byte prefix of the complete bytes;
  - F-2 (app/kbuild/mimamsa_kbuild/pdf_completeness.py, executed from source): truncated copy TRUNCATED, complete copy
    COMPLETE_TAIL; PDFium (pypdfium2, the build's reader) opens the complete copy;
  - every /ByteRange present (c + d of the last one) equals the complete copy's size;
  - every complete-copy doc_id is tied to the complete sha256 by its v1 metadata record or its bundle record, and at
    least one of them carries the truncated copy's case number in its TEXT and its issue_date in METADATA (filenames are
    never used);
  - no copy, doc_id or raw path matches config/restricted_material.json, and no record carries an access marking;
  - every output record validates against schema/copy_link.schema.json.

Nothing here changes either copy's doc_id, sha256, bytes, metadata record or provenance; the output is one additive
file. Relevance of the items is NOT decided here.

    python -I build_copy_links.py --build <BUILD> --extra-cas <SCRATCH>/v3exec/hfcache/cas --created-at <ISO time>
                                  [--stem v3a_2026-12-08] [--check --repo-commit <commit the output names>]

Output (next to this script): <stem>_copy_links.jsonl. --check regenerates and compares byte for byte. The produced_by
block names this file's sha256 and the repository commit, which must contain this file unchanged (commit the tool
first, then generate).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 4))
REGISTER = os.path.join(HERE, "TRUNCATED_RECOVERY_REGISTER.jsonl")
REGISTER_REL = "legal_knowledge/audit_work/V3-STREAM-A/RECOVERY/TRUNCATED_RECOVERY_REGISTER.jsonl"
TOOL_REL = "legal_knowledge/audit_work/V3-STREAM-A/RECOVERY/build_copy_links.py"
RULE_REL = "app/kbuild/mimamsa_kbuild/pdf_completeness.py"
HF_REPO_DIR = "hariomahlawat--mimamsa-corpus"
DEFAULT_STEM = "v3a_2026-12-08"
SCHEMA_VERSION = "1.0.0"
REGISTER_ROW_KEYS = ("doc_id", "sha256", "md5", "bytes", "build_reason", "case_numbers", "cnr", "issue_date", "court",
                     "source_url", "host", "host_class", "source_system", "retrieved_at", "recorded_bytes_raw_manifest",
                     "sha256_agrees", "f2_classification", "pdfium", "signature_byterange_complete_bytes", "head",
                     "recovered_by", "disposition", "disposition_basis", "_provenance")
META_PROVENANCE_KEYS = ("source", "source_url", "source_aliases", "retrieved_at", "sha256", "raw_path", "mime_type",
                        "original_filename", "source_record", "curation_note", "status", "status_note", "status_as_of",
                        "access_marking")
BUNDLE_KEYS = ("provenance", "source_copy", "restriction")
CHANGE_LISTS = ("added", "updated", "newly_superseded", "withdrawn", "status_changed")

sys.path.insert(0, HERE)
import build_recovery_register as brr          # noqa: E402  helpers only (regexes, /ByteRange); no verdict reused


class LinkError(Exception):
    """A link failed re-verification. Never caught inside the generator: the run stops."""


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------------------------- pure checks (tested)

def f2_summary(cls: dict) -> dict:
    return {"class": cls["class"], "eof_markers": cls["eof_markers"], "bytes_after_last_eof": cls["bytes_after_last_eof"],
            "follows": cls.get("follows")}


def verify_bytes(t_data: bytes, c_data: bytes, *, t_sha: str, t_bytes: int, c_sha: str, c_bytes: int, classify,
                 pdf_pages) -> dict:
    """Byte-level re-verification of one link. Returns the evidence or raises LinkError."""
    if sha256(t_data) != t_sha or len(t_data) != t_bytes:
        raise LinkError(f"truncated copy: sha256/bytes differ from the register ({t_sha[:12]})")
    if sha256(c_data) != c_sha or len(c_data) != c_bytes:
        raise LinkError(f"complete copy: sha256/bytes differ from the register ({c_sha[:12]})")
    if not (len(c_data) > len(t_data) and c_data[:len(t_data)] == t_data):
        raise LinkError(f"{t_sha[:12]} is not a strict byte prefix of {c_sha[:12]}")
    tc, cc = classify(t_data), classify(c_data)
    if tc["class"] != "TRUNCATED":
        raise LinkError(f"truncated copy {t_sha[:12]}: F-2 class {tc['class']}, expected TRUNCATED")
    if cc["class"] != "COMPLETE_TAIL":
        raise LinkError(f"complete copy {c_sha[:12]}: F-2 class {cc['class']}, expected COMPLETE_TAIL")
    c_pages = pdf_pages(c_data)
    if not c_pages:
        raise LinkError(f"complete copy {c_sha[:12]}: PDFium does not open it")
    t_br, c_br = brr.byte_range_total(t_data), brr.byte_range_total(c_data)
    for v in (t_br, c_br):
        if v is not None and v != len(c_data):
            raise LinkError(f"/ByteRange declares {v} bytes, complete copy has {len(c_data)}")
    return {"byte_prefix": True, "truncated_sha256_recomputed": True, "complete_sha256_recomputed": True,
            "complete_copy_f2": f2_summary(cc), "truncated_copy_f2": f2_summary(tc),
            "complete_copy_pdfium_pages": c_pages, "truncated_copy_pdfium_pages": pdf_pages(t_data),
            "signature_byterange": {"truncated_declares_bytes": t_br, "complete_declares_bytes": c_br,
                                    "agrees_with_complete_bytes": True if (t_br or c_br) else None}}


def identity_basis(case_numbers: list[str], issue_date: str | None, docs: list[dict]) -> list[dict]:
    """docs: [{doc_id, copy_tie, issue_date (metadata), text}]. Raises LinkError when no doc carries both the case number
    in its text and the issue_date in its metadata."""
    if not case_numbers or not issue_date:
        raise LinkError("truncated copy has no case number or issue_date to establish identity")
    rxs = [(c, brr.case_regex(c)) for c in case_numbers]
    out = []
    for d in docs:
        if d.get("copy_tie") is None:
            raise LinkError(f"{d['doc_id']}: not tied to the complete copy by any record")
        hit = next(((c, s) for c, s in ((c, brr.find_snippet(r, d["text"])) for c, r in rxs if r) if s), (case_numbers[0], None))
        out.append({"doc_id": d["doc_id"], "copy_tie": d["copy_tie"], "case_number": hit[0],
                    "case_number_source": "text" if hit[1] else None, "case_number_text_snippet": hit[1],
                    "issue_date": d["issue_date"], "date_source": "metadata" if d["issue_date"] == issue_date else None})
    if not any(e["case_number_source"] == "text" and e["date_source"] == "metadata" for e in out):
        raise LinkError("no complete-copy doc_id carries the case number in its text and the date in its metadata")
    return out


def c16_basis(ev: dict, ident: list[dict], case: str) -> str:
    n = sum(1 for e in ident if e["case_number_source"] and e["date_source"])
    s = (f"Truncated copy is a strict byte prefix of this copy (F-2 {ev['complete_copy_f2']['class']}, PDFium "
         f"{ev['complete_copy_pdfium_pages']} pages); case number {case} found in the text of {n} linked doc_id(s), "
         "issue_date equal in metadata. Automated extraction; no human or legal review.")
    return s[:500]


# --------------------------------------------------------------------------------------------- local stores

class Stores:
    def __init__(self, build: str, extra_cas: list[str], revision: str, build_id: str):
        self.cas = [os.path.join(build, "cache", "cas")] + extra_cas
        idx = os.path.join(build, "cache", "index", HF_REPO_DIR, revision + ".json")
        if not os.path.isfile(idx):
            raise LinkError(f"no cache index for revision {revision}")
        self.idx = json.load(open(idx, encoding="utf-8"))
        self.broot = os.path.join(build, "corrected-r3", "build", build_id)
        self.bundle = os.path.join(self.broot, "S8", "bundle")
        self.originals = {fn.split(".")[0]: os.path.join(self.bundle, "originals", fn)
                          for fn in os.listdir(os.path.join(self.bundle, "originals"))}

    def by_sha(self, h: str) -> bytes:
        cands = [os.path.join(c, h[:2], h) for c in self.cas] + ([self.originals[h]] if h in self.originals else [])
        for p in cands:
            if os.path.isfile(p):
                data = open(p, "rb").read()
                if sha256(data) != h:
                    raise LinkError(f"local blob {h[:12]} does not hash to its name")
                return data
        raise LinkError(f"bytes of {h[:12]} not available locally")

    def hf(self, path: str) -> tuple[bytes | None, str | None]:
        e = self.idx.get(path)
        return (self.by_sha(e["sha256"]), e["sha256"]) if e else (None, None)


def git_head(repo: str, rev: str = "HEAD") -> str:
    return subprocess.run(["git", "-C", repo, "rev-parse", "--verify", rev + "^{commit}"], capture_output=True, text=True,
                          check=True).stdout.strip()


def git_blob_equals(repo: str, commit: str, rel: str, data: bytes) -> bool:
    r = subprocess.run(["git", "-C", repo, "show", f"{commit}:{rel}"], capture_output=True, check=False)
    return r.returncode == 0 and r.stdout.replace(b"\r\n", b"\n") == data.replace(b"\r\n", b"\n")


def placeholder(obj, roots: list[tuple[str, str]]):
    if isinstance(obj, dict):
        return {k: placeholder(v, roots) for k, v in obj.items()}
    if isinstance(obj, list):
        return [placeholder(v, roots) for v in obj]
    if isinstance(obj, str):
        for real, ph in roots:
            for form in {real, real.replace("\\", "/"), real.replace("/", "\\")}:
                obj = obj.replace(form, ph)
    return obj


# --------------------------------------------------------------------------------------------- main

def build_records(a) -> list[dict]:
    reg_bytes = open(REGISTER, "rb").read()
    rows = [json.loads(l) for l in reg_bytes.decode("utf-8").splitlines() if l.strip()]
    rows = [r for r in rows if r["disposition"] == "RECOVERED_IN_CORPUS"]
    if not rows:
        raise LinkError("no RECOVERED_IN_CORPUS rows")
    prov = rows[0]["_provenance"]
    if any(r["_provenance"] != prov for r in rows):
        raise LinkError("register rows disagree on build/revision provenance")
    classify, rule_sha = brr.load_rule()
    if rule_sha != prov["rule_module_sha256"]:
        raise LinkError("F-2 rule module differs from the one the register used")
    st = Stores(os.path.abspath(a.build), [os.path.abspath(x) for x in a.extra_cas], prov["revision"], prov["build_id"])
    sys.path[:0] = [os.path.join(REPO, "app", "contract"), REPO]
    from mimamsa_contract.restricted import register_from_bytes
    restricted = register_from_bytes(open(os.path.join(REPO, "config", "restricted_material.json"), "rb").read())
    from pipeline.schemas import errors as schema_errors

    conv_path = os.path.join(st.broot, "S2", "CONVERTED.json")
    conv_bytes = open(conv_path, "rb").read()
    flagged = {e["doc_id"]: e for e in json.loads(conv_bytes)["report"]["canonical"]["completeness_flagged"]}
    changes_path = os.path.join(st.bundle, "CHANGES.json")
    changes_bytes = open(changes_path, "rb").read()
    changes = json.loads(changes_bytes)
    bdocs = {}
    with open(os.path.join(st.bundle, "data", "documents.jsonl"), encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            bdocs[d["doc_id"]] = d

    def pdf_pages(data: bytes) -> int | None:
        pages, _texts, err = brr.pdfium_pages_and_text(data)
        return None if err else pages

    def meta(did: str) -> tuple[dict, str]:
        b, h = st.hf(f"data/meta/{did}.json")
        if b is None:
            raise LinkError(f"{did}: no v1 metadata record at revision {prov['revision']}")
        return json.loads(b), h

    head = git_head(REPO, a.repo_commit or "HEAD")
    tool_bytes = open(os.path.abspath(__file__), "rb").read()
    if not git_blob_equals(REPO, head, TOOL_REL, tool_bytes):
        raise LinkError(f"this tool is not committed unchanged at {head[:12]}; commit it before generating")
    roots = [(os.path.abspath(a.build), "<BUILD>"), (REPO, "<REPO>")] + \
            [(os.path.abspath(x), "<SCRATCH>/v3exec/hfcache/cas") for x in a.extra_cas]
    brel = f"<BUILD>/corrected-r3/build/{prov['build_id']}"          # record paths, written with placeholders
    out = []
    for r in sorted(rows, key=lambda x: x["doc_id"]):
        did, rb = r["doc_id"], r["recovered_by"]
        t_meta, t_meta_sha = meta(did)
        if t_meta["sha256"] != r["sha256"] or t_meta["doc_id"] != did:
            raise LinkError(f"{did}: v1 metadata record disagrees with the register")
        if t_meta.get("case_numbers") != r["case_numbers"] or t_meta.get("issue_date") != r["issue_date"]:
            raise LinkError(f"{did}: case number / date differ between register and metadata")
        ev = verify_bytes(st.by_sha(r["sha256"]), st.by_sha(rb["sha256"]), t_sha=r["sha256"], t_bytes=r["bytes"],
                          c_sha=rb["sha256"], c_bytes=rb["bytes"], classify=classify, pdf_pages=pdf_pages)
        docs, c_raw = [], None
        for odid in rb["doc_ids"]:
            om, _ = meta(odid)
            bd = bdocs.get(odid, {})
            if om.get("sha256") == rb["sha256"]:
                tie = "v1_meta_sha256"
                c_raw = c_raw or om.get("raw_path")
            elif (bd.get("source_copy") or {}).get("sha256") == rb["sha256"]:
                tie = "bundle_source_copy"
            elif rb["sha256"] in (bd.get("alternate_copy_sha256") or []):
                tie = "bundle_alternate_copy"
            else:
                tie = None
            text, _ = st.hf(f"data/text/{odid}.txt")
            docs.append({"doc_id": odid, "copy_tie": tie, "issue_date": om.get("issue_date"),
                         "text": text.decode("utf-8", "replace") if text else ""})
            if om.get("access_marking") or restricted.match(doc_id=odid):
                raise LinkError(f"{odid}: access marking or restricted-register match")
        ident = identity_basis(t_meta["case_numbers"], t_meta["issue_date"], docs)
        if c_raw is None:
            c_raw = next((p for p, e in st.idx.items() if p.startswith("data/raw/") and e["sha256"] == rb["sha256"]), None)
        if c_raw is None or st.idx.get(c_raw, {}).get("sha256") != rb["sha256"]:
            raise LinkError(f"{did}: complete copy has no data/raw path at revision {prov['revision']}")
        t_raw = t_meta["raw_path"]
        if st.idx.get(t_raw, {}).get("sha256") != r["sha256"]:
            raise LinkError(f"{did}: truncated copy's raw_path is not that file at revision {prov['revision']}")
        for h, p in ((r["sha256"], t_raw), (rb["sha256"], c_raw)):
            if restricted.match(sha256=h, path=p):
                raise LinkError(f"{h[:12]}: restricted-register match")
        if t_meta.get("access_marking") or restricted.match(doc_id=did):
            raise LinkError(f"{did}: access marking or restricted-register match")
        if did not in flagged:
            raise LinkError(f"{did}: not in the build's completeness_flagged list")
        bd = bdocs.get(did)
        if bd is not None and (bd.get("source_copy") or {}).get("sha256") != r["sha256"]:
            raise LinkError(f"{did}: bundle record names another copy")
        lists = [k for k in CHANGE_LISTS if any(x == did or (isinstance(x, dict) and x.get("doc_id") == did)
                                                 for x in changes.get(k, []))]
        rec = {
            "schema_version": SCHEMA_VERSION, "record_kind": "copy_link",
            "link_id": f"{r['sha256']}->{rb['sha256']}",
            "truncated_copy": {"doc_id": did, "sha256": r["sha256"], "bytes": r["bytes"],
                               "completeness": "TRUNCATED_AT_SOURCE", "raw_path": t_raw},
            "complete_copy": {"sha256": rb["sha256"], "bytes": rb["bytes"], "doc_ids": rb["doc_ids"], "raw_path": c_raw},
            "relation": "COMPLETE_COPY_OF_SAME_WORK",
            "evidence": {**ev, "identity_basis": ident, "rule_module": RULE_REL, "rule_module_sha256": rule_sha},
            "verification": "EXTRACTED_BYTE_AND_IDENTITY_CHECKED",
            "c16_alternate_copy": {"sha256": rb["sha256"], "relation": "SAME_WORK_CANDIDATE",
                                   "verification": "EXTRACTED_STRUCTURE",
                                   "basis": c16_basis(ev, ident, t_meta["case_numbers"][0])},
            "truncated_copy_history": {
                "register_row": {k: r[k] for k in REGISTER_ROW_KEYS if k in r},
                "v1_meta_provenance": {"revision": prov["revision"], "path": f"data/meta/{did}.json",
                                       "meta_sha256": t_meta_sha,
                                       "fields": {k: t_meta[k] for k in META_PROVENANCE_KEYS if k in t_meta}},
                "build_conversion_flag": {"build_id": prov["build_id"], "record": f"{brel}/S2/CONVERTED.json",
                                          "record_sha256": sha256(conv_bytes), "entry": flagged[did]},
                "build_bundle_record": None if bd is None else {k: bd[k] for k in BUNDLE_KEYS if k in bd},
                "build_changes": {"record": f"{brel}/S8/bundle/CHANGES.json", "record_sha256": sha256(changes_bytes),
                                  "lists_naming_doc_id": lists, "withdrawn": "withdrawn" in lists},
            },
            "source_register": {"path": REGISTER_REL, "sha256": sha256(reg_bytes)},
            "produced_by": {"tool": TOOL_REL, "tool_sha256": sha256(tool_bytes.replace(b"\r\n", b"\n")),
                            "repo_commit": head},
            "created_at": a.created_at,
        }
        rec = placeholder(rec, roots)
        errs = schema_errors("copy_link", rec)
        if errs:
            raise LinkError(f"{did}: schema: {errs[:3]}")
        out.append(rec)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True)
    ap.add_argument("--extra-cas", action="append", default=[])
    ap.add_argument("--created-at", required=True)
    ap.add_argument("--stem", default=DEFAULT_STEM)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--repo-commit", help="commit holding this tool unchanged (default HEAD); give the generating commit with --check")
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[a-z0-9]+_\d{4}-\d{2}-\d{2}[a-z0-9]*", a.stem):
        raise SystemExit("bad stem")
    try:
        recs = build_records(a)
    except LinkError as e:
        print(f"FAIL: {e}", file=sys.stderr)
        return 1
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in recs).encode("utf-8")
    path = os.path.join(HERE, f"{a.stem}_copy_links.jsonl")
    if a.check:
        same = os.path.isfile(path) and open(path, "rb").read() == data
        print(json.dumps({"check": "OK" if same else "DIFFERS", "records": len(recs)}))
        return 0 if same else 1
    with open(path, "wb") as f:
        f.write(data)
    print(json.dumps({"records": len(recs), "sha256": sha256(data), "bytes": len(data),
                      "links": [{"truncated": r["truncated_copy"]["doc_id"], "complete": r["complete_copy"]["sha256"][:12],
                                 "pages": r["evidence"]["complete_copy_pdfium_pages"],
                                 "identity_docs": sum(1 for e in r["evidence"]["identity_basis"]
                                                      if e["case_number_source"] and e["date_source"]),
                                 "of": len(r["evidence"]["identity_basis"])} for r in recs]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
