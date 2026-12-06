"""Deterministic custody timeline: dates in, duties out. RESEARCH DEMONSTRATOR, not legal advice.

Each output line carries the candidate it rests on (candidates.json), that candidate's basis and verdict, and whether the
computation itself embeds an unresolved assumption. Nothing here is legally reviewed.

Assumptions built into the arithmetic (each is an open question for a legal adviser):
  A1  The 48 hours of s.102(1) run from the time the committal is reported to the commanding officer, and whole calendar
      days that are Sundays or listed public holidays are skipped (s.102(3) says they 'shall be excluded'; how part-days
      are treated is not stated).
  A2  'Longer than eight days' in s.103 / r.27(1): the first report falls due once eight full days have passed from the
      start of custody, and then every eight days.
  A3  'Two months' and 'three months' in r.27(3) are calendar months from the start of custody.
  A4  The '48th day' of r.27(2) counts the first day of custody as day 1.
"""
import argparse, calendar, datetime as dt, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year; m += 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def forty_eight_hours(start, holidays):
    """Advance 48 hours, skipping whole Sundays and listed holidays (assumption A1)."""
    remaining = dt.timedelta(hours=48)
    t = start
    while remaining > dt.timedelta(0):
        day_end = dt.datetime.combine(t.date() + dt.timedelta(days=1), dt.time(0))
        if t.weekday() == 6 or t.date() in holidays:
            t = day_end
            continue
        step = min(remaining, day_end - t)
        t += step; remaining -= step
    return t


def timeline(custody_start, reported_to_co, on_active_service=False, holidays=(), cm_ordered=None, s80_award=None, released=None, as_of=None):
    C = {c["id"]: c for c in json.load(open(os.path.join(HERE, "candidates.json"), encoding="utf-8"))["candidates"]}
    holidays = set(holidays)
    end = min([d for d in (released, as_of) if d] or [custody_start + dt.timedelta(days=120)])
    out = []

    def add(when, what, cid, assumption=None, note=None):
        c = C[cid]
        out.append({"when": when.isoformat(), "what": what, "candidate": cid, "modality": c["modality"], "basis": c["modality_basis"],
                    "verdict": c["verdict"], "assumption": assumption, "note": note})

    add(reported_to_co, "Written account of the offence charged due from the person who ordered custody: at committal, and in any case within 48 hours", "AC-31")
    limit = forty_eight_hours(reported_to_co, holidays)
    add(limit, "Charge to have been investigated by now, unless impracticable having regard to the public service", "AC-08", "A1",
        "Whether beginning the investigation is enough is the manual's reading only (AC-09).")
    add(limit, "If still in custody without investigation: report the case and the reason to the officer who would convene a general or district court-martial", "AC-10", "A1")
    stop_reports = min([d for d in (cm_ordered, s80_award, released) if d] or [end])
    if on_active_service:
        out.append({"when": None, "what": "Eight-day reports and the two and three month sanctions are not required: accused on active service", "candidate": "AC-17",
                    "modality": C["AC-17"]["modality"], "basis": C["AC-17"]["modality_basis"], "verdict": C["AC-17"]["verdict"], "assumption": None, "note": None})
    else:
        n = 1
        d = custody_start.date() + dt.timedelta(days=8)
        while d <= stop_reports.date() and d <= end.date():
            add(dt.datetime.combine(d, dt.time(0)), f"Eight-day delay report no. {n} in the form in Appendix III", "AC-16", "A2")
            day_no = (d - custody_start.date()).days + 1
            if day_no >= 48:
                add(dt.datetime.combine(d, dt.time(0)), "Copy of this report direct to the Deputy Judge Advocate General of the command", "AC-19", "A4")
            n += 1; d += dt.timedelta(days=8)
        d48 = custody_start.date() + dt.timedelta(days=48)
        if d48 <= end.date() and not (cm_ordered and cm_ordered.date() <= d48):
            add(dt.datetime.combine(d48, dt.time(0)), "Accused may now apply to the Deputy or Assistant Judge Advocate General (under arrest longer than 48 days without trial)", "AC-32", "A4")
        two, three = add_months(custody_start, 2), add_months(custody_start, 3)
        if not (cm_ordered and cm_ordered <= two) and two <= end:
            add(two, "Custody beyond this point needs prior sanction of the Chief of the Army Staff or the authorised officer; none if a court-martial has been ordered to assemble", "AC-20", "A3",
                "Who is authorised: sources differ on the instrument (AC-22).")
        if not (cm_ordered and cm_ordered <= three) and three <= end:
            add(three, "Custody beyond this point needs approval of the Central Government; without it the further custody is illegal detention", "AC-21", "A3",
                "Held by the Supreme Court (AC-25). The trial is not thereby invalid, but compensation may follow (AC-27, AC-28).")
    out.sort(key=lambda r: (r["when"] is None, r["when"] or ""))
    return out


