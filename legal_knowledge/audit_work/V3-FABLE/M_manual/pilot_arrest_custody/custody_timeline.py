"""Deterministic custody timeline: dates in, dated duties out. RESEARCH DEMONSTRATOR, not legal advice.

Revision 2 (7 December 2026). Each output row names the candidate it rests on (candidates.json), that candidate's
modality, basis and verdict, the counting assumption used, and any open review item. Nothing here is legally reviewed.

COUNTING ASSUMPTIONS. Each is an unresolved legal question (review item OQ-AC-12). The arithmetic below implements each
one exactly as written here; test_custody_timeline.py checks that against dates worked out by hand.

  A1  Section 102(1), forty-eight hours: the clock starts when the committal is reported to the commanding officer and
      does not run during any calendar day that is a Sunday or a listed public holiday (s.102(3): such days "shall be
      excluded"). Part-days on other days count by the hour.
  A2  Section 103 / rule 27(1), "longer than eight days": the first report falls due at the instant custody has lasted
      8 x 24 hours from its start, and again every 8 x 24 hours. A report is due at an instant only if custody is still
      running at that instant and no stopping event has occurred at or before it.
  A3  Rule 27(3), "two months" and "three months": calendar months from the instant custody began; a day-of-month that
      does not exist in the target month becomes that month's last day.
  A4  Rule 27(2), "forty-eighth day of such custody": the calendar day custody began is day 1, so the 48th day is the
      start date plus 47 days. A copy goes with every report whose due date is on or after that day.
  A5  Rule 33(6), "longer than forty-eight days": the instant custody has lasted 48 x 24 hours.
  A6  Section 50(b), written account "in any case within forty-eight hours" of committal: 48 clock hours from the start
      of custody, with no exclusion of Sundays or holidays (the exclusion in s.102(3) is limited to s.102(1)).
  A7  Active-service status is taken as constant for the whole period. A change of status during custody is not modelled.
  A8  The Act (s.103) ends the eight-day reports when a court-martial "is assembled"; the Rules (r.27(1)) when one "is
      ordered to assemble". This tool stops the rule 27(1) reports at the order and prints a flagged row for the Act
      (review item OQ-AC-11). It does not choose between them.

INPUT VALIDATION. Contradictory or impossible inputs raise TimelineInputError with a code; nothing is computed.
A horizon is always stated in the output. If none is given, 120 days is used and the output says so.
"""
from __future__ import annotations

import argparse, calendar, datetime as dt, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_HORIZON_DAYS = 120
MAX_HORIZON_DAYS = 730
H48 = dt.timedelta(hours=48)
D8 = dt.timedelta(days=8)


class TimelineInputError(ValueError):
    def __init__(self, code: str, msg: str):
        super().__init__(f"{code}: {msg}")
        self.code = code


def add_months(d: dt.datetime, n: int) -> dt.datetime:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year; m += 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def forty_eight_hours_excluding(start: dt.datetime, holidays: set[dt.date]) -> dt.datetime:
    """A1: advance 48 hours of clock time, not counting any time on a Sunday or a listed holiday."""
    remaining, t = H48, start
    while remaining > dt.timedelta(0):
        day_end = dt.datetime.combine(t.date() + dt.timedelta(days=1), dt.time(0), tzinfo=t.tzinfo)
        if t.weekday() == 6 or t.date() in holidays:
            t = day_end
            continue
        step = min(remaining, day_end - t)
        t += step; remaining -= step
    return t


