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

import datetime
import hashlib
import json
import re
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


POLARITIES = {"RESTRICTS", "PRESERVES", "QUALIFIES", "NEUTRAL", "OPEN"}
OPS = {"INGEST", "CORRECT", "WITHDRAW"}


class ReplayIntegrityError(Exception):
    """The knowledge log cannot be replayed faithfully. The engine refuses to answer rather than guess."""


def canonical(o) -> str:
    return json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha(o) -> str:
    return hashlib.sha256(canonical(o).encode("utf-8")).hexdigest()


def parse_instant(s: str, what: str) -> datetime.datetime:
    """Strict ISO-8601 in UTC: YYYY-MM-DD (taken as the END of that day) or YYYY-MM-DDTHH:MM:SSZ. Anything else is refused.
    Instants are compared as instants, never as strings."""
    if not isinstance(s, str):
        raise ValueError(f"{what}: not a string")
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            d = datetime.date.fromisoformat(s)
            return datetime.datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=datetime.timezone.utc)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", s):
            return datetime.datetime.fromisoformat(s[:-1]).replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        pass
    raise ValueError(f"{what}: {s!r} is not YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ")


def parse_legal_date(s: str) -> str:
    if not isinstance(s, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        raise ValueError(f"as_of: {s!r} is not YYYY-MM-DD")
    datetime.date.fromisoformat(s)
    return s


def chain_of(log: list[dict]) -> list[dict]:
    """Hash chain over the log: each link commits to its entry and to everything before it."""
    out, prev = [], "0" * 64
    for e in log:
        h = sha(e)
        prev = hashlib.sha256((prev + h).encode("ascii")).hexdigest()
        out.append({"seq": e["seq"], "entry_sha256": h, "chain_sha256": prev})
    return out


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
        cf = root / "knowledge_log.chain.json"
        self.sealed = json.loads(cf.read_text(encoding="utf-8")) if cf.exists() else None
        self.verify_log()

    # ---- replay integrity --------------------------------------------------------------------------------
    def verify_log(self) -> None:
        """Fail closed unless the log can be replayed faithfully and matches its seal.

        1 entries are numbered 1, 2, 3 ... with no gap, and their recorded times never go backwards
        2 every operation is known and refers only to things that exist; nothing is corrected or withdrawn before
          it is ingested, or after it is withdrawn; nothing is ingested twice
        3 every correction is reversible: each field it sets has its as-ingested value in the INGEST entry
          (overrides) or in the correction's own `prior`. Without that an earlier state cannot be rebuilt.
        4 replaying the whole log reproduces knowledge.json exactly (the file was not edited behind the log)
        5 where a seal file exists, the hash chain of the log and the hash of the final propositions match it
        """
        def bad(msg):
            raise ReplayIntegrityError(msg)
        last_t, ingested, withdrawn = None, {}, set()
        for i, e in enumerate(self.log, 1):
            if e.get("seq") != i:
                bad(f"log entry {i}: seq is {e.get('seq')!r}; entries must be numbered consecutively from 1")
            try:
                t = parse_instant(e.get("recorded_at"), f"log seq {i} recorded_at")
            except ValueError as x:
                bad(str(x))
            if last_t and t < last_t:
                bad(f"log seq {i}: recorded_at goes backwards")
            last_t = t
            if e.get("op") not in OPS:
                bad(f"log seq {i}: unknown op {e.get('op')!r}")
            if e["op"] == "INGEST":
                for s in e.get("sources", []):
                    if s not in self.sources:
                        bad(f"log seq {i}: unknown source {s}")
                for tr in e.get("treatments", []):
                    if tr not in self.treatments:
                        bad(f"log seq {i}: unknown treatment {tr}")
                for pid in e.get("props", []):
                    if pid not in self.props_final:
                        bad(f"log seq {i}: unknown proposition {pid}")
                    if pid in ingested:
                        bad(f"log seq {i}: {pid} ingested twice")
                    ingested[pid] = set(e.get("overrides", {}).get(pid, {}))
                for pid in e.get("overrides", {}):
                    if pid not in e.get("props", []):
                        bad(f"log seq {i}: override for {pid}, which this entry does not ingest")
            else:
                pid = e.get("prop")
                if pid not in ingested:
                    bad(f"log seq {i}: {e['op']} of {pid!r} before it was ingested")
                if pid in withdrawn:
                    bad(f"log seq {i}: {e['op']} of {pid}, which was already withdrawn")
                if e["op"] == "WITHDRAW":
                    withdrawn.add(pid)
                else:
                    if not e.get("set"):
                        bad(f"log seq {i}: CORRECT sets nothing")
                    for f in e["set"]:
                        if f == "prop_id":
                            bad(f"log seq {i}: a correction cannot change prop_id")
                        if f not in ingested[pid] and f not in e.get("prior", {}):
                            bad(f"log seq {i}: correction of {pid}.{f} is not reversible (no as-ingested value recorded)")
                        ingested[pid].add(f)
        replayed = self.state(None)["props"]
        if set(replayed) != set(self.props_final):
            bad(f"propositions never ingested by the log: {sorted(set(self.props_final) - set(replayed))}")
        for pid, p in replayed.items():
            if canonical(p) != canonical(self.props_final[pid]):
                bad(f"replaying the log does not reproduce knowledge.json for {pid}")
        for tr in self.treatments.values():
            if tr.get("target_prop") not in self.props_final or tr.get("by_source") not in self.sources:
                bad(f"treatment {tr.get('treatment_id')} refers to an unknown proposition or source")
            parse_legal_date(tr["effective"])
        if self.sealed is not None:
            if self.sealed.get("chain") != chain_of(self.log):
                bad("the log does not match its seal (knowledge_log.chain.json): an entry was changed, removed or inserted")
            if self.sealed.get("final_props_sha256") != sha(self.props_final):
                bad("knowledge.json propositions do not match the seal")

    def log_head(self) -> str:
        return chain_of(self.log)[-1]["chain_sha256"] if self.log else "0" * 64

    # ---- system time -------------------------------------------------------------------------------------
    def state(self, known_as_of: str | None) -> dict:
        """Replay the log up to and including known_as_of. Returns the propositions, sources and treatments known then.

        A proposition enters at its as-ingested value: the final value with every later correction undone (overrides
        on the INGEST entry, then `prior` on corrections). Corrections are then applied in order up to known_as_of.
        """
        cutoff = parse_instant(known_as_of, "known_as_of") if known_as_of is not None else None
        prior_of: dict[str, dict] = {}
        for e in reversed(self.log):
            if e["op"] == "CORRECT":
                prior_of.setdefault(e["prop"], {}).update(e.get("prior", {}))
        props, sources, treatments, withdrawn, history = {}, set(), set(), {}, []
        for e in self.log:
            if cutoff and parse_instant(e["recorded_at"], "recorded_at") > cutoff:
                break
            history.append(e["seq"])
            if e["op"] == "INGEST":
                sources.update(e["sources"])
                treatments.update(e.get("treatments", []))
                for pid in e["props"]:
                    p = dict(self.props_final[pid])
                    p.update(prior_of.get(pid, {}))
                    p.update(e.get("overrides", {}).get(pid, {}))
                    props[pid] = {k: v for k, v in p.items() if v is not None or k in self.props_final[pid]}
            elif e["op"] == "CORRECT":
                props[e["prop"]].update(e["set"])
            elif e["op"] == "WITHDRAW":
                withdrawn[e["prop"]] = {"seq": e["seq"], "reason": e["reason"], "replaced_by": e.get("replaced_by")}
        return {"props": props, "sources": sources, "treatments": treatments, "withdrawn": withdrawn, "log_seqs": history}

    # ---- integrity ---------------------------------------------------------------------------------------
    def integrity(self, st: dict) -> list[dict]:
        out = []
        for pid, p in sorted(st["props"].items()):
            if p["kind"] in AUTHORITY_KINDS and p["kind"] != "STATUTE" and p.get("polarity") not in POLARITIES:
                out.append({"code": "UNKNOWN_POLARITY", "prop": pid, "polarity": p.get("polarity")})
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
        as_of = parse_legal_date(as_of)
        st = self.state(known_as_of)
        trace.append({"rule": "R0_REPLAY_LOG", "known_as_of": known_as_of or "latest", "log_seqs": st["log_seqs"], "log_head_sha256": self.log_head()[:16],
                      "sealed": self.sealed is not None})
        if not st["log_seqs"]:
            trace.append({"rule": "R0B_NOTHING_KNOWN_YET", "why": "known_as_of is earlier than the first log entry"})
            return self._finish(sub_issue, as_of, known_as_of, "ABSTAIN", "Nothing had been recorded in this system by that time.", [], [], [], [], trace, st)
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
        elif preserves:
            code, text = "PRESERVED", "The operative decision on this date holds the High Court's jurisdiction is not restricted, subject to the stated limits."
            trace.append({"rule": "R9_SINGLE_LINE", "result": code})
        else:
            # Operative statements of the Court exist, but none restricts and none preserves: they qualify, or are neutral.
            # Before 7 December 2026 this branch fell through to PRESERVED. A conclusion is never the default.
            code, text = "NO_DIRECT_DECISION", "Held decisions of the Court speak to this point on this date, but none decides it either way. What they say is listed; a legal adviser must decide what follows."
            trace.append({"rule": "R9B_NO_DIRECT_DECISION", "props": [p["prop_id"] for p in court_ops], "polarities": sorted({p["polarity"] for p in court_ops})})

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
                "gaps": self.gaps if code in ("ABSTAIN", "UNSETTLED", "PRESERVED", "CONTESTED", "NO_DIRECT_DECISION") else [],
                "status": "RESEARCH_CANDIDATE: not legal advice, not legally reviewed", "trace": trace}
        body["answer_sha256"] = hashlib.sha256(canonical(body).encode("utf-8")).hexdigest()
        return body