def _tests():
    D = lambda s: dt.datetime.fromisoformat(s)
    # Friday 18:00 report; Sunday skipped -> limit Monday 18:00
    assert forty_eight_hours(D("2026-12-04T18:00"), set()) == D("2026-12-07T18:00")
    # Monday 09:00, no holiday -> Wednesday 09:00
    assert forty_eight_hours(D("2026-12-07T09:00"), set()) == D("2026-12-09T09:00")
    # A listed holiday on Tuesday is skipped
    assert forty_eight_hours(D("2026-12-07T09:00"), {dt.date(2026, 12, 8)}) == D("2026-12-10T09:00")
    t = timeline(D("2026-03-28T10:00"), D("2026-03-28T10:00"), as_of=D("2026-07-25T00:00"))
    assert sum(1 for r in t if r["candidate"] == "AC-16") == 14
    assert any(r["candidate"] == "AC-21" and r["when"].startswith("2026-06-28") for r in t)
    assert any(r["candidate"] == "AC-19" for r in t)
    t = timeline(D("2026-03-28T10:00"), D("2026-03-28T10:00"), on_active_service=True, as_of=D("2026-07-25T00:00"))
    assert not any(r["candidate"] in ("AC-16", "AC-20", "AC-21") for r in t)
    t = timeline(D("2026-03-28T10:00"), D("2026-03-28T10:00"), cm_ordered=D("2026-04-20T00:00"), as_of=D("2026-07-25T00:00"))
    assert sum(1 for r in t if r["candidate"] == "AC-16") == 2 and not any(r["candidate"] in ("AC-20", "AC-21") for r in t)
    for r in t:
        assert not (r["modality"] in ("MUST", "MUST_NOT") and r["basis"] not in ("STATUTE", "RULE"))
    print("7 tests passed")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--custody-start"); ap.add_argument("--reported"); ap.add_argument("--as-of")
    ap.add_argument("--active-service", action="store_true"); ap.add_argument("--cm-ordered"); ap.add_argument("--holiday", action="append", default=[])
    a = ap.parse_args()
    if a.test:
        _tests(); sys.exit(0)
    D = dt.datetime.fromisoformat
    rows = timeline(D(a.custody_start), D(a.reported or a.custody_start), a.active_service, [dt.date.fromisoformat(h) for h in a.holiday],
                    D(a.cm_ordered) if a.cm_ordered else None, as_of=D(a.as_of) if a.as_of else None)
    print("RESEARCH DEMONSTRATOR. Not legal advice. Every line is an unreviewed candidate.")
    for r in rows:
        print(f"{(r['when'] or '-')[:16]:17s} [{r['modality']:5s} {r['basis']:8s}] {r['what']}  ({r['candidate']}; {r['verdict']}" + (f"; assumption {r['assumption']}" if r["assumption"] else "") + ")")
        if r["note"]:
            print(" " * 18 + "note: " + r["note"])
