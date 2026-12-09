"""Apply the C4 decision rules to the private run evidence and fill the referral register.
Reads runs2.json (private), the referral register (copy), writes the classified register (metadata only).
Rules (decision record section 3):
  R1 run aligns >= 0.90 token coverage with a named verified public document -> VERIFIED (source named)
  R2 run in manual commentary (Part I or notes) and < 0.60 alignment with any verified public text -> MANUAL_DERIVED
  R3 commentary with 0.60-0.90 alignment -> UNRESOLVED (partial correspondence)
  R2s commentary run shorter than 12 words (9-gram strict index only) with < 0.60 alignment -> UNRESOLVED
      (too short to attribute derivation deterministically; held open, not cleared)
  R4 run in a statutory-type manual location (reproduced Act/Rule text, appendix forms, Vol 3, amendment footnote,
     unplaced) without R1 -> UNRESOLVED (statutory in nature; no verified public copy of that wording held)
  File = worst run: MANUAL_DERIVED > UNRESOLVED > VERIFIED.
"""
import collections, csv, json, sys
from pathlib import Path

runs_path, reg_in, reg_out, scope = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
REVIEWED_ON = "2026-12-09"
REVIEWER = "C4 reviewer (session claude/v3-c4-miml-store; deterministic private alignment, no wording read)"
DEC = "legal_knowledge/audit_work/V3-C4/MIML_REFERRAL_DECISION_2026-12-09.md"
COMM = {"NOTES_COMMENTARY", "PART_I_COMMENTARY"}
R = json.load(open(runs_path, encoding="utf-8"))
for extra in sys.argv[5:]:
    R += json.load(open(extra, encoding="utf-8"))


def label(d):
    if d.startswith("c5_documented/"):
        h = d.split("/")[1][:-4]
        return {"c5ef95a9": "Gazette of India 1954 facsimile, Army Rules 1954 incl. appendix forms (C5 DOCUMENTED_PRIMARY, sha256 c5ef95a9)",
                "e9bf2114": "Gazette facsimile, Army Rules amendment S.R.O. 17(E)/1993 (C5 DOCUMENTED_PRIMARY, sha256 e9bf2114)"}.get(
            h[:8], f"C5 DOCUMENTED_PRIMARY copy sha256 {h[:8]}")
    if d == "text/rules-army-rules-1954.txt":
        return "India Code, Army Rules 1954 (held text incl. India Code editorial notes)"
    if d.startswith("text/") and d[5:7] in ("sc", "hc", "af"):
        return "held judgment " + d[5:-4]
    if d.startswith("acquired_judgment/"):
        return "acquired SC judgment body " + d.split("/")[1][:8]
    if d.startswith("sections/"):
        return "India Code sections, " + d.split("/")[1]
    return "held public text " + d.split("/")[-1].replace(".txt", "")


def run_cat(r):
    cov, k = r["fuzzy_token_coverage"], r["manual_kind"]
    if cov >= 0.90:
        return "V", "R1"
    if k in COMM:
        if cov < 0.60:
            return ("M", "R2") if r["run_words"] >= 12 else ("U", "R2s")
        return ("U", "R3")
    return "U", "R4"


byfile = collections.defaultdict(list)
for r in R:
    byfile[r["path"]].append(r)
rows = list(csv.DictReader(open(reg_in, encoding="utf-8")))
out = []
for row in rows:
    rs = byfile.get(row["path"])
    if rs and (scope == "all" or row["v3"] == "yes"):
        cats = [(run_cat(r), r) for r in rs]
        c = collections.Counter(x[0][0] for x in cats)
        rules = collections.Counter(x[0][1] for x in cats)
        src = collections.Counter(label(r["fuzzy_best_doc"]) for (cc, _), r in cats if cc == "V")
        mlines = sorted({r["file_line"] for (cc, _), r in cats if cc == "M"})
        ulines = sorted({r["file_line"] for (cc, _), r in cats if cc == "U"})
        kinds_u = collections.Counter(r["manual_kind"] for (cc, _), r in cats if cc == "U")
        if c["M"]:
            cat = "MANUAL_DERIVED_REMOVE_OR_RESTRICT"
        elif c["U"]:
            cat = "UNRESOLVED_PROVENANCE"
        else:
            cat = "VERIFIED_PUBLIC_STATUTORY_OR_JUDICIAL_WORDING"
        basis = "12-word fingerprint runs" if int(row["fp12_matches"] or 0) else "strict 9-gram runs (no 12-word match)"
        parts = [f"{basis} {len(rs)}: verified {c['V']}, manual-derived {c['M']}, unresolved {c['U']}"]
        if src:
            parts.append("verified sources: " + "; ".join(f"{s} x{n}" for s, n in src.most_common(4)))
        if mlines:
            parts.append("manual-derived at lines " + " ".join(map(str, mlines[:40])) + (" ..." if len(mlines) > 40 else ""))
        if ulines:
            parts.append("unresolved (" + ", ".join(f"{k} {n}" for k, n in kinds_u.most_common()) + ") at lines "
                         + " ".join(map(str, ulines[:40])) + (" ..." if len(ulines) > 40 else ""))
        row.update(reviewer_category=cat, reuse_basis=" | ".join(parts),
                   decision_ref=DEC + "#" + "+".join(sorted(rules)), reviewer=REVIEWER, reviewed_on=REVIEWED_ON)
    out.append(row)
with open(reg_out, "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader(); w.writerows(out)
done = [r for r in out if r["reviewer_category"]]
print(json.dumps({"classified": len(done), "by_category": dict(collections.Counter(r["reviewer_category"] for r in done)),
                  "v3_classified": sum(r["v3"] == "yes" for r in done)}))
