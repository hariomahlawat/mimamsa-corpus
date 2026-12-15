"""V3 Stream A D-3 R2: confirm the owner's Q4 fences on the successor generation (read only).

Owner decision Q4 (2026-12-09, option A): technical review now, legal review later; publish to the research HF branch
with the existing fences: search-only, not quotable, text_reliability not_assessed. Admin publication is not legal
validation. This tool checks, fail closed, that the generation carries those fences; it changes nothing.

Checked (counts over every identity, and separately over the copies whose G06 binding changed to page OCR):
  F1  every page-OCR text derivative (pipeline v3a-page-ocr): quoting_permitted false, text_reliability not_assessed
  F2  every identity's research_eligibility: quoting_permitted false and graph_evidence_permitted false (state
      NOT_ASSESSED or SEARCH_ONLY; never ELIGIBLE_FULL)
  F3  every eligible effective admission: service_scope SEARCHABLE (text search only; the schema has no wider scope);
      every ineligible one: NONE
  F4  no derivative anywhere declares quoting_permitted true or a text_reliability other than not_assessed
  F5  (with --v1-derived-text) the v1 derived-text records the release serves for the changed copies: quoting_permitted
      false
  F6  no legal-approval or authority field is introduced: no identity or admission carries a key containing
      "legal_approval" or "authority_promot"

    python -I d3r2_fence_check.py --stage <successor stage> [--v1-derived-text <bundle>/data/derived_text.jsonl] --out <json>
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

PAGE_OCR = "v3a-page-ocr"


def jl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def check(stage: Path, v1: Path | None) -> dict:
    ex = stage / "exchange"
    idents = jl(ex / "identities.jsonl")
    adms = jl(ex / "admissions.jsonl")
    sup = {a.get("supersedes_admission_id") for a in adms}
    eff = {(a["subject"]["doc_id"], a["subject"]["source_copy_sha256"]): a for a in adms if a["admission_id"] not in sup}
    changed = {k for k, a in eff.items() if a["rule_set"]["id"] == "streama-route-b-admission"}
    issues: list[dict] = []
    c = collections.Counter()

    def bad(code, key, detail=""):
        issues.append({"code": code, "doc_id": key[0], "sha256": key[1][:16], "detail": detail})

    for i in idents:
        key = (i["doc_id"], i["source_copy"]["sha256"])
        re_ = i["research_eligibility"]
        c[f"research_eligibility.state={re_['state']}"] += 1
        if re_["quoting_permitted"] or re_["graph_evidence_permitted"] or re_["state"] == "ELIGIBLE_FULL":
            bad("F2_RESEARCH_ELIGIBILITY_WIDER", key, re_["state"])
        for d in i.get("text_derivatives") or []:
            if d.get("quoting_permitted") is not False or d.get("text_reliability") != "not_assessed":
                bad("F4_DERIVATIVE_FENCE", key, d["pipeline_name"])
            if d["pipeline_name"] == PAGE_OCR:
                c["page_ocr_derivatives"] += 1
                c["page_ocr_derivatives_fenced"] += int(d.get("quoting_permitted") is False
                                                       and d.get("text_reliability") == "not_assessed")
                if key in changed:
                    c["changed_copies_page_ocr_fenced"] += int(d.get("quoting_permitted") is False
                                                               and d.get("text_reliability") == "not_assessed")
        for rec in (i,):
            if any("legal_approval" in k or "authority_promot" in k for k in json.dumps(rec).split('"')[1::2]):
                bad("F6_LEGAL_FIELD", key)
    for k, a in eff.items():
        want = "SEARCHABLE" if a["application_eligible"] else "NONE"
        c[f"effective.service_scope={a['service_scope']}"] += 1
        if a["service_scope"] != want:
            bad("F3_SERVICE_SCOPE", k, a["service_scope"])
        if any("legal_approval" in x or "authority_promot" in x for x in json.dumps(a).split('"')[1::2]):
            bad("F6_LEGAL_FIELD", k)
    c["changed_copies"] = len(changed)
    if v1 is not None:
        v1q = collections.Counter()
        for t in jl(v1):
            k = (t["doc_id"], t["source_copy_sha256"])
            if k in changed:
                v1q[t.get("quoting_permitted")] += 1
                if t.get("quoting_permitted") is not False:
                    bad("F5_V1_QUOTABLE", k)
        c["changed_copies_v1_records_quoting_false"] = v1q.get(False, 0)
        c["changed_copies_v1_records_other"] = sum(v for q, v in v1q.items() if q is not False)
    return {"record_kind": "v3_streamA_d3r2_fence_check", "ok": not issues, "issues": issues[:200],
            "issue_counts": dict(collections.Counter(i["code"] for i in issues)), "counts": dict(sorted(c.items()))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True)
    ap.add_argument("--v1-derived-text")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res = check(Path(a.stage), Path(a.v1_derived_text) if a.v1_derived_text else None)
    Path(a.out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("ok", "issue_counts", "counts")}, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
