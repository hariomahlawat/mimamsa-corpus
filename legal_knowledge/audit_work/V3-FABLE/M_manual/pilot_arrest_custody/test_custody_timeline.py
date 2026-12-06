"""Boundary and negative tests for custody_timeline.py. Run: python -I test_custody_timeline.py

Independence: every expected date below was worked out by hand from the stated assumption (A1 to A8) and a calendar,
and is written as a literal. No expected value is computed by calling the code under test or its helpers.
These tests show the arithmetic matches its documented assumptions. They do not show the assumptions are right in law.
"""
import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from custody_timeline import timeline, forty_eight_hours_excluding, add_months, TimelineInputError

D = dt.datetime.fromisoformat
S = "2026-03-28T10:00"          # a Saturday


def rows(t, cid):
    return [r for r in t["rows"] if r["candidate"] == cid]


def whens(t, cid):
    return [r["when"][:16] for r in rows(t, cid)]


class A1_FortyEightHours(unittest.TestCase):
    def test_friday_evening_skips_sunday(self):       # Fri 18:00 +6h -> Sat 00:00 (6) ; Sat 24h (30) ; Sun skipped ; Mon 18h -> Mon 18:00
        self.assertEqual(forty_eight_hours_excluding(D("2026-12-04T18:00"), set()), D("2026-12-07T18:00"))

    def test_weekday_no_exclusion(self):
        self.assertEqual(forty_eight_hours_excluding(D("2026-12-07T09:00"), set()), D("2026-12-09T09:00"))

    def test_reported_on_a_sunday_clock_starts_monday_midnight(self):
        self.assertEqual(forty_eight_hours_excluding(D("2026-12-06T10:00"), set()), D("2026-12-09T00:00"))

    def test_one_minute_before_sunday(self):          # Sat 23:59 -> 1 min ; Sun skipped ; Mon 24h ; Tue 23h59m
        self.assertEqual(forty_eight_hours_excluding(D("2026-12-05T23:59"), set()), D("2026-12-08T23:59"))

    def test_listed_holiday_is_skipped(self):         # Mon 09:00: 15h ; Tue holiday ; Wed 24h ; Thu 9h
        self.assertEqual(forty_eight_hours_excluding(D("2026-12-07T09:00"), {dt.date(2026, 12, 8)}), D("2026-12-10T09:00"))

    def test_holiday_then_sunday_back_to_back(self):  # Fri 12:00: 12h ; Sat holiday ; Sun ; Mon 24h ; Tue 12h
        self.assertEqual(forty_eight_hours_excluding(D("2026-12-04T12:00"), {dt.date(2026, 12, 5)}), D("2026-12-08T12:00"))

    def test_exact_midnight_start(self):
        self.assertEqual(forty_eight_hours_excluding(D("2026-12-07T00:00"), set()), D("2026-12-09T00:00"))

    def test_holiday_exclusion_does_not_touch_the_written_account_limit(self):   # A6: plain 48 hours from committal
        t = timeline(D("2026-12-04T18:00"), D("2026-12-04T18:00"), as_of=D("2026-12-20T00:00"))
        self.assertEqual(whens(t, "AC-31"), ["2026-12-04T18:00", "2026-12-06T18:00"])
        self.assertEqual(whens(t, "AC-08"), ["2026-12-07T18:00"])

    def test_clock_runs_from_report_not_from_custody(self):
        t = timeline(D("2026-12-07T09:00"), D("2026-12-08T15:00"), as_of=D("2026-12-20T00:00"))
        self.assertEqual(whens(t, "AC-10"), ["2026-12-10T15:00"])


