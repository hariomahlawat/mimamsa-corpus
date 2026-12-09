"""V3A-11: measure work-identity recall and precision, pinned matcher vs work_identity.py. Offline; aggregates only.

Population: the v1 judgment/order metadata records of the committed P1 inventory (doc_ids in P1 BINARY_REGISTER), as
held at the canonical pin f8a46dfa. Each metadata file is verified against the pinned tree (git blob sha1 and size)
before use; a mismatch is refused. Only fields with recorded provenance (rule, crawler, human) are used; a field with
another provenance is left out and counted. File names (original_filename, raw_path) are never read.

1. Variant benchmark (truth known by construction): every record is re-expressed as a query from its OWN recorded
   fields in the forms Codex found the pinned matcher misses (spelled-out case type, Devanagari digits, leading zeros
   and 'No. .. of ..', a different printed date form, party order, accents/case on party names), plus controls. The
   query must link back to its record. Reported per variant: queries, old recall (truth among the pinned validator's
   candidates), old candidate precision, new recall (single LINK to the truth), new precision (correct LINKs / LINKs),
   new refusals by reason, and queries whose record has a metadata twin (same case key and date: a refusal there is
   the intended outcome, not a miss).
2. Real runs (no truth; counts only): (a) each record against the others (possible further copies of one work);
   (b) local items' own-text identifiers (generation-v5 metadata_candidate: case numbers and dates read from the
   document text, AUTOMATED_CANDIDATE_NOT_LEGALLY_VERIFIED) against the population.
Per-item results go to --local-out (outside the repo); the committed --out-json holds aggregates only.

    python -I measure_work_identity.py --v1-meta <dir> --tree <pinned tree json> --binary-register <P1 BINARY_REGISTER>
        [--local-gen <generation-v5 dir>] --out-json <committed aggregate> --local-out <local jsonl>
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_against_generation as old  # noqa: E402
import work_identity as wi  # noqa: E402

DEVA = str.maketrans("0123456789", "०१२३४५६७८९")
ACUTE = {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú"}
ORD = {1: "st", 2: "nd", 3: "rd", 21: "st", 22: "nd", 23: "rd", 31: "st"}
MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
         "November", "December"]
OK_BASIS = {"rule", "crawler", "human"}
# precision probe: the record's own date and parties with its case number(s) shifted by one. Nothing should link back
# to the origin; a link to another record that really prints the shifted number and that date is reported separately.
NEGATIVE = "NEGATIVE_CASE_NUMBER_SHIFTED_SAME_DATE_PARTIES"


def git_blob(b: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()


def load_population(meta_dir: Path, tree: dict, doc_ids: set) -> tuple[list[dict], dict]:
    stats = collections.Counter()
    recs = []
    for p in sorted(meta_dir.glob("*.json")):
        b = p.read_bytes()
        e = tree.get("data/meta/" + p.name)
        if e is None:
            stats["meta_not_at_pin"] += 1
            continue
        if git_blob(b) != e["blob_id"] or len(b) != e["size"]:
            raise SystemExit(f"REFUSED_META_NOT_PINNED_BYTES data/meta/{p.name}")
        stats["meta_verified_against_pin"] += 1
        m = json.loads(b)
        if m["doc_id"] not in doc_ids:
            stats["not_in_p1_inventory"] += 1
            continue
        if m.get("doc_type") not in ("judgment", "order"):
            stats["not_judgment_or_order"] += 1
            continue
        recs.append(m)
    stats["population"] = len(recs)
    return recs, dict(stats)


def to_item(m: dict, stats: collections.Counter) -> wi.Item:
    fp = m.get("field_provenance") or {}
    prov, kw = {}, {}

    def take(field_, prov_key, value, name):
        basis = fp.get(prov_key)
        if value in (None, [], {}, ""):
            return
        if basis not in OK_BASIS:
            stats[f"field_left_out:{name}:{basis}"] += 1
            return
        kw[name], prov[name] = value, basis

    take("case_numbers", "case_numbers", m.get("case_numbers"), "case_numbers")
    take("issue_date", "issue_date", [m["issue_date"]] if m.get("issue_date") else None, "dates")
    parties = m.get("parties") or {}
    take("parties", "parties", parties.get("petitioner"), "petitioner")
    take("parties", "parties", parties.get("respondent"), "respondent")
    if m.get("court"):
        kw["court"], prov["court"] = m["court"], "recorded"
    return wi.Item(m["doc_id"], provenance=prov, **kw)


def old_candidates(q: dict, by_case: dict, by_date: dict) -> set[str]:
    """The pinned validator's CASE_NUMBER and PARTIES_DATE rules (validate_against_generation.main), verbatim logic."""
    court = q.get("court")
    ok_court = lambda m: court is None or m.get("court") == court  # noqa: E731
    seen = set()
    for raw in q.get("case_numbers") or []:
        for t, n, y in old.case_keys(raw):
            for t2, m in by_case.get((n, y), []):
                if (t is None or t2 is None or t == t2) and ok_court(m):
                    seen.add(m["doc_id"])
    fp = old.tokens(old.first_party({"parties": {"petitioner": q.get("petitioner")}} if q.get("petitioner") else {}))
    if fp and q.get("date"):
        for m in by_date.get(q["date"], []):
            if ok_court(m) and fp <= old.tokens(old.record_petitioner(m)):
                seen.add(m["doc_id"])
    return seen


