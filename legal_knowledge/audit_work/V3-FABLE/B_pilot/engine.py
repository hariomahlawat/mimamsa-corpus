"""Pilot evidence engine: deterministic, replayable, bitemporal.

Two clocks
  as_of        legal time: the date on which the law is to be applied
  known_as_of  system time: what this system had recorded by then (replay of knowledge_log.jsonl)

What the engine will and will not do
  - It never states a proposition that is not in knowledge.json with verified evidence spans.
  - Only the Court's own text (COURT, COURT_ORDER) and STATUTE count as authority. Headnotes (EDITORIAL), counsel's
    arguments (SUBMISSION) and reservations never do. A passage known only through quotation in another judgment
    (QUOTED) is reported as second-hand.
  - A proposition's kind must agree with the role of every span supporting it. A mismatch is an integrity finding,
    and the proposition is excluded from authority until corrected.
  - Conflicts are resolved by recorded judicial treatment, then by bench strength. Anything else is CONTESTED.
  - Where nothing held decides the point, the answer is ABSTAIN with the reason and the gap.
  - Every answer carries its trace (rule firings in order) and a sha256 of its canonical form. Same inputs, same hash.

No model is called anywhere in this file.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROLE_FOR_KIND = {
    "COURT": {"COURT_REASONING", "COURT_CONCLUSION", "COURT_ISSUE"},
    "COURT_ORDER": {"OPERATIVE_ORDER"},
    "COURT_RESERVATION": {"COURT_RESERVATION"},
    "EDITORIAL": {"EDITORIAL_HEADNOTE", "EDITORIAL_TREATMENT_TABLE"},
    "SUBMISSION": {"PARTY_SUBMISSION"},
    "QUOTED": {"QUOTED_AUTHORITY"},
    "STATUTE": {"STATUTE_TEXT"},
}
AUTHORITY_KINDS = {"COURT", "COURT_ORDER", "STATUTE"}
NEGATIVE = {"HELD_NOT_CORRECT_LAW", "OVERRULED", "BASIS_DISAPPROVED"}


def canonical(o) -> str:
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


class Knowledge:
    def __init__(self, root: Path = HERE / "evidence"):
        k = json.loads((root / "knowledge.json").read_bytes())
        self.issue = k["issue"]
        self.sources = {s["source_id"]: s for s in k["sources"]}
        self.props_final = {p["prop_id"]: p for p in k["propositions"]}
        self.treatments = {t["treatment_id"]: t for t in k["treatments"]}
        self.gaps = k["known_gaps"]
        self.spans = {}
        for line in (root / "spans.jsonl").read_text(encoding="utf-8").splitlines():
            s = json.loads(line)
            self.spans[s["span_id"]] = s
        self.log = [json.loads(l) for l in (root / "knowledge_log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]

    # ---- system time -------------------------------------------------------------------------------------
    def state(self, known_as_of: str | None) -> dict:
        """Replay the log up to known_as_of. Returns the propositions, sources and treatments known then."""
        props, sources, treatments, withdrawn, history = {}, set(), set(), {}, []
        for e in self.log:
            if known_as_of and e["recorded_at"] > known_as_of:
                break
            history.append(e["seq"])
            if e["op"] == "INGEST":
                sources.update(e["sources"])
                treatments.update(e.get("treatments", []))
                for pid in e["props"]:
                    p = dict(self.props_final[pid])
                    p.update(e.get("overrides", {}).get(pid, {}))
                    props[pid] = p
            elif e["op"] == "CORRECT":
                props[e["prop"]].update(e["set"])
            elif e["op"] == "WITHDRAW":
                withdrawn[e["prop"]] = {"seq": e["seq"], "reason": e["reason"], "replaced_by": e.get("replaced_by")}
        return {"props": props, "sources": sources, "treatments": treatments, "withdrawn": withdrawn, "log_seqs": history}

    # ---- integrity ---------------------------------------------------------------------------------------
    def integrity(self, st: dict) -> list[dict]:
        out = []
        for pid, p in sorted(st["props"].items()):
            for sid in p["support"]:
                sp = self.spans.get(sid)
                if sp is None:
                    out.append({"code": "SPAN_MISSING", "prop": pid, "span": sid})
                elif hashlib.sha256(sp["quote"].encode("utf-8")).hexdigest() != sp["quote_sha256"]:
                    out.append({"code": "SPAN_HASH_MISMATCH", "prop": pid, "span": sid})
                elif sp["role"] not in ROLE_FOR_KIND.get(p["kind"], set()):
                    out.append({"code": "ROLE_KIND_MISMATCH", "prop": pid, "span": sid, "prop_kind": p["kind"], "span_role": sp["role"]})
                elif sp["doc_id"] != (self.sources[p.get("via") or p["source"]]["doc_id"]):
                    out.append({"code": "SPAN_FROM_OTHER_SOURCE", "prop": pid, "span": sid})
        return out

    def locator(self, sid: str) -> dict:
        s = self.spans[sid]
        return {"span_id": sid, "doc_id": s["doc_id"], "para": s["para"], "page": s["page"], "lines": [s["line_start"], s["line_end"]],
                "role": s["role"], "speaker": s["speaker"], "quote_sha256": s["quote_sha256"][:16]}

    # ---- answer ------------------------------------------------------------------------------------------
    def answer(self, sub_issue: str, as_of: str, known_as_of: str | None = None, enforce_roles: bool = True) -> dict:
        trace = []
        st = self.state(known_as_of)
        trace.append({"rule": "R0_REPLAY_LOG", "known_as_of": known_as_of or "latest", "log_seqs": st["log_seqs"]})
        bad = self.integrity(st)
        bad_props = sorted({b["prop"] for b in bad}) if enforce_roles else []
        if not enforce_roles:
            trace.append({"rule": "R1_INTEGRITY_DISABLED_FOR_ABLATION", "ignored_findings": len(bad)})
        elif bad:
            trace.append({"rule": "R1_INTEGRITY", "excluded_from_authority": bad_props, "findings": bad})
        statute = self.sources["SRC-AFT"]
        if "SRC-AFT" in st["sources"] and as_of < statute["in_force_from"]:
            trace.append({"rule": "R2_INSTRUMENT_NOT_IN_FORCE", "instrument": "SRC-AFT", "in_force_from": statute["in_force_from"]})
            return self._finish(sub_issue, as_of, known_as_of, "NOT_APPLICABLE", "The Armed Forces Tribunal Act 2007 was not in force on this date; there was no Tribunal order to review.", [], [], [], [], trace, st)

        cand = [p for p in st["props"].values() if (p["sub_issue"] == sub_issue or sub_issue in p.get("also_sub_issues", [])) and p["prop_id"] not in st["withdrawn"]]
        authority, second_hand, not_authority, open_points = [], [], [], []
        for p in sorted(cand, key=lambda x: x["prop_id"]):
            src = self.sources[p["source"]]
            dated = src.get("decided") or src.get("in_force_from")
            if dated and dated > as_of:
                trace.append({"rule": "R3_NOT_YET_DECIDED", "prop": p["prop_id"], "dated": dated})
                continue
            if p["prop_id"] in bad_props:
                not_authority.append((p, "INTEGRITY_EXCLUDED"))
            elif p["kind"] in AUTHORITY_KINDS:
                authority.append(p)
            elif p["kind"] == "QUOTED":
                second_hand.append(p)
            elif p["kind"] == "COURT_RESERVATION" or p.get("polarity") == "OPEN":
                open_points.append(p)
            else:
                not_authority.append((p, p["kind"]))
        # a COURT proposition that only states an open distinction is not a decision of the point
        for p in list(authority):
            if p.get("polarity") == "OPEN":
                authority.remove(p)
                open_points.append(p)
        trace.append({"rule": "R4_CLASSIFY", "authority": [p["prop_id"] for p in authority], "second_hand": [p["prop_id"] for p in second_hand],
                      "open": [p["prop_id"] for p in open_points], "not_authority": [[p["prop_id"], why] for p, why in not_authority]})

        # judicial treatment in force on as_of
        treated = {}
        for tid in sorted(st["treatments"]):
            t = self.treatments[tid]
            if t["effective"] <= as_of:
                treated.setdefault(t["target_prop"], []).append(t)
        later = {}
        for tid in sorted(st["treatments"]):
            t = self.treatments[tid]
            if t["effective"] > as_of:
                later.setdefault(t["target_prop"], []).append(t)
        operative, displaced, doubted, uncertain = [], [], [], []
        for p in authority:
            ts = treated.get(p["prop_id"], [])
            neg = [t for t in ts if t["type"] in NEGATIVE and self.sources[t["by_source"]]["bench_strength"] > (self.sources[p["source"]]["bench_strength"] or 0)]
            unc = [t for t in ts if t["type"] == "NEGATIVE_SCOPE_UNCERTAIN"]
            if unc and not neg:
                uncertain.append(p)
                trace.append({"rule": "R5B_STATUS_UNCERTAIN", "prop": p["prop_id"], "by": [t["treatment_id"] for t in unc],
                              "why": "a larger bench disapproved the decision, but whether this proposition falls within the disapproval is not stated"})
            elif neg:
                displaced.append((p, neg))
                trace.append({"rule": "R5_DISPLACED_BY_LARGER_BENCH", "prop": p["prop_id"], "by": [t["treatment_id"] for t in neg]})
            else:
                operative.append(p)
                if any(t["type"] == "DOUBTED" for t in ts):
                    doubted.append(p["prop_id"])
                    trace.append({"rule": "R6_DOUBTED_NOT_DISPLACED", "prop": p["prop_id"], "by": [t["treatment_id"] for t in ts if t["type"] == "DOUBTED"],
                                  "why": "a bench of equal strength cannot overrule; the proposition stays operative but is flagged"})

        court_ops = [p for p in operative if p["kind"] in ("COURT", "COURT_ORDER")]
        restricts = [p for p in court_ops if p["polarity"] == "RESTRICTS"]
        preserves = [p for p in court_ops if p["polarity"] == "PRESERVES"]
        qualifies = [p for p in court_ops if p["polarity"] == "QUALIFIES"]
        statutes = [p for p in operative if p["kind"] == "STATUTE"]

        if uncertain:
            code, text = "UNSETTLED", "A statement of the Court on this point comes from a judgment later held not to lay down the correct law, and the later judgment does not say whether this point survives. Any other authority listed does not resolve that. A legal adviser must decide."
            trace.append({"rule": "R7_UNSETTLED", "props": [p["prop_id"] for p in uncertain]})
        elif not court_ops and not statutes:
            code, text = "ABSTAIN", "No held authority decides this point on this date."
            if open_points or second_hand:
                text = "The held judgments leave this point open; the only passage that speaks to it is known second-hand through quotation."
            trace.append({"rule": "R7_ABSTAIN", "why": "no operative authority of the Court or statute on this sub-issue"})
        elif not court_ops:
            code, text = "STATUTE_ONLY", "Only the statute speaks on this date; no held judgment of the Court had decided the point."
            trace.append({"rule": "R7_STATUTE_ONLY"})
        elif restricts and preserves:
            top_r = max(self.sources[p["source"]]["bench_strength"] for p in restricts)
            top_p = max(self.sources[p["source"]]["bench_strength"] for p in preserves)
            if top_r == top_p:
                code, text = "CONTESTED", "Operative decisions of equal bench strength point in different directions on this date."
            else:
                code = "PRESERVED" if top_p > top_r else "RESTRICTED"
                text = "Decisions conflict; the larger bench prevails."
            trace.append({"rule": "R8_CONFLICT", "restricts": [p["prop_id"] for p in restricts], "preserves": [p["prop_id"] for p in preserves],
                          "bench": {"restricts": top_r, "preserves": top_p}, "result": code})
        elif restricts:
            code, text = "RESTRICTED", "The operative decision on this date restricted the High Court from entertaining such petitions."
            trace.append({"rule": "R9_SINGLE_LINE", "result": code})
        else:
            code, text = "PRESERVED", "The operative decision on this date holds the High Court's jurisdiction is not restricted, subject to the stated limits."
            trace.append({"rule": "R9_SINGLE_LINE", "result": code})

        flags = []
        if doubted and code in ("RESTRICTED", "CONTESTED"):
            flags.append({"flag": "DOUBTED_BY_COORDINATE_BENCH", "props": doubted})
        if second_hand and code != "ABSTAIN":
            contrary = [p["prop_id"] for p in second_hand if any(p["polarity"] != r["polarity"] for r in restricts)]
            if contrary and restricts:
                flags.append({"flag": "CONTRARY_LARGER_BENCH_KNOWN_ONLY_SECOND_HAND", "props": contrary,
                              "note": "A larger-bench passage pointing the other way is known only through quotation; its source is not held."})
                trace.append({"rule": "R10_SECOND_HAND_CONTRARY", "props": contrary})
        lt = {pid: [{"type": t["type"], "effective": t["effective"], "by": t["by_source"]} for t in ts] for pid, ts in sorted(later.items()) if any(pid == p["prop_id"] for p in operative)}
        if lt:
            flags.append({"flag": "LATER_TREATMENT_KNOWN", "detail": lt,
                          "note": "Recorded after the as_of date. Whether a later declaration that a decision 'does not lay down the correct law' affects acts done in between is a legal question this engine does not answer."})
            trace.append({"rule": "R11_LATER_TREATMENT", "detail": lt})
        held_dates = [self.sources[s].get("decided") for s in st["sources"] if self.sources[s].get("decided") and self.sources[s]["held"]]
        frontier = max(held_dates) if held_dates else None
        if frontier and as_of[:4] > frontier[:4] and int(as_of[:4]) - int(frontier[:4]) >= 2:
            flags.append({"flag": "BEYOND_KNOWLEDGE_FRONTIER", "latest_held_decision": frontier,
                          "note": "The newest held decision on this issue is more than two years older than the date asked about. Later law may exist that this system has not seen."})
            trace.append({"rule": "R12_FRONTIER", "latest_held_decision": frontier})
        return self._finish(sub_issue, as_of, known_as_of, code, text, operative, [p for p, _ in displaced],
                            uncertain + second_hand + open_points, not_authority, trace, st, flags)

    def _finish(self, sub_issue, as_of, known_as_of, code, text, operative, displaced, other, not_authority, trace, st, flags=None) -> dict:
        def show(p):
            return {"prop_id": p["prop_id"], "kind": p["kind"], "source": self.sources[p["source"]]["title"], "bench": self.sources[p["source"]]["bench_strength"],
                    "decided": self.sources[p["source"]].get("decided"), "polarity": p.get("polarity"), "statement": p["statement"],
                    "ratio_status": p.get("ratio_status"), "note": p.get("note"), "evidence": [self.locator(s) for s in p["support"]]}
        body = {"sub_issue": sub_issue, "as_of": as_of, "known_as_of": known_as_of or "latest", "conclusion": code, "summary": text,
                "flags": flags or [], "operative_authority": [show(p) for p in operative], "displaced": [show(p) for p in displaced],
                "second_hand_or_open": [show(p) for p in other],
                "not_authority": [{"reason": why, **show(p)} for p, why in not_authority],
                "withdrawn_history": {k: v for k, v in sorted(st["withdrawn"].items()) if self.props_final[k]["sub_issue"] == sub_issue},
                "gaps": self.gaps if code in ("ABSTAIN", "UNSETTLED", "PRESERVED", "CONTESTED") else [],
                "status": "RESEARCH_CANDIDATE: not legal advice, not legally reviewed", "trace": trace}
        body["answer_sha256"] = hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()
        return body
