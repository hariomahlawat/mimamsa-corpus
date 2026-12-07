"""Validate the preserved nomenclature (embedded legal intelligence) against a producer generation.

Three checks; nothing here infers legal identity, everything proposed is a review candidate:
  1. Integrity: the local nomenclature outputs still match their SHA256SUMS (build_nomenclature.py --check proves they
     reproduce from the live collection; run separately).
  2. Copy identity: how many generation identities are byte copies (source sha256) of nomenclature files. Only these
     could carry nomenclature associations by identity.
  3. Work-level candidates for the generation's ELIGIBLE v1 records, from rule-parsed fields only:
       CASE_NUMBER     same number and year (and type where both sides print one), courts compatible;
       PARTIES_DATE    same printed date, courts compatible, and every distinctive token of the filename's first party
                       appears in the record's petitioner side (distinctive = 4+ letters, not a common legal word).
     Party-only overlaps are counted but are not candidates. Candidates are for review; none is applied to a record.

Per-pair candidates stay local (filenames carry personal names); the committed output holds aggregates only.

    python -I validate_against_generation.py --nomenclature <DATA>/v3-exec/nomenclature --stage <generation stage>
        --v1-meta <dir of v1 meta json> --out-json <committed aggregate> --local-out <local candidates jsonl>
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

STOP = {"union", "india", "uoi", "others", "ors", "anr", "another", "state", "versus", "through", "secretary",
        "ministry", "defence", "chief", "army", "staff", "officer", "commanding", "commandant", "general", "lieutenant",
        "colonel", "major", "captain", "naik", "havildar", "sepoy", "lance", "subedar", "signalman", "gunner",
        "sowar", "rifleman", "craftsman", "nursing", "flight", "wing", "commander", "squadron", "leader", "group",
        "petitioner", "respondent", "appellant", "applicant", "petitioners", "respondents", "appellants", "applicants",
        "shri", "smt", "late", "retd", "retired", "force", "navy", "court", "martial", "other", "with", "and", "the",
        "judgment", "order", "docx", "pdf"}
COURT_MAP = {"SC": "Supreme Court of India", "AFT": "Armed Forces Tribunal", "AFT PB": "Armed Forces Tribunal",
             "DELHC": "High Court of Delhi", "PHHC": "High Court of Punjab and Haryana", "ALLHC": "Allahabad High Court",
             "JKHC": "High Court of Jammu and Kashmir"}
CASE = re.compile(r"(?:(?P<type>[A-Za-z][A-Za-z.()]*?)[\s/.-]*)?(?P<num>\d{1,6})(?:\s*\([A-Za-z]\))?\s*(?:/|-|of)\s*(?P<year>(?:19|20)\d\d)")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def case_keys(raw: str) -> set[tuple]:
    out = set()
    for m in CASE.finditer(raw or ""):
        t = re.sub(r"[^A-Z]", "", (m.group("type") or "").upper()) or None
        out.add((t, int(m.group("num")), int(m.group("year"))))
    return out


def tokens(x) -> set[str]:
    if x is None:
        return set()
    if isinstance(x, dict):
        return set().union(*(tokens(v) for v in x.values())) if x else set()
    if isinstance(x, (list, tuple)):
        return set().union(*(tokens(v) for v in x)) if x else set()
    return {w for w in re.findall(r"[a-z]+", str(x).lower()) if len(w) >= 4 and w not in STOP}


def first_party(parse: dict):
    p = parse.get("parties")
    if isinstance(p, dict):
        return p.get("petitioner") or p.get("first") or next(iter(p.values()), None)
    if isinstance(p, (list, tuple)) and p:
        return p[0]
    if isinstance(p, str):
        return re.split(r"\b(?:vs?\.?|versus)\b", p, flags=re.I)[0]
    cn = parse.get("case_name")
    return re.split(r"\b(?:vs?\.?|versus)\b", cn, flags=re.I)[0] if cn else None


def record_petitioner(meta: dict):
    p = meta.get("parties")
    if isinstance(p, dict):
        return p.get("petitioner") or p.get("appellant") or p.get("applicant")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    for k in ("nomenclature", "stage", "v1-meta", "out-json", "local-out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(argv)
    nom = Path(a.nomenclature)
    # 1. integrity
    sums = {}
    for line in (nom / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        h, n = line.split("  ", 1)
        sums[n] = h
    integrity = {n: sha((nom / n).read_bytes()) == h for n, h in sums.items()}
    files = [json.loads(x) for x in open(nom / "FILES.jsonl", encoding="utf-8")]
    edges = [json.loads(x) for x in open(nom / "EDGES.jsonl", encoding="utf-8")]
    prov_by_copy = collections.defaultdict(set)
    for e in edges:
        if e["edge_kind"] == "associated_with_provision" and str(e.get("target", "")).startswith("PROV:"):
            prov_by_copy[e["source"].split(":", 1)[1]].add(e["target"])
    # 2. copy identity
    stage = Path(a.stage)
    idents = [json.loads(x) for x in open(stage / "exchange/identities.jsonl", encoding="utf-8")]
    adms = [json.loads(x) for x in open(stage / "exchange/admissions.jsonl", encoding="utf-8")]
    eff = {}
    for x in adms:
        k = (x["subject"]["doc_id"], x["subject"]["source_copy_sha256"])
        if k not in eff or x["revision"] > eff[k]["revision"]:
            eff[k] = x
    elig = {k for k, x in eff.items() if x["application_eligible"]}
    nom_shas = {f["sha256"] for f in files}
    byte_copies = sum(1 for i in idents if i["source_copy"]["sha256"] in nom_shas)
    # 3. work-level candidates
    metas = {}
    for p in Path(a.v1_meta).iterdir():
        m = json.loads(p.read_text(encoding="utf-8"))
        if (m["doc_id"], m["sha256"]) in elig:
            metas[m["doc_id"]] = m
    by_case, by_date = collections.defaultdict(list), collections.defaultdict(list)
    for m in metas.values():
        for c in m.get("case_numbers") or []:
            for t, n, y in case_keys(c):
                by_case[(n, y)].append((t, m))
        if m.get("issue_date"):
            by_date[m["issue_date"]].append(m)
    cands, party_only = [], 0
    for f in files:
        pz = f["parse"]
        court = COURT_MAP.get(((pz.get("court") or {}).get("code")) or "")
        ok_court = lambda m: court is None or m.get("court") == court  # noqa: E731
        seen = set()
        for cn in pz.get("case_numbers") or []:
            for t, n, y in case_keys(cn.get("raw")):
                for t2, m in by_case.get((n, y), []):
                    if (t is None or t2 is None or t == t2) and ok_court(m) and m["doc_id"] not in seen:
                        seen.add(m["doc_id"])
                        cands.append({"basis": "CASE_NUMBER", "nomenclature_copy": f["sha256"], "doc_id": m["doc_id"]})
        fp = tokens(first_party(pz))
        if fp:
            if pz.get("judgment_date"):
                for m in by_date.get(pz["judgment_date"], []):
                    if ok_court(m) and fp <= tokens(record_petitioner(m)) and m["doc_id"] not in seen:
                        seen.add(m["doc_id"])
                        cands.append({"basis": "PARTIES_DATE", "nomenclature_copy": f["sha256"], "doc_id": m["doc_id"]})
            party_only += sum(1 for m in metas.values() if m["doc_id"] not in seen and fp <= tokens(record_petitioner(m)))
    for c in cands:
        c["provision_associations"] = len(prov_by_copy.get(c["nomenclature_copy"], ()))
        c["state"] = "CANDIDATE_FOR_REVIEW"
    local = Path(a.local_out)
    local.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(json.dumps(c, sort_keys=True) + "\n" for c in sorted(cands, key=lambda c: (c["doc_id"], c["nomenclature_copy"])))
    local.write_text(body, encoding="utf-8")
    out = {"record_kind": "v3_streamA_nomenclature_validation", "corpus_generation_id": json.loads(
               (stage / "exchange/GENERATION.json").read_text(encoding="utf-8"))["corpus_generation_id"],
           "nomenclature_outputs_match_sha256sums": all(integrity.values()), "nomenclature_files": len(files),
           "generation_identities": len(idents), "eligible_records": len(metas),
           "identities_that_are_byte_copies_of_nomenclature_files": byte_copies,
           "candidates": dict(collections.Counter(c["basis"] for c in cands)),
           "eligible_records_with_a_candidate": len({c["doc_id"] for c in cands}),
           "nomenclature_files_with_a_candidate": len({c["nomenclature_copy"] for c in cands}),
           "candidates_carrying_provision_associations": sum(1 for c in cands if c["provision_associations"]),
           "party_only_overlaps_not_candidates": party_only,
           "local_candidates_sha256": sha(body.encode("utf-8")), "local_candidates_rows": len(cands),
           "rules": __doc__.split("Per-pair")[0].strip(),
           "status": "Review candidates only. No identity is inferred and nothing is applied to a record."}
    Path(a.out_json).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rules"}, indent=1))
    return 0 if out["nomenclature_outputs_match_sha256sums"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
