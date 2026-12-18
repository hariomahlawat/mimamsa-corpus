"""Map an independent verification batch (Astra's returned findings) to TC-1 text corrections, source-defect annotations,
passage-restriction candidates and a human review queue; and promote verified proposals to APPROVED as a separate,
attributable step. Owner direction 18 Dec 2026 (point 7): prepare the mechanism for incorporating verified findings into
permanent text corrections; keep experimental corrections isolated until verified; preserve originals and the full
correction history.

usage:
  astra_findings.py map <generation S4 tree> <batch package dir> <findings.jsonl> <out dir> [--register <register.json>]
  astra_findings.py approve <register.json> <out dir>/proposed_corrections.json --ids ID [ID ...]
                    --by <approver> --date YYYY-MM-DD --basis <decision reference>

The batch package is the one sent for verification (03_CLAUDE_TRANSCRIPTIONS/candidate_index.json and the transcription
files, 07_VERIFICATION_TEMPLATES/verification_finding.schema.json). Every finding is pinned: its source_copy_sha256 must
be the copy the generation holds, its source_image_sha256 the page image sent, and its candidate_transcription_sha256
(when given) the candidate sent. An unpinned finding is never mapped.

Mapping rules (agreed with Fable, LEDGER 18 Dec):
  - SOURCE_DEFECT, error_origin published_source or discrepancy source_publication_defect: never a text correction (the
    corpus keeps the source as printed). It becomes an annotation. It becomes a passage-restriction candidate only when
    misleading_if_quoted is true; when that flag is absent (Batches 001-002) it is annotation only and is queued for
    human review.
  - edition_or_amendment, PARTIALLY_VERIFIED, UNRESOLVED, HUMAN_REVIEW_REQUIRED: review queue, never proposed for approval.
  - VERIFIED: the candidate transcription is proposed verbatim.
  - VERIFIED_WITH_CORRECTIONS: candidate_text is replaced by proposed_corrected_text where candidate_text occurs exactly
    once in the candidate transcription; otherwise the page is queued (CORRECTION_NOT_LOCATED).
  - A page is proposed only when every text finding on it maps; one queued finding queues the whole page (no partial
    page correction). Annotations do not block a page.
Proposed entries are TC-1 PROPOSED with verification INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE: they are not applied by
any build until approved. EXPERIMENT entries are untouched by this tool and stay confined to "-exp-" builds.
When the generation already serves a TC-1 correction of a page (its text is that correction's output), the proposal pins
the original extraction hash that correction pinned and names it in `supersedes` (as propose.py --supersedes); the
register (--register) resolves it, and an unresolvable corrected page is queued, never pinned to corrected text.
`approve` copies chosen proposals into the register as APPROVED with by/date/basis and explicitly supersedes the page's
single live entry (APPROVED or EXPERIMENT; only an APPROVED replacement retires an entry, as the loader counts it). It
refuses an unverified entry, an approver who is the transcription's reader, a pin that differs from the live entry's,
an ambiguous page, and any result the loader's own check (text_corrections.issues) rejects; earlier entries are never
edited or removed.
"""
import argparse, collections, hashlib, json, sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "app" / p) for p in ("importer", "contract")]
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "kbuild"))
from mimamsa_importer.importer import _split_pages  # noqa: E402
from mimamsa_kbuild.text_corrections import PAGE_ENGINE, issues  # noqa: E402

h = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()  # noqa: E731
INDEPENDENT = "INDEPENDENT_AI_READER_AGAINST_PAGE_IMAGE"
QUEUE_STATUS = {"PARTIALLY_VERIFIED", "UNRESOLVED", "HUMAN_REVIEW_REQUIRED"}
TEXT_OK = {"VERIFIED", "VERIFIED_WITH_CORRECTIONS"}


def is_source_defect(f):
    return (f.get("verification_status") == "SOURCE_DEFECT" or f.get("error_origin") == "published_source"
            or f.get("discrepancy_type") == "source_publication_defect")