class A2_EightDayReports(unittest.TestCase):
    def test_first_report_is_at_the_same_clock_time_eight_days_on(self):
        t = timeline(D(S), D(S), as_of=D("2026-04-06T00:00"))
        self.assertEqual(whens(t, "AC-16"), ["2026-04-05T10:00"])

    def test_sequence_and_count_over_a_long_period(self):
        t = timeline(D(S), D(S), as_of=D("2026-07-25T00:00"))
        self.assertEqual(whens(t, "AC-16"), ["2026-04-05T10:00", "2026-04-13T10:00", "2026-04-21T10:00", "2026-04-29T10:00", "2026-05-07T10:00",
                                              "2026-05-15T10:00", "2026-05-23T10:00", "2026-05-31T10:00", "2026-06-08T10:00", "2026-06-16T10:00",
                                              "2026-06-24T10:00", "2026-07-02T10:00", "2026-07-10T10:00", "2026-07-18T10:00"])

    def test_release_exactly_at_eight_days_means_no_report(self):       # custody was not 'longer than' eight days
        t = timeline(D(S), D(S), released=D("2026-04-05T10:00"), as_of=D("2026-05-01T00:00"))
        self.assertEqual(whens(t, "AC-16"), [])

    def test_release_one_minute_after_eight_days_means_one_report(self):
        t = timeline(D(S), D(S), released=D("2026-04-05T10:01"), as_of=D("2026-05-01T00:00"))
        self.assertEqual(whens(t, "AC-16"), ["2026-04-05T10:00"])

    def test_court_martial_ordered_exactly_at_a_due_time_stops_that_report(self):
        t = timeline(D(S), D(S), cm_ordered=D("2026-04-13T10:00"), as_of=D("2026-05-01T00:00"))
        self.assertEqual(whens(t, "AC-16"), ["2026-04-05T10:00"])

    def test_section_80_award_stops_reports(self):
        t = timeline(D(S), D(S), s80_award=D("2026-04-10T09:00"), as_of=D("2026-05-01T00:00"))
        self.assertEqual(whens(t, "AC-16"), ["2026-04-05T10:00"])

    def test_no_report_shown_beyond_the_horizon(self):
        t = timeline(D(S), D(S), as_of=D("2026-04-05T10:00"))
        self.assertEqual(whens(t, "AC-16"), [])


class A4_A5_FortyEighthDay(unittest.TestCase):
    def test_copy_goes_with_reports_on_or_after_day_48_only(self):      # day 1 = 28 Mar ; day 48 = 14 May ; reports 7 May (day 41), 15 May (day 49)
        t = timeline(D(S), D(S), as_of=D("2026-05-24T00:00"))
        self.assertEqual(whens(t, "AC-19"), ["2026-05-15T10:00", "2026-05-23T10:00"])

    def test_report_due_on_the_48th_day_itself_carries_a_copy(self):    # start 27 Mar 10:00: reports 4,12,20,28 Apr, 6 May, 14 May ; day 48 = 13 May
        t = timeline(D("2026-03-27T10:00"), D("2026-03-27T10:00"), as_of=D("2026-05-15T00:00"))
        self.assertEqual(whens(t, "AC-19"), ["2026-05-14T10:00"])
        t = timeline(D("2026-03-31T10:00"), D("2026-03-31T10:00"), as_of=D("2026-05-20T00:00"))   # reports 8,16,24 Apr, 2,10,18 May ; day 48 = 17 May
        self.assertEqual(whens(t, "AC-19"), ["2026-05-18T10:00"])
        t = timeline(D("2026-03-30T23:00"), D("2026-03-30T23:00"), as_of=D("2026-05-20T00:00"))   # reports ... 9 May 23:00, 17 May 23:00 ; day 48 = 16 May
        self.assertEqual(whens(t, "AC-19"), ["2026-05-17T23:00"])

    def test_application_right_arises_after_48_full_days(self):         # 28 Mar 10:00 + 48 days = 15 May 10:00
        t = timeline(D(S), D(S), as_of=D("2026-05-24T00:00"))
        self.assertEqual(whens(t, "AC-32"), ["2026-05-15T10:00"])
        t = timeline(D(S), D(S), released=D("2026-05-15T10:00"), as_of=D("2026-05-24T00:00"))
        self.assertEqual(whens(t, "AC-32"), [])

    def test_application_right_not_shown_once_the_court_has_assembled(self):
        t = timeline(D(S), D(S), cm_ordered=D("2026-05-01T00:00"), cm_assembled=D("2026-05-10T00:00"), as_of=D("2026-05-24T00:00"))
        self.assertEqual(whens(t, "AC-32"), [])
        t = timeline(D(S), D(S), cm_ordered=D("2026-05-01T00:00"), as_of=D("2026-05-24T00:00"))   # ordered but not assembled: still not brought to trial
        self.assertEqual(whens(t, "AC-32"), ["2026-05-15T10:00"])