def accent(s: str) -> str:
    out = []
    for w in re.split(r"(\s+)", s):
        if len(w) >= 3 and w.isalpha():
            i = next((k for k, c in enumerate(w.lower()) if c in ACUTE), None)
            if i is not None:
                w = w[:i] + ACUTE[w[i].lower()] + w[i + 1:]
            w = w[:1].upper() + w[1:].lower()
        out.append(w)
    return "".join(out)


def long_date(iso: str) -> str:
    y, m, d = map(int, iso.split("-"))
    return f"{d}{ORD.get(d, 'th')} {MONTH[m - 1]} {y}"


def variants(m: dict, it: wi.Item) -> dict[str, dict | None]:
    """variant -> query dict {case_numbers, date, petitioner, respondent, court} or None (not applicable)."""
    cns = it.case_numbers or []
    date = it.dates[0] if it.dates else None
    base = {"case_numbers": list(cns), "date": date, "petitioner": it.petitioner, "respondent": it.respondent,
            "court": it.court}
    out = {"CONTROL_AS_RECORDED": dict(base)}
    keys = [k for c in cns for k in wi.case_keys(c)]
    known = [k for k in keys if k[1] and k[0] in wi.LONG_FORM]
    out["TYPE_SPELLED_OUT"] = dict(base, case_numbers=[f"{wi.LONG_FORM[t]} No. {n} of {y}" for t, _, n, y in known]) \
        if known else None
    out["DEVANAGARI_DIGITS"] = dict(base, case_numbers=[c.translate(DEVA) for c in cns],
                                    date=date.translate(DEVA) if date else None) if cns else None
    pre = []
    for c in cns:
        mm = re.match(r"^(.*?)[/\s\-]*(\d+)\s*[/\-]\s*((?:19|20)\d\d)$", c)
        if mm:
            pre.append(f"{mm.group(1)} No. {int(mm.group(2)):05d} of {mm.group(3)}")
    out["NUMBER_FORM_NO_OF_LEADING_ZEROS"] = dict(base, case_numbers=pre) if pre else None
    out["DATE_FORM_LONG"] = dict(base, date=long_date(date)) if (cns and date) else None
    shifted = [f"{mm.group(1)}/{int(mm.group(2)) + 1}/{mm.group(3)}" for c in cns
               for mm in [re.match(r"^(.*?)[/\s\-]*(\d+)\s*[/\-]\s*((?:19|20)\d\d)$", c)] if mm]
    out[NEGATIVE] = dict(base, case_numbers=shifted) if (shifted and date) else None
    has_party = bool(wi.party_tokens(it.petitioner) or wi.party_tokens(it.respondent))
    pq = dict(base, case_numbers=[])
    out["PARTIES_DATE_AS_RECORDED"] = pq if (date and has_party) else None
    out["PARTIES_DATE_ORDER_SWAPPED"] = dict(pq, petitioner=it.respondent, respondent=it.petitioner) \
        if (date and has_party) else None
    out["PARTIES_DATE_ACCENTS_CASE"] = dict(pq, petitioner=accent(it.petitioner) if isinstance(it.petitioner, str) else it.petitioner,
                                            respondent=accent(it.respondent) if isinstance(it.respondent, str) else it.respondent) \
        if (date and has_party) else None
    return out