def is_edition(f):
    return "edition_or_amendment" in (f.get("error_origin"), f.get("discrepancy_type"))


def map_batch(tree: Path, batch: Path, findings: Path, out: Path, register: Path | None = None) -> dict:
    known = json.loads(register.read_text(encoding="utf8"))["entries"] if register else None
    docs = {}
    for l in (tree / "data/documents.jsonl").open(encoding="utf8"):
        d = json.loads(l); docs[d["doc_id"]] = d
    der = {}
    for l in (tree / "data/derived_text.jsonl").open(encoding="utf8"):
        t = json.loads(l); der.setdefault(t["doc_id"], t)
    index = {(c["document_id"], int(c["physical_page_number"])): c
             for c in json.loads((batch / "03_CLAUDE_TRANSCRIPTIONS/candidate_index.json").read_text(encoding="utf8"))}
    rows = [json.loads(l) for l in findings.open(encoding="utf8") if l.strip()]
    pages, annotations, restrict, queue = collections.defaultdict(list), [], [], []
    blocked = set()   # Codex PR 159: a finding that fails its image or candidate pin blocks its whole page

    def enqueue(key, reason, ids):
        queue.append({"doc_id": key[0], "page": key[1], "reason": reason, "finding_ids": ids})

    for f in rows:
        key = (f["document_id"], int(f["physical_page_number"])); fid = f.get("finding_id")
        c, d = index.get(key), docs.get(key[0])
        if d is None or d["source_copy"]["sha256"] != f["source_copy_sha256"]:
            enqueue(key, "COPY_NOT_IN_GENERATION", [fid]); continue
        if c is None or c["source_image_sha256"] != f["source_image_sha256"]:
            enqueue(key, "PAGE_IMAGE_NOT_THE_ONE_SENT", [fid]); blocked.add(key); continue
        if f.get("candidate_transcription_sha256") not in (None, c["candidate_transcription_sha256"]):
            enqueue(key, "CANDIDATE_NOT_THE_ONE_SENT", [fid]); blocked.add(key); continue
        if is_source_defect(f):
            annotations.append({"doc_id": key[0], "source_copy_sha256": f["source_copy_sha256"], "page": key[1],
                                "finding_id": fid, "kind": "SOURCE_DEFECT", "discrepancy_type": f.get("discrepancy_type"),
                                "materiality": f.get("materiality"), "evidence_location": f.get("evidence_location"),
                                "remarks": f.get("remarks"), "reviewer": f.get("reviewer"), "review_date": f.get("review_date")})
            flag = f.get("misleading_if_quoted")
            if flag is True:
                restrict.append({"doc_id": key[0], "sha256": f["source_copy_sha256"], "page": key[1], "finding_id": fid,
                                 "wording": f.get("original_ocr_text") or f.get("candidate_text"),
                                 "reason": "WORDING_DIFFERS_FROM_GAZETTE" if f.get("discrepancy_type") == "edition_or_amendment"
                                 else "TEXT_DIFFERS_FROM_PAGE_IMAGE",
                                 "evidence": f"independent verification {f.get('batch_id')} {fid}: source defect, misleading if quoted"})
            elif flag is None:
                enqueue(key, "SOURCE_DEFECT_MISLEADING_FLAG_ABSENT", [fid])
            continue
        pages[key].append(f)

    proposed = []
    for key, fs in sorted(pages.items()):
        ids = [f.get("finding_id") for f in fs]
        if key in blocked:   # no partial-page proposal while another finding on the page awaits review
            enqueue(key, "PAGE_HAS_A_FINDING_THAT_FAILED_ITS_PIN", ids); continue
        bad = sorted({"EDITION_OR_AMENDMENT" if is_edition(f) else f["verification_status"]
                      for f in fs if is_edition(f) or f["verification_status"] in QUEUE_STATUS})
        if bad:
            enqueue(key, "+".join(bad), ids); continue
        if any(f["verification_status"] not in TEXT_OK for f in fs):
            enqueue(key, "STATUS_NOT_MAPPED", ids); continue
        c = index[key]; cf = batch / c["candidate_transcription_file"]
        raw = cf.read_bytes() if cf.is_file() else b""
        if hashlib.sha256(raw).hexdigest() != c["candidate_transcription_sha256"]:
            enqueue(key, "CANDIDATE_FILE_HASH", ids); continue
        text = raw.decode("utf-8").replace("\r\n", "\n").rstrip("\n")
        located = True
        for f in fs:
            if f["verification_status"] != "VERIFIED_WITH_CORRECTIONS": continue
            old, new = f.get("candidate_text"), f.get("proposed_corrected_text")
            if not old or new is None or text.count(old) != 1:
                located = False; break
            text = text.replace(old, new)
        if not located:
            enqueue(key, "CORRECTION_NOT_LOCATED", ids); continue
        d = docs[key[0]]
        orig = (_split_pages((tree / der[key[0]]["text_path"]).read_text(encoding="utf8")) or {}).get(key[1], "")
        if h(text) == h(orig):
            enqueue(key, "SAME_AS_SERVED_TEXT", ids); continue
        # Codex PR 159: a page served from a TC-1 correction is pinned to that correction's original extraction
        pin, sup = h(orig), None
        corrected = any(pg.get("page") == key[1] and pg.get("ocr_engine") == PAGE_ENGINE for pg in der[key[0]].get("pages", []))
        live = live_entries(known or [], key[0], key[1], d["source_copy"]["sha256"])
        prev = [e for e in live if e["corrected_page_text_sha256"] == h(orig)]
        if len(live) > 1:
            enqueue(key, "REGISTER_HAS_SEVERAL_LIVE_ENTRIES", ids); continue
        if prev:
            pin, sup = prev[0]["original_page_text_sha256"], prev[0]["correction_id"]
        elif corrected:
            enqueue(key, "SERVED_TEXT_IS_A_CORRECTION_NOT_IN_REGISTER", ids); continue
        reviewers = sorted({f.get("reviewer") or "-" for f in fs})
        proposed.append({
            "correction_id": f"TC-{key[0]}-p{key[1]:04d}-{h(text)[:8]}", "doc_id": key[0],
            "source_copy_sha256": d["source_copy"]["sha256"], "page": key[1], "original_page_text_sha256": pin,
            "corrected_text": text, "corrected_page_text_sha256": h(text),
            "method": "CLAUDE_VISION_TRANSCRIPTION_RECONCILED"
            if any(f["verification_status"] == "VERIFIED_WITH_CORRECTIONS" for f in fs) else "CLAUDE_VISION_TRANSCRIPTION",
            "method_version": f"reader {c.get('reader', '-')}; verifier {', '.join(reviewers)}"[:64],
            "verification": INDEPENDENT, "approval": {"state": "PROPOSED", "by": "-", "date": "-", "basis": "-"},
            "supersedes": sup,
            "discrepancies": [f"{f.get('batch_id')} {f.get('finding_id')}: {f['verification_status']}"
                              + (f" {f.get('discrepancy_type')}" if f.get("discrepancy_type") else "") for f in fs][:20]})
    out.mkdir(parents=True, exist_ok=True)
    reg = {"record_kind": "kbuild_text_corrections", "format": "mimamsa-kbuild-text-corrections/1",
           "owner_decision": "2026-12-18 owner point 7: verified findings feed permanent corrections only after a separate, "
                             "attributable approval; these entries are PROPOSED and applied by no build",
           "entries": proposed}
    (out / "proposed_corrections.json").write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    for name, rs in (("annotations.jsonl", annotations), ("restriction_candidates.jsonl", restrict), ("review_queue.jsonl", queue)):
        (out / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs), encoding="utf8", newline="\n")
    summary = {"findings": len(rows), "pages_proposed": len(proposed), "annotations": len(annotations),
               "restriction_candidates": len(restrict), "review_queue": len(queue),
               "review_reasons": dict(collections.Counter(q["reason"] for q in queue))}
    (out / "MAPPING_SUMMARY.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf8", newline="\n")
    return summary