class A3_Months(unittest.TestCase):
    def test_two_and_three_months(self):
        t = timeline(D(S), D(S), as_of=D("2026-07-25T00:00"))
        self.assertEqual(whens(t, "AC-20"), ["2026-05-28T10:00"]); self.assertEqual(whens(t, "AC-21"), ["2026-06-28T10:00"])

    def test_month_end_clipping(self):                # 31 Dec + 2 months: February 2027 has 28 days ; + 3 months = 31 March
        self.assertEqual(add_months(D("2026-12-31T08:00"), 2), D("2027-02-28T08:00"))
        self.assertEqual(add_months(D("2026-12-31T08:00"), 3), D("2027-03-31T08:00"))
        self.assertEqual(add_months(D("2027-11-30T08:00"), 3), D("2028-02-29T08:00"))   # 2028 is a leap year
        self.assertEqual(add_months(D("2026-11-30T08:00"), 2), D("2027-01-30T08:00"))   # across a year end

    def test_order_before_two_months_removes_both_sanctions(self):
        t = timeline(D(S), D(S), cm_ordered=D("2026-04-20T00:00"), as_of=D("2026-07-25T00:00"))
        self.assertEqual(whens(t, "AC-20") + whens(t, "AC-21"), [])

    def test_order_between_two_and_three_months_leaves_the_two_month_row(self):
        t = timeline(D(S), D(S), cm_ordered=D("2026-06-10T00:00"), as_of=D("2026-07-25T00:00"))
        self.assertEqual(whens(t, "AC-20"), ["2026-05-28T10:00"]); self.assertEqual(whens(t, "AC-21"), [])

    def test_order_exactly_at_two_months_removes_the_row(self):
        t = timeline(D(S), D(S), cm_ordered=D("2026-05-28T10:00"), as_of=D("2026-07-25T00:00"))
        self.assertEqual(whens(t, "AC-20"), [])

    def test_release_before_three_months(self):
        t = timeline(D(S), D(S), released=D("2026-06-20T00:00"), as_of=D("2026-07-25T00:00"))
        self.assertEqual(whens(t, "AC-21"), [])


class ActiveServiceAndStops(unittest.TestCase):
    def test_active_service_keeps_48_hour_duties_and_drops_the_rest(self):
        t = timeline(D(S), D(S), on_active_service=True, as_of=D("2026-07-25T00:00"))
        for cid in ("AC-16", "AC-19", "AC-20", "AC-21", "AC-32"):
            self.assertEqual(rows(t, cid), [], cid)
        self.assertEqual(len(rows(t, "AC-08")), 1); self.assertEqual(len(rows(t, "AC-10")), 1); self.assertEqual(len(rows(t, "AC-17")), 1)

    def test_release_before_the_48_hour_limit_means_no_report_duty(self):
        t = timeline(D("2026-12-07T09:00"), D("2026-12-07T09:00"), released=D("2026-12-08T09:00"), as_of=D("2026-12-20T00:00"))
        self.assertEqual(rows(t, "AC-10") + rows(t, "AC-08"), [])

    def test_release_exactly_at_the_48_hour_limit(self):
        t = timeline(D("2026-12-07T09:00"), D("2026-12-07T09:00"), released=D("2026-12-09T09:00"), as_of=D("2026-12-20T00:00"))
        self.assertEqual(rows(t, "AC-10"), [])

    def test_act_rule_difference_is_flagged_not_resolved(self):
        t = timeline(D(S), D(S), cm_ordered=D("2026-04-20T00:00"), as_of=D("2026-07-25T00:00"))
        r = rows(t, "AC-44")
        self.assertEqual(len(r), 1); self.assertEqual(r[0]["flag"], "ACT_AND_RULES_DIFFER"); self.assertEqual(r[0]["review_item"], "OQ-AC-11")

    def test_no_row_is_a_must_without_statute_or_rule_basis(self):
        for kw in ({}, {"on_active_service": True}, {"cm_ordered": D("2026-04-20T00:00")}):
            for r in timeline(D(S), D(S), as_of=D("2026-07-25T00:00"), **kw)["rows"]:
                if r["modality"] in ("MUST", "MUST_NOT"):
                    self.assertIn(r["basis"], ("STATUTE", "RULE"), r)

    def test_written_account_row_is_not_labelled_a_must(self):          # section 50(b) creates an offence; revision 3 of the candidates
        t = timeline(D(S), D(S), as_of=D("2026-04-06T00:00"))
        self.assertTrue(all(r["modality"] == "CONSEQUENCE" for r in rows(t, "AC-31")))

    def test_default_horizon_is_declared(self):
        t = timeline(D(S), D(S))
        self.assertTrue(t["horizon"]["defaulted"]); self.assertEqual(t["horizon"]["until"][:10], "2026-07-26")
        self.assertFalse(timeline(D(S), D(S), as_of=D("2026-04-06T00:00"))["horizon"]["defaulted"])

    def test_same_inputs_same_output(self):
        a = timeline(D(S), D(S), holidays=[dt.date(2026, 3, 30)], as_of=D("2026-07-25T00:00"))
        b = timeline(D(S), D(S), holidays=[dt.date(2026, 3, 30)], as_of=D("2026-07-25T00:00"))
        self.assertEqual(a, b)