def _validate(custody_start, reported_to_co, holidays, cm_ordered, cm_assembled, s80_award, released, as_of):
    named = {"custody_start": custody_start, "reported_to_co": reported_to_co, "cm_ordered": cm_ordered, "cm_assembled": cm_assembled,
             "s80_award": s80_award, "released": released, "as_of": as_of}
    for k, v in named.items():
        if v is not None and (not isinstance(v, dt.datetime)):
            raise TimelineInputError("BAD_TYPE", f"{k} must be a datetime")
    if custody_start is None or reported_to_co is None:
        raise TimelineInputError("MISSING_INPUT", "custody_start and reported_to_co are required")
    aware = {k: v.tzinfo is not None for k, v in named.items() if v is not None}
    if len(set(aware.values())) > 1:
        raise TimelineInputError("MIXED_TIMEZONES", f"all times must be naive or all timezone-aware: {aware}")
    for h in holidays:
        if not isinstance(h, dt.date) or isinstance(h, dt.datetime):
            raise TimelineInputError("BAD_HOLIDAY", "holidays must be dates")
    if reported_to_co < custody_start:
        raise TimelineInputError("REPORT_BEFORE_CUSTODY", "the committal cannot be reported before custody began")
    for k in ("released", "as_of", "s80_award", "cm_assembled"):
        v = named[k]
        if v is not None and v <= custody_start:
            raise TimelineInputError(k.upper() + "_NOT_AFTER_CUSTODY_START", f"{k} must be after custody began")
    if cm_assembled is not None and cm_ordered is None:
        raise TimelineInputError("ASSEMBLED_WITHOUT_ORDER", "a court-martial cannot assemble without having been ordered")
    if cm_assembled is not None and cm_assembled < cm_ordered:
        raise TimelineInputError("ASSEMBLED_BEFORE_ORDERED", "a court-martial cannot assemble before it is ordered")
    if s80_award is not None and cm_ordered is not None:
        raise TimelineInputError("CONTRADICTORY_DISPOSAL", "give either a section 80 award or a court-martial order for the same custody, not both")
    if released is not None:
        for k in ("s80_award", "cm_ordered", "cm_assembled"):
            if named[k] is not None and named[k] > released:
                raise TimelineInputError("EVENT_AFTER_RELEASE", f"{k} is after release; this tool models one unbroken period of custody")
        if reported_to_co > released:
            raise TimelineInputError("REPORT_AFTER_RELEASE", "the committal was reported after release")
    if as_of is not None and (as_of - custody_start).days > MAX_HORIZON_DAYS:
        raise TimelineInputError("HORIZON_TOO_LONG", f"as_of is more than {MAX_HORIZON_DAYS} days after custody began")