def live_entries(entries: list[dict], doc_id: str, page: int, copy_sha: str) -> list[dict]:
    """Entries the loader applies for one (doc, copy, page): APPROVED or EXPERIMENT, not retired by an APPROVED
    replacement (Codex PR 159). Register order is not chronological, so history is never chosen by position."""
    retired = {x["supersedes"] for x in entries if x.get("supersedes") and x["approval"]["state"] == "APPROVED"}
    return [x for x in entries if (x["doc_id"], x["page"], x["source_copy_sha256"]) == (doc_id, page, copy_sha)
            and x["approval"]["state"] in ("APPROVED", "EXPERIMENT") and x["correction_id"] not in retired]


def approve(register: Path, proposed: Path, ids: list[str], by: str, date: str, basis: str) -> int:
    reg = json.loads(register.read_text(encoding="utf8"))
    props = {e["correction_id"]: e for e in json.loads(proposed.read_text(encoding="utf8"))["entries"]}
    have = {e["correction_id"]: e for e in reg["entries"]}
    problems = []
    for cid in ids:
        e = props.get(cid)
        if e is None: problems.append(f"{cid}: not proposed"); continue
        if cid in have: problems.append(f"{cid}: already in the register"); continue
        if e["verification"] != INDEPENDENT: problems.append(f"{cid}: not independently verified"); continue
        reader = e["method_version"].split(";")[0].replace("reader", "").strip()
        if reader and reader.lower() in by.lower(): problems.append(f"{cid}: the approver is the transcription's reader"); continue
        # Codex PR 159: live as the loader counts it: APPROVED or EXPERIMENT, not retired by an APPROVED replacement
        live = live_entries(reg["entries"], e["doc_id"], e["page"], e["source_copy_sha256"])
        if len(live) > 1:
            problems.append(f"{cid}: the page has {len(live)} live entries; resolve them first"); continue
        prev = live[0] if live else None
        if prev is None and e.get("supersedes"):
            problems.append(f"{cid}: names {e['supersedes']} as predecessor, which is not live in this register"); continue
        if prev is not None:
            if e.get("supersedes") not in (None, prev["correction_id"]):
                problems.append(f"{cid}: names {e['supersedes']} but the live entry is {prev['correction_id']}"); continue
            if prev["approval"]["state"] == "APPROVED" and prev["corrected_page_text_sha256"] == e["corrected_page_text_sha256"]:
                problems.append(f"{cid}: the same text is already approved"); continue
            if e["original_page_text_sha256"] != prev["original_page_text_sha256"]:
                problems.append(f"{cid}: pinned original differs from the live entry it would replace"); continue
        entry = dict(e, approval={"state": "APPROVED", "by": by, "date": date, "basis": basis},
                     supersedes=prev["correction_id"] if prev else None)
        reg["entries"].append(entry)   # history is kept: earlier entries are never edited or removed
    if not problems:
        problems = [f"register check: {x}" for x in issues(reg)]   # never write a register the loader refuses
    if problems:
        print("REFUSED (register unchanged):", *problems, sep="\n  "); return 1
    reg["entries"].sort(key=lambda x: (x["doc_id"], x["page"], x["correction_id"]))
    register.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf8", newline="\n")
    print("approved", len(ids)); return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "map":
        rest = sys.argv[2:]
        reg_arg = None
        if "--register" in rest:
            i = rest.index("--register"); reg_arg = Path(rest[i + 1]); del rest[i:i + 2]
        print(json.dumps(map_batch(*map(Path, rest[:4]), register=reg_arg), indent=1)); sys.exit(0)
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["approve"]); ap.add_argument("register"); ap.add_argument("proposed")
    ap.add_argument("--ids", nargs="+", required=True); ap.add_argument("--by", required=True)
    ap.add_argument("--date", required=True); ap.add_argument("--basis", required=True)
    a = ap.parse_args()
    sys.exit(approve(Path(a.register), Path(a.proposed), a.ids, a.by, a.date, a.basis))