class Negative(unittest.TestCase):
    def bad(self, code, *a, **kw):
        with self.assertRaises(TimelineInputError) as cm:
            timeline(*a, **kw)
        self.assertEqual(cm.exception.code, code)

    def test_report_before_custody(self):
        self.bad("REPORT_BEFORE_CUSTODY", D(S), D("2026-03-28T09:59"))

    def test_release_not_after_start(self):
        self.bad("RELEASED_NOT_AFTER_CUSTODY_START", D(S), D(S), released=D(S))
        self.bad("RELEASED_NOT_AFTER_CUSTODY_START", D(S), D(S), released=D("2026-03-27T10:00"))

    def test_as_of_not_after_start(self):
        self.bad("AS_OF_NOT_AFTER_CUSTODY_START", D(S), D(S), as_of=D("2026-03-01T00:00"))

    def test_horizon_too_long(self):
        self.bad("HORIZON_TOO_LONG", D(S), D(S), as_of=D("2029-03-28T10:00"))

    def test_assembled_before_ordered(self):
        self.bad("ASSEMBLED_BEFORE_ORDERED", D(S), D(S), cm_ordered=D("2026-05-01T00:00"), cm_assembled=D("2026-04-30T00:00"))

    def test_assembled_without_order(self):
        self.bad("ASSEMBLED_WITHOUT_ORDER", D(S), D(S), cm_assembled=D("2026-04-30T00:00"))

    def test_both_summary_award_and_court_martial(self):
        self.bad("CONTRADICTORY_DISPOSAL", D(S), D(S), cm_ordered=D("2026-05-01T00:00"), s80_award=D("2026-04-20T00:00"))

    def test_events_after_release(self):
        self.bad("EVENT_AFTER_RELEASE", D(S), D(S), released=D("2026-04-10T00:00"), cm_ordered=D("2026-04-20T00:00"))
        self.bad("REPORT_AFTER_RELEASE", D(S), D("2026-04-11T00:00"), released=D("2026-04-10T00:00"))

    def test_mixed_timezones(self):
        self.bad("MIXED_TIMEZONES", D(S), D("2026-03-28T10:00+05:30"))

    def test_wrong_types(self):
        self.bad("BAD_TYPE", "2026-03-28", D(S))
        self.bad("BAD_HOLIDAY", D(S), D(S), holidays=["2026-03-29"])
        self.bad("BAD_HOLIDAY", D(S), D(S), holidays=[D("2026-03-29T00:00")])
        self.bad("MISSING_INPUT", D(S), None)

    def test_court_martial_ordered_before_custody_gives_no_rule_27_rows_and_a_warning(self):
        t = timeline(D(S), D(S), cm_ordered=D("2026-03-20T00:00"), as_of=D("2026-07-25T00:00"))
        self.assertEqual(rows(t, "AC-16") + rows(t, "AC-20") + rows(t, "AC-21"), [])
        self.assertTrue(any(w.startswith("COURT_MARTIAL_ORDERED_BEFORE_CUSTODY") for w in t["warnings"]))


if __name__ == "__main__":
    unittest.main()