def timeline(custody_start, reported_to_co, on_active_service=False, holidays=(), cm_ordered=None, s80_award=None, released=None,
             as_of=None, cm_assembled=None, candidates_path=None) -> dict:
    holidays = set(holidays)
    _validate(custody_start, reported_to_co, holidays, cm_ordered, cm_assembled, s80_award, released, as_of)
    C = {c["id"]: c for c in json.load(open(candidates_path or os.path.join(HERE, "candidates.json"), encoding="utf-8"))["candidates"]}
    warnings = []
    horizon_defaulted = as_of is None
    horizon = as_of or (custody_start + dt.timedelta(days=DEFAULT_HORIZON_DAYS))
    end = min(horizon, released) if released else horizon           # custody is running on [custody_start, end)
    if cm_ordered is not None and cm_ordered < custody_start:
        warnings.append("COURT_MARTIAL_ORDERED_BEFORE_CUSTODY: rule 27(1) and (3) presuppose that none has been ordered; no rule 27 row is produced")
    if not on_active_service and any(h < custody_start.date() or h > end.date() for h in holidays):
        warnings.append("HOLIDAYS_OUTSIDE_PERIOD: some listed holidays fall outside the period and have no effect")
    rows = []

    def add(when, what, cid, assumption=None, review_item=None, flag=None):
        c = C[cid]
        rows.append({"when": when.isoformat() if when else None, "what": what, "candidate": cid, "modality": c["modality"], "basis": c["modality_basis"],
                     "verdict": c["verdict"], "assumption": assumption, "review_item": review_item or c.get("review_item"), "flag": flag})

    running = lambda t: t < end                                     # custody still running at instant t

    add(custody_start, "On committal: a signed written account of the offence charged goes to the person receiving the prisoner (section 50(b))", "AC-31")
    if running(custody_start + H48) or (released is None and custody_start + H48 <= horizon):
        add(custody_start + H48, "Outer limit for that written account; failure without reasonable cause is an offence", "AC-31", "A6")
    limit = forty_eight_hours_excluding(reported_to_co, holidays)
    if running(limit):
        add(limit, "Charge to have been investigated by now, unless impracticable having regard to the public service (section 102(1))", "AC-08", "A1", "OQ-AC-3")
        add(limit, "Still in custody: report the case and the reason to the officer who would convene a general or district court-martial (section 102(2))", "AC-10", "A1")

    rule_stops = [d for d in (cm_ordered, s80_award) if d is not None]
    rule_stop = min(rule_stops) if rule_stops else None
    if on_active_service:
        add(None, "On active service: the eight-day reports and the two and three month sanctions do not apply. The forty-eight hour duties above still do", "AC-17", "A7")
    else:
        n, t = 1, custody_start + D8
        d48 = custody_start.date() + dt.timedelta(days=47)
        while running(t) and not (rule_stop is not None and rule_stop <= t):
            add(t, f"Eight-day delay report no. {n}, in the form in Appendix III, to the officer empowered to convene a general or district court-martial (rule 27(1))", "AC-16", "A2")
            if t.date() >= d48:
                add(t, "Copy of this report direct to the Deputy Judge Advocate General of the command (rule 27(2))", "AC-19", "A4")
            n += 1; t += D8
        if cm_ordered is not None and cm_ordered >= custody_start and running(cm_ordered):
            add(cm_ordered, "Court-martial ordered to assemble: rule 27(1) reports stop here. Section 103 speaks of the court being 'assembled'; whether reports under the Act continue until then is unresolved",
                "AC-44", "A8", "OQ-AC-11", flag="ACT_AND_RULES_DIFFER")
        t48 = custody_start + dt.timedelta(days=48)
        if running(t48) and not (cm_assembled is not None and cm_assembled <= t48):
            add(t48, "Accused may now apply to the Deputy or Assistant Judge Advocate General: under arrest longer than forty-eight days without being brought to trial (rule 33(6))", "AC-32", "A5")
        if not (cm_ordered is not None and cm_ordered < custody_start):
            for months, cid, text in ((2, "AC-20", "Custody beyond this point requires the sanction of the Chief of the Army Staff or an officer authorised by him (rule 27(3)(i))"),
                                      (3, "AC-21", "Custody beyond this point requires the approval of the Central Government (rule 27(3)(ii))")):
                t = add_months(custody_start, months)
                if running(t) and not (cm_ordered is not None and cm_ordered <= t):
                    add(t, text, cid, "A3", "OQ-AC-5" if months == 2 else None)
    if released is not None and released <= horizon:
        rows.append({"when": released.isoformat(), "what": "Released: duties that depend on continuing custody end here", "candidate": None, "modality": None,
                     "basis": "INPUT", "verdict": None, "assumption": None, "review_item": None, "flag": None})
    rows.sort(key=lambda r: (r["when"] is None, r["when"] or ""))
    return {"status": "RESEARCH DEMONSTRATOR. Not legal advice. Every row is an unreviewed candidate.",
            "inputs": {"custody_start": custody_start.isoformat(), "reported_to_co": reported_to_co.isoformat(), "on_active_service": on_active_service,
                       "holidays": sorted(h.isoformat() for h in holidays), "cm_ordered": cm_ordered and cm_ordered.isoformat(),
                       "cm_assembled": cm_assembled and cm_assembled.isoformat(), "s80_award": s80_award and s80_award.isoformat(),
                       "released": released and released.isoformat()},
            "horizon": {"until": horizon.isoformat(), "defaulted": horizon_defaulted,
                        "note": "Duties falling after the horizon are not shown." + (" No as_of was given; 120 days was assumed." if horizon_defaulted else "")},
            "warnings": warnings, "rows": rows}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--custody-start", required=True); ap.add_argument("--reported"); ap.add_argument("--as-of")
    ap.add_argument("--active-service", action="store_true"); ap.add_argument("--cm-ordered"); ap.add_argument("--cm-assembled")
    ap.add_argument("--s80-award"); ap.add_argument("--released"); ap.add_argument("--holiday", action="append", default=[])
    a = ap.parse_args()
    D = lambda s: dt.datetime.fromisoformat(s) if s else None
    try:
        out = timeline(D(a.custody_start), D(a.reported or a.custody_start), a.active_service, [dt.date.fromisoformat(h) for h in a.holiday],
                       D(a.cm_ordered), D(a.s80_award), D(a.released), D(a.as_of), D(a.cm_assembled))
    except TimelineInputError as e:
        print("INPUT REJECTED:", e); sys.exit(2)
    print(out["status"]); print("Horizon:", out["horizon"]["until"], out["horizon"]["note"])
    for w in out["warnings"]:
        print("WARNING:", w)
    for r in out["rows"]:
        tag = f"[{r['modality'] or '-':11s} {r['basis']:8s}]"
        tail = "; ".join(x for x in (r["candidate"], r["verdict"], r["assumption"] and "assumption " + r["assumption"], r["review_item"] and "review " + str(r["review_item"]), r["flag"]) if x)
        print(f"{(r['when'] or '-')[:16]:17s} {tag} {r['what']}  ({tail})")
