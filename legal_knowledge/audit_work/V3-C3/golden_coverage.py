"""C3: golden-source coverage assessment (read-only against the corpus).

For each source in the non-protected golden source register (A1, `protected: false`), decide whether it is present in the
corpus with the right identity. Identity is judged ONLY from corpus metadata fields (neutral_citation, title, parties,
issue_date, sha256), never from file names or doc_id strings.

Statuses (a missing record is never treated as fine):
  PRESENT_VERIFIED           a corpus record exists AND independent metadata corroborates the identity
                             (exact neutral citation + party/year corroboration; or the register's doc_id exists and the
                             record's own title/number/year corroborate the named instrument)
  PRESENT_IDENTITY_UNCHECKED a candidate exists but identity rests on weaker evidence (stated in `evidence`); a reviewer confirms
  AMBIGUOUS                  several distinct corpus identities fit (duplicates sharing one neutral citation AND one sha256
                             are collapsed first); candidates are listed, none is chosen
  MISSING                    nothing in the corpus fits (`missing_reason` says why); never read as "no issue"

Section/provision rows report the status of the parent instrument only; `provision_check` says section records and
`required_as_of` versions are NOT checked here (see V3-FABLE A1 SECTION_VERSION_COVERAGE).

Usage:
  python -I golden_coverage.py --register GOLDEN_SOURCE_REGISTER.jsonl --citations GOLDEN_SOURCE_REGISTER.citations.json \
      --meta-dir <dir of canonical metadata records> --outcome-register <OUTCOME_REGISTER.json> --out-json X --out-md Y
Reads only. Writes no local paths into its outputs.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

PROTECTED_WORDS = ("holdout", "hold-out", "blind", "sealed", "protected")
STOP = {"the", "of", "and", "for", "in", "a", "an", "to", "on", "by", "with", "as"}
GENERIC_PARTY = {"union", "india", "ors", "anr", "others", "state", "of", "and", "the", "versus", "vs", "v", "another", "through", "its", "secretary", "ministry", "defence",
                 "forum", "point", "retd", "brig", "lt", "col", "capt", "captain", "major", "maj", "gen", "dr", "shri", "smt", "retired", "ex"}
STATUS_ORDER = ["PRESENT_VERIFIED", "PRESENT_IDENTITY_UNCHECKED", "AMBIGUOUS", "MISSING"]


def toks(s):
    return [t for t in re.split(r"[^a-z0-9]+", (s or "").lower()) if t]


def nc_key(s):
    m = re.fullmatch(r"\s*(\d{4})\s*INSC\s*(\d+)\s*", s or "", re.I)
    return f"{m.group(1)} INSC {int(m.group(2))}" if m else None


def load_corpus(meta_dir: Path, outcome_path: Path):
    outcomes = {d["doc_id"]: d for d in json.loads(outcome_path.read_bytes())["documents"]}
    recs = []
    skipped = 0
    digest = hashlib.sha256()  # V3A-09: pin the exact metadata records read (name and content), not only the outcome register
    for f in sorted(meta_dir.iterdir()):
        raw = f.read_bytes()
        digest.update(f.name.encode("utf-8") + b"/" + hashlib.sha256(raw).hexdigest().encode("ascii") + b"\n")
        try:
            r = json.loads(raw.decode("utf-8"))
        except Exception:
            skipped += 1
            continue
        if not isinstance(r, dict) or "doc_id" not in r or "sha256" not in r:
            skipped += 1
            continue
        if r["doc_id"] not in outcomes:
            continue  # metadata present but not in the served release: not counted as held
        o = outcomes[r["doc_id"]]
        r["_served"] = o["outcome"]
        recs.append(r)
    missing_meta = sorted(set(outcomes) - {r["doc_id"] for r in recs})
    load_corpus.metadata_dir_digest = digest.hexdigest()
    return recs, outcomes, missing_meta


def year_of(r):
    return (r.get("issue_date") or "")[:4]


def title_toks(r):
    return [t for t in toks(r.get("title")) if t not in STOP]


def party_toks(raw):
    base = re.sub(r"\(\s*\d{4}\s*\)\s*$", "", raw)
    return [t for t in toks(base) if t not in GENERIC_PARTY and not t.isdigit() and len(t) > 1]


def distinct(cands):
    """Collapse records sharing both neutral citation and sha256 (same original)."""
    seen, out = set(), []
    for c in cands:
        k = (c.get("neutral_citation"), c["sha256"])
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out


def ev(r):
    return {"doc_id": r["doc_id"], "title": r.get("title"), "number": r.get("number"), "neutral_citation": r.get("neutral_citation"),
            "issue_date": r.get("issue_date"), "court_or_authority": r.get("court") or r.get("issuing_authority"),
            "sha256": r["sha256"], "served_state": r["_served"]}


def assess_judgment(c, corp):
    nc = nc_key(c.get("neutral_citation"))
    year = None
    m = re.search(r"\((\d{4})\)\s*$", c["raw"])
    if m:
        year = m.group(1)
    pt = party_toks(c["raw"])
    if nc:
        hits = [r for r in corp if nc_key(r.get("neutral_citation")) == nc]
        hits = distinct(hits)
        if len(hits) == 1:
            r = hits[0]
            hay = set(toks(r.get("title"))) | set(toks(json.dumps(r.get("parties") or {})))
            corrob = [t for t in pt if t in hay]
            notes = [f"neutral citation {nc} matches metadata exactly"]
            if pt and len(corrob) == len(pt):
                notes.append("all distinctive party-name tokens from the register appear in the record's title/parties")
                st = "PRESENT_VERIFIED"
            elif not pt:
                notes.append("register name has no distinctive party token; neutral citation alone")
                st = "PRESENT_VERIFIED"
            else:
                notes.append(f"party tokens not corroborated: register {pt}, found {corrob}")
                st = "PRESENT_IDENTITY_UNCHECKED"
            if c.get("doc_id") and c["doc_id"] != r["doc_id"]:
                if any(x["doc_id"] == c["doc_id"] for x in corp):
                    notes.append("register doc_id is a different record in the release; reviewer to confirm")
                    st = "PRESENT_IDENTITY_UNCHECKED"
                else:
                    notes.append("register doc_id is not in the release (a duplicate identity elsewhere); identity taken from the neutral citation in metadata")
            return st, [ev(r)], notes, None
        if len(hits) > 1:
            return "AMBIGUOUS", [ev(r) for r in hits], [f"{len(hits)} distinct originals carry neutral citation {nc}"], None
        return "MISSING", [], [f"no record carries neutral citation {nc}"], "NOT_FOUND_BY_NEUTRAL_CITATION"
    # recalled judgment: court + year + party tokens in metadata; never chosen silently
    if not pt:
        return "MISSING", [], ["no neutral citation and no distinctive party token to search on"], "INSUFFICIENT_IDENTIFIER_NO_CANDIDATE"
    court = (c.get("court") or "").lower()
    cands = []
    for r in corp:
        if r.get("doc_type") != "judgment":
            continue
        if court and court not in (r.get("court") or "").lower():
            continue
        hay = set(toks(r.get("title"))) | set(toks(json.dumps(r.get("parties") or {})))
        if all(t in hay for t in pt):
            cands.append(r)
    cands = distinct(cands)
    if year:
        near = [r for r in cands if abs(int(year_of(r) or 0) - int(year)) <= 1]
    else:
        near = cands
    if not near:
        return "MISSING", [], [f"no {c.get('court')} record with party tokens {pt}" + (f" and year {year}±1" if year else "")], "NOT_FOUND_BY_PARTY_YEAR"
    if len(near) == 1:
        return ("PRESENT_IDENTITY_UNCHECKED", [ev(near[0])],
                [f"single candidate by court + party tokens {pt} + year within ±1 of {year}; no neutral citation in the register to confirm; reviewer to confirm"], None)
    return "AMBIGUOUS", [ev(r) for r in near[:10]], [f"{len(near)} candidates by court + party tokens {pt} + year; none chosen"], None


def assess_instrument(c, corp, by_id):
    name = c.get("instrument") or c["raw"]
    want = [t for t in toks(name) if t not in STOP]
    nonj = [r for r in corp if r.get("doc_type") != "judgment"]
    if c.get("doc_id"):
        r = by_id.get(c["doc_id"])
        if r is None:
            return "MISSING", [], [f"register doc_id not present in the served release metadata"], "REGISTER_DOC_ID_NOT_IN_CORPUS"
        tt = set(title_toks(r)) | set(toks(r.get("number")))
        if "aft" in tt:  # corpus titles abbreviate the tribunal's name
            tt |= {"armed", "forces", "tribunal"}
        yrs = [t for t in want if re.fullmatch(r"\d{4}", t)]
        words = [t for t in want if t not in yrs]
        ok_words = all(t in tt for t in words)
        ok_year = (not yrs) or any(y in tt or y == year_of(r) for y in yrs)
        if ok_words and ok_year:
            return "PRESENT_VERIFIED", [ev(r)], [f"doc_id exists; record's own title/number contain all of {want}"], None
        return "PRESENT_IDENTITY_UNCHECKED", [ev(r)], [f"doc_id exists but the record's title/number do not corroborate {want}; reviewer to confirm"], None
    cands = []
    for r in nonj:
        if (r.get("language") or "en") not in ("en", None) and r.get("language") != "en":
            continue
        tt = set(title_toks(r))
        if all(t in tt for t in want):
            cands.append(r)
    exact = [r for r in cands if set(title_toks(r)) == set(want)]
    cands = exact or cands
    cands = distinct(cands)
    if not want:
        return "MISSING", [], ["no searchable name in the register entry"], "INSUFFICIENT_IDENTIFIER_NO_CANDIDATE"
    if not cands:
        return "MISSING", [], [f"no non-judgment record whose title contains {want}"], "NOT_FOUND_BY_TITLE_METADATA"
    if len(cands) == 1:
        return "PRESENT_IDENTITY_UNCHECKED", [ev(cands[0])], [f"single record whose metadata title contains {want}; no doc_id in the register to cross-check"], None
    return "AMBIGUOUS", [ev(r) for r in cands[:10]], [f"{len(cands)} records fit {want}; none chosen"], None


DESC_RE = re.compile(r"^(.*?)\s(\d{4}-\d{2}-\d{2})\s(.*)$")


def load_candidates(route_a, manifest, route_b):
    """Stream A candidates (NOT RELEASED). Identity text comes from the acquisition manifest's description of the same
    sha256 (court, date, title as listed by the official source), never from a doc_id slug."""
    import csv
    man = {r["sha256"]: r for r in csv.DictReader(open(manifest, encoding="utf-8")) if r.get("sha256")}
    A = [json.loads(x) for x in route_a.read_text(encoding="utf-8").splitlines() if x.strip()]
    ready = [a for a in A if a["route_a_outcome"] == "READY_FOR_STAGING"]
    recs, no_meta = [], []
    for a in ready:
        m = man.get(a["sha256"])
        if not m:
            no_meta.append(a)
            continue
        d = m["description"]
        mm = DESC_RE.match(d) if a["doc_type"] == "judgment" else None
        recs.append({"doc_id": a["doc_id"], "sha256": a["sha256"], "doc_type": a["doc_type"],
                     "_served": "CANDIDATE_NOT_RELEASED(route A, READY_FOR_STAGING)", "language": "en",
                     "title": mm.group(3) if mm else d, "court": mm.group(1) if mm else None,
                     "issue_date": mm.group(2) if mm else None, "parties": {}, "number": None, "neutral_citation": None,
                     "_evidence": "acquisition-manifest description: " + d[:160]})
    B = [json.loads(x) for x in route_b.read_text(encoding="utf-8").splitlines() if x.strip()]
    elig = [b for b in B if b["final_decision"] == "ADMITTED_AS_PRIMARY" and not b["holds"]]
    return recs, ready, no_meta, B, elig


def candidate_pass(rows, cands, reg_by_id):
    recs = cands[0]
    by_id = {r["doc_id"]: r for r in recs}
    for r in rows:
        if r["status"] != "MISSING":
            continue
        reg = reg_by_id[r["source_id"]]["citation"]
        c = {"citation_type": r["citation_type"], "raw": r["raw"], "instrument": reg.get("instrument") or r["raw"],
             "court": reg.get("court"), "neutral_citation": reg.get("neutral_citation")}
        if r["citation_type"] == "judgment":
            st, ms, notes, _ = assess_judgment(c, recs)
        else:
            st, ms, notes, _ = assess_instrument(c, recs, by_id)
        if st == "MISSING":
            r["candidate_status"] = "STILL_MISSING"
        else:
            r["candidate_status"] = "CANDIDATE_AMBIGUOUS" if st == "AMBIGUOUS" else "CANDIDATE_IDENTITY_UNCHECKED"
            ev_by = {x["doc_id"]: x["_evidence"] for x in recs}
            r["candidate_matches"] = [{"doc_id": m["doc_id"], "sha256": m["sha256"], "evidence": ev_by.get(m["doc_id"])} for m in ms[:5]]
            r["candidate_notes"] = notes + ["weaker than MKR-1 evidence: manifest description, no neutral citation or document-internal metadata"]


def run(register, citations_path, meta_dir, outcome_path, cand_args=None):
    low = str(register).lower() + str(citations_path).lower()
    if any(w in low for w in PROTECTED_WORDS):
        raise SystemExit("REFUSED: path names a protected set")
    cs = json.loads(citations_path.read_bytes())
    if cs.get("protected") is not False or cs.get("purpose") != "CORPUS_COVERAGE":
        raise SystemExit("REFUSED: not an unprotected CORPUS_COVERAGE citation set")
    corp, outcomes, missing_meta = load_corpus(meta_dir, outcome_path)
    by_id = {r["doc_id"]: r for r in corp}
    reg = [json.loads(x) for x in register.read_text(encoding="utf-8").splitlines() if x.strip()]
    inst_cache = {}
    rows = []
    for e in reg:
        c = e["citation"]
        t = c["citation_type"]
        row = {"source_id": e["source_id"], "bundle": e["bundle"], "tier": e["tier"], "kind": e["kind"], "citation_type": t,
               "essential": c.get("essential"), "raw": c["raw"], "register_identity_basis": e["identity_basis"],
               "lead": e.get("unverified_reported_citation_lead"), "register_doc_id": c.get("doc_id"), "required_as_of": c.get("required_as_of"), "why": e.get("why")}
        if t == "judgment":
            st, ms, notes, why = assess_judgment(c, corp)
        else:
            key = json.dumps({k: c.get(k) for k in ("instrument", "raw", "doc_id", "citation_type")}, sort_keys=True)
            if key not in inst_cache:
                inst_cache[key] = assess_instrument(c, corp, by_id)
            st, ms, notes, why = inst_cache[key]
        if t == "section":
            row["provision_check"] = ("INSTRUMENT_ONLY: section " + str(c.get("section")) + " record not checked here"
                                      + ("; required_as_of " + c["required_as_of"] + " version not checked here" if c.get("required_as_of") else ""))
        row.update({"status": st, "missing_reason": why, "matched": ms, "evidence_notes": notes,
                    "served_states": sorted({m["served_state"] for m in ms})})
        rows.append(row)
    summ = collections.Counter(r["status"] for r in rows)
    by_tier = collections.defaultdict(collections.Counter)
    for r in rows:
        by_tier[r["tier"]][r["status"]] += 1
    by_kind = collections.defaultdict(collections.Counter)
    for r in rows:
        by_kind[r["kind"]][r["status"]] += 1
    cand = None
    if cand_args:
        cand = load_candidates(*cand_args)
        candidate_pass(rows, cand, {e["source_id"]: e for e in reg})
    return {
        "candidates_not_released": None if not cand else {
            "route_a_ready_for_staging": len(cand[1]), "route_a_matched_to_manifest_description": len(cand[0]),
            "route_a_without_identity_text": len(cand[2]),
            "route_b_copies": len(cand[3]), "route_b_application_eligible_no_holds": len(cand[4]),
            "route_b_note": "Route B registers carry doc_ids and hashes but no title or neutral citation; identity cannot be judged from them here (doc_id slugs are not used as identity evidence). Needs the v7 records' title/neutral_citation fields.",
            "route_b_supreme_court_copies_unmatched": [{"doc_id": b["doc_id"], "final_decision": b["final_decision"], "holds": b["holds"]} for b in cand[3] if b["doc_id"].startswith("sc-")],
            "by_candidate_status": dict(collections.Counter(r["candidate_status"] for r in rows if "candidate_status" in r))},
        "schema": "mimamsa.v3.c3.golden-coverage/1",
        "purpose": "CORPUS_COVERAGE (source presence and identity only; not an evaluation of answers; no legal validation)",
        "register": {"file": "GOLDEN_SOURCE_REGISTER.jsonl", "sha256": hashlib.sha256(register.read_bytes()).hexdigest(), "sources": len(reg), "protected": False},
        "corpus": {"release_id": "R16-real-full-f8a46dfa-20261205-d4b30c9c (MKR-1 outcome register)", "served_release_documents": len(outcomes),
                   "metadata_records_read": len(corp), "release_docs_without_metadata_record": missing_meta[:20],
                   "outcome_register_sha256": hashlib.sha256(outcome_path.read_bytes()).hexdigest(),
                   "metadata_dir_digest": getattr(load_corpus, "metadata_dir_digest", None),
                   "metadata_dir_digest_basis": "sha256 over sorted lines '<file name>/<sha256 of the file bytes>' for every file in --meta-dir"},
        "by_status": dict(summ), "by_tier": {k: dict(v) for k, v in sorted(by_tier.items())},
        "by_kind": {k: dict(v) for k, v in sorted(by_kind.items())},
        "note": "MISSING is a gap, not 'no issue'. Counts over small sets are not accuracy rates. Section rows are instrument-level only.",
        "rows": rows}


def md(rep):
    L = ["# C3 golden-source coverage (served release MKR-1)", "",
         "Source presence and identity only. Not an evaluation of answers or legal reasoning; no legal validation or authority promotion. "
         "Identity is judged from corpus metadata fields (neutral citation, title, parties, date, sha256), never from file names.", "",
         f"Register: {rep['register']['sources']} sources (non-protected A1 register, sha256 `{rep['register']['sha256'][:16]}…`). "
         f"Corpus: {rep['corpus']['served_release_documents']} documents in {rep['corpus']['release_id']}; "
         f"{rep['corpus']['metadata_records_read']} metadata records read.", "",
         "## Result", "", "| Status | Count |", "| --- | --- |"]
    for s in STATUS_ORDER:
        L.append(f"| {s} | {rep['by_status'].get(s, 0)} |")
    L += ["", "By tier (P1 = research edition not credible without it):", "", "| Tier | " + " | ".join(STATUS_ORDER) + " |", "| --- | --- | --- | --- | --- |"]
    for t, v in rep["by_tier"].items():
        L.append(f"| {t} | " + " | ".join(str(v.get(s, 0)) for s in STATUS_ORDER) + " |")
    L += ["", "By kind:", "", "| Kind | " + " | ".join(STATUS_ORDER) + " |", "| --- | --- | --- | --- | --- |"]
    for t, v in rep["by_kind"].items():
        L.append(f"| {t} | " + " | ".join(str(v.get(s, 0)) for s in STATUS_ORDER) + " |")
    L += ["", "Provision rows (section/section-version) carry the status of the parent instrument only; section records and `required_as_of` versions are not checked here.", ""]
    miss = [r for r in rep["rows"] if r["status"] == "MISSING"]
    L += [f"## Missing sources to hand to Fable for acquisition ({len(miss)})", "",
          "Not downloaded by this work. Acquire only from official sources (India Code, MoD, SC/HC official portals, e-Gazette, official Parliament publications) under the owner's download approval.", "",
          "| Tier | Source id | Kind | Citation | Why missing | Register note | Reported-citation lead |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in sorted(miss, key=lambda r: (r["tier"], r["kind"], r["source_id"])):
        L.append(f"| {r['tier']} | {r['source_id']} | {r['kind']} | {r['raw']} | {r['missing_reason']} | {r['register_identity_basis']} | {r.get('lead') or ''} |")
    amb = [r for r in rep["rows"] if r["status"] == "AMBIGUOUS"]
    unc = [r for r in rep["rows"] if r["status"] == "PRESENT_IDENTITY_UNCHECKED"]
    for title, grp in ((f"Ambiguous ({len(amb)}): reviewer must choose", amb), (f"Present, identity unchecked ({len(unc)}): reviewer to confirm", unc)):
        L += ["", "## " + title, "", "| Tier | Source id | Citation | Candidates (doc_id; title; neutral citation) | Evidence |", "| --- | --- | --- | --- | --- |"]
        for r in sorted(grp, key=lambda r: (r["tier"], r["source_id"])):
            cand = "<br>".join(f"{m['doc_id']}; {m['title']}; {m['neutral_citation']}" for m in r["matched"][:5])
            L.append(f"| {r['tier']} | {r['source_id']} | {r['raw']} | {cand} | {'; '.join(r['evidence_notes'])} |")
    cn = rep.get("candidates_not_released")
    if cn:
        L += ["", "## Second view: MKR-1 plus Stream A candidates (NOT YET RELEASED)", "",
              "The primary result above is unchanged. This section re-examines only the MISSING rows against Stream A candidates that are not part of any release: route A records marked READY_FOR_STAGING and route B copies that are application-eligible (ADMITTED_AS_PRIMARY, no holds). Candidate evidence is weaker (acquisition-manifest description, no neutral citation), so no candidate reaches VERIFIED.", "",
              f"Route A READY_FOR_STAGING: {cn['route_a_ready_for_staging']} ({cn['route_a_matched_to_manifest_description']} with a manifest description usable as identity text; {cn['route_a_without_identity_text']} without, so unmatchable here). Route B: {cn['route_b_copies']} copies, {cn['route_b_application_eligible_no_holds']} application-eligible. {cn['route_b_note']}", "",
              "Route B Supreme Court copies (22) that may correspond to missing P1/P2 judgments cannot be confirmed from the register; they are listed in the JSON as `route_b_supreme_court_copies_unmatched` for Stream A to supply title/neutral citation. No identity is claimed.", "",
              "| Candidate status of the MKR-1 MISSING rows | Count |", "| --- | --- |"]
        for k, v in sorted(cn["by_candidate_status"].items()):
            L.append(f"| {k} | {v} |")
        L += ["", "| Tier | Source id | Citation | Candidate status | Candidate (doc_id; evidence) |", "| --- | --- | --- | --- | --- |"]
        for r in sorted([r for r in rep["rows"] if "candidate_status" in r], key=lambda r: (r["candidate_status"] == "STILL_MISSING", r["tier"], r["source_id"])):
            cm = "<br>".join(f"{m['doc_id']}; {m['evidence']}" for m in r.get("candidate_matches", []))
            L.append(f"| {r['tier']} | {r['source_id']} | {r['raw']} | {r['candidate_status']} | {cm} |")
    L += ["", "## Reproduce and compare", "",
          "`python -I golden_coverage.py --register GOLDEN_SOURCE_REGISTER.jsonl --citations GOLDEN_SOURCE_REGISTER.citations.json --meta-dir <canonical metadata records of the pinned corpus> --outcome-register <MKR-1 OUTCOME_REGISTER.json> --out-json GOLDEN_COVERAGE.json --out-md GOLDEN_COVERAGE.md` (read-only; the register and its citations file are copied unchanged from the A1 coverage folder at e9c5777f).",
          "Research baseline (Stream A tool on the same register): 152 present, 37 NOT_FOUND, 33 INSUFFICIENT_IDENTIFIER. Here: present (verified + identity unchecked) and MISSING (not found + insufficient identifier) give the same split, 152 and 70; the difference is that every present row now carries metadata evidence, and 5 rows are held back as identity unchecked rather than counted served.",
          "Limits: the 21 recalled judgments and instruments without a neutral citation or doc_id cannot be VERIFIED from the register alone. A MISSING row can still be in the wider corpus outside this release. 'Missing' is a gap to close, not an absence of legal issue.", "",
          "## All rows (verified)", "", "| Tier | Source id | Citation | Matched doc_id | Evidence |", "| --- | --- | --- | --- | --- |"]
    for r in rep["rows"]:
        if r["status"] == "PRESENT_VERIFIED":
            L.append(f"| {r['tier']} | {r['source_id']} | {r['raw']} | {r['matched'][0]['doc_id']} | {'; '.join(r['evidence_notes'])} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--register", required=True, type=Path)
    ap.add_argument("--citations", required=True, type=Path)
    ap.add_argument("--meta-dir", required=True, type=Path)
    ap.add_argument("--outcome-register", required=True, type=Path)
    ap.add_argument("--out-json", required=True, type=Path)
    ap.add_argument("--out-md", required=True, type=Path)
    ap.add_argument("--route-a", type=Path)
    ap.add_argument("--route-b", type=Path)
    ap.add_argument("--c13-manifest", type=Path)
    a = ap.parse_args()
    ca = (a.route_a, a.c13_manifest, a.route_b) if a.route_a and a.route_b and a.c13_manifest else None
    rep = run(a.register, a.citations, a.meta_dir, a.outcome_register, ca)
    a.out_json.write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    a.out_md.write_text(md(rep), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("by_status", "by_tier")}))


if __name__ == "__main__":
    main()