def new_query(qd: dict) -> wi.Item:
    prov = {k: "own_text" for k in ("case_numbers", "dates", "petitioner", "respondent", "court")}
    return wi.Item("Q", court=qd.get("court"), case_numbers=qd.get("case_numbers") or [],
                   dates=[qd["date"]] if qd.get("date") else [], petitioner=qd.get("petitioner"),
                   respondent=qd.get("respondent"), provenance=prov)


def twin_key(p: wi.Prepared) -> set:
    return {(t, n, y, d) for t, _, n, y in p.keys for d in p.dates}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v1-meta", required=True)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--binary-register", required=True)
    ap.add_argument("--local-gen")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--local-out", required=True)
    a = ap.parse_args(argv)
    tree = json.loads(Path(a.tree).read_text(encoding="utf-8"))
    breg = Path(a.binary_register).read_bytes()
    doc_ids = {d for line in breg.decode("utf-8").splitlines() if line for d in json.loads(line)["doc_ids"]}
    metas, pop_stats = load_population(Path(a.v1_meta), tree, doc_ids)
    fstats = collections.Counter()
    items = [to_item(m, fstats) for m in metas]
    idx = wi.Index(items)
    by_meta = {m["doc_id"]: m for m in metas}
    # the pinned validator's index (its own field reading; same population)
    by_case, by_date = collections.defaultdict(list), collections.defaultdict(list)
    for m in metas:
        for c in m.get("case_numbers") or []:
            for t, n, y in old.case_keys(c):
                by_case[(n, y)].append((t, m))
        if m.get("issue_date"):
            by_date[m["issue_date"]].append(m)
    twins = collections.Counter(k for p in idx.recs.values() for k in twin_key(p))
    local_rows = []
    bench = collections.defaultdict(collections.Counter)
    for it in items:
        has_twin = any(twins[k] > 1 for k in twin_key(idx.recs[it.item_id]))
        for vname, qd in variants(by_meta[it.item_id], it).items():
            b = bench[vname]
            if qd is None:
                b["not_applicable"] += 1
                continue
            b["queries"] += 1
            oc = old_candidates(qd, by_case, by_date)
            if vname == NEGATIVE:       # no record should be linked back to the origin
                r = wi.match(new_query(qd), idx)
                b["old_candidate_is_origin_FALSE"] += it.item_id in oc
                b["old_any_candidate"] += bool(oc)
                b["new_" + r["decision"]] += 1
                if r["decision"] == "LINK":
                    b["new_link_to_origin_FALSE" if r["target"] == it.item_id else
                      "new_link_to_other_record_printing_that_number_and_date"] += 1
                continue
            b["old_candidates"] += len(oc)
            b["old_correct_candidates"] += it.item_id in oc
            b["old_recall_hits"] += it.item_id in oc
            b["old_single_correct"] += oc == {it.item_id}
            r = wi.match(new_query(qd), idx)
            b["new_" + r["decision"]] += 1
            if r["decision"] == "LINK":
                b["new_links"] += 1
                b["new_correct_links"] += r["target"] == it.item_id
            elif r["decision"] != "NO_LINK":
                b["new_refused_record_has_metadata_twin"] += has_twin
            local_rows.append({"doc_id": it.item_id, "variant": vname, "old_has_truth": it.item_id in oc,
                               "old_candidates": len(oc), "new": r.get("decision"), "new_target_is_truth":
                               r.get("target") == it.item_id if r.get("target") else None})

    def rates(b):
        q = b["queries"]
        return {"queries": q, "not_applicable": b["not_applicable"],
                "old_recall": round(b["old_recall_hits"] / q, 4) if q else None,
                "old_candidate_precision": round(b["old_correct_candidates"] / b["old_candidates"], 4) if b["old_candidates"] else None,
                "old_single_correct_candidate": b["old_single_correct"],
                "new_recall": round(b["new_correct_links"] / q, 4) if q else None,
                "new_precision": round(b["new_correct_links"] / b["new_links"], 4) if b["new_links"] else None,
                "new_links": b["new_links"], "new_wrong_links": b["new_links"] - b["new_correct_links"],
                "new_refused": {k[4:]: v for k, v in sorted(b.items()) if k.startswith("new_") and k[4:] in
                                ("AMBIGUOUS_REFUSED", "DATE_CONFLICT_REFUSED")},
                "new_no_link": b["new_NO_LINK"],
                "new_refusals_where_record_has_metadata_twin": b["new_refused_record_has_metadata_twin"]}

    bench_out = {k: rates(v) for k, v in sorted(bench.items()) if k != NEGATIVE}
    bench_out[NEGATIVE] = dict(sorted(bench[NEGATIVE].items()))
    # real run (a): each record against the others
    self_new = collections.Counter()
    self_old_with_other = 0
    for it in items:
        rr = wi.match(wi.Item(it.item_id, it.court, it.case_numbers, it.dates, it.petitioner, it.respondent,
                              it.provenance), idx, exclude_self=True)
        self_new[rr["decision"] + (f" | {rr['basis']}" if rr.get("basis") else "")] += 1
        m = by_meta[it.item_id]
        oc = old_candidates({"case_numbers": m.get("case_numbers"), "date": m.get("issue_date"),
                             "petitioner": (m.get("parties") or {}).get("petitioner"), "court": m.get("court")},
                            by_case, by_date) - {it.item_id}
        self_old_with_other += bool(oc)
    real = {"records_against_each_other": {
        "records": len(items), "old_records_with_another_candidate": self_old_with_other,
        "new": dict(sorted(self_new.items())),
        "reading": "A LINK or refusal here is a lead that two records may hold the same work (multiple copies); "
                   "it is not an identity decision."}}
    if a.local_gen:
        loc_new, loc_old, n_loc, with_ids = collections.Counter(), 0, 0, 0
        for line in open(Path(a.local_gen) / "LEGAL_IDENTITY_ASSESSMENT.jsonl", encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            n_loc += 1
            mc = r.get("metadata_candidate") or {}
            cns, dates = mc.get("case_numbers") or [], mc.get("dates") or []
            if not cns and not dates:
                continue
            with_ids += 1
            qi = wi.Item("LOCAL", case_numbers=cns, dates=dates,
                         provenance={"case_numbers": "own_text", "dates": "own_text"})
            loc_new[wi.match(qi, idx)["decision"]] += 1
            oc = set()
            for raw in cns:
                for t, n, y in old.case_keys(raw):
                    oc |= {m["doc_id"] for t2, m in by_case.get((n, y), []) if t is None or t2 is None or t == t2}
            loc_old += bool(oc)
        real["local_own_text_identifiers"] = {
            "local_items": n_loc, "items_with_own_text_case_number_or_date": with_ids,
            "old_items_with_a_case_number_candidate": loc_old, "new": dict(sorted(loc_new.items())),
            "reading": "own-text identifiers only (no names, no file names); candidates are review leads"}
    body = "".join(json.dumps(x, sort_keys=True) + "\n" for x in local_rows)
    Path(a.local_out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.local_out).write_text(body, encoding="utf-8", newline="\n")
    out = {"record_kind": "v3_streamA_work_identity_recall", "finding": "V3A-11",
           "canonical_tree_revision": "f8a46dfaec55a13f2aaac2fde4139ca0acd5cff9",
           "binary_register_sha256": hashlib.sha256(breg).hexdigest(),
           "population": pop_stats, "fields_left_out_for_provenance": dict(sorted(fstats.items())),
           "metadata_twin_keys": sum(1 for v in twins.values() if v > 1),
           "variant_benchmark": bench_out, "real_runs": real,
           "local_detail_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(), "local_detail_rows": len(local_rows),
           "matchers": {"old": "validate_against_generation.py case_keys/tokens/first_party (pinned, unchanged)",
                        "new": "work_identity.py"},
           "status": "Engineering measurement. Links are review candidates; no legal or work identity is decided."}
    Path(a.out_json).write_text(json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8",
                                newline="\n")
    print(json.dumps({k: out[k] for k in ("population", "variant_benchmark", "real_runs")}, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
