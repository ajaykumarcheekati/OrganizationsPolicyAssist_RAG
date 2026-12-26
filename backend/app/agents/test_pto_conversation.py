import unittest
from datetime import date

from app.agents.guardrails import calculate_notice_period
from app.agents.pto_conversation import (
    format_notice_assessment, resolve_start_date, update_pto_plan,
)


TODAY = date(2026, 12, 26)
MONDAY = "2026-12-28"


def turn(previous=None, *, intent="PTO_PLANNING", action="update",
         days=None, expression=None, question="", today=TODAY):
    return update_pto_plan(
        previous, intent=intent, action=action, requested_days=days,
        date_expression=expression, question=question, today=today,
    )


class TestPTOConversation(unittest.TestCase):
    def test_coming_monday_is_not_seven_days_later(self):
        self.assertEqual(resolve_start_date("coming Monday", TODAY), (MONDAY, None))

    def test_explicit_dates(self):
        for expression in ("2027-01-08", "January 8, 2027", "8 January 2027"):
            with self.subTest(expression=expression):
                self.assertEqual(resolve_start_date(expression, TODAY), ("2027-01-08", None))

    def test_ambiguous_week(self):
        value, issue = resolve_start_date("next week", TODAY)
        self.assertIsNone(value)
        self.assertIsNotNone(issue)

    def test_invalid_and_past_dates(self):
        for expression in ("2026-12-25", "2027-02-30", "February 31, 2027"):
            with self.subTest(expression=expression):
                value, issue = resolve_start_date(expression, TODAY)
                self.assertIsNone(value)
                self.assertIsNotNone(issue)

    def test_weekday_convention_and_today_tomorrow(self):
        monday = date(2026, 12, 28)
        self.assertEqual(resolve_start_date("next Monday", monday), ("2027-01-04", None))
        self.assertEqual(resolve_start_date("today", TODAY), ("2026-12-26", None))
        self.assertEqual(resolve_start_date("tomorrow", TODAY), ("2026-12-27", None))
        self.assertEqual(resolve_start_date("in 2 weeks", TODAY), ("2027-01-09", None))

    def test_partial_update_and_postponement(self):
        plan = turn(action="new", intent="PTO_BALANCE_PROJECTION", days=5)
        plan = turn(plan, expression="coming Monday", question="Can I take them from coming Monday onwards?")
        self.assertEqual(plan["start_date"], MONDAY)
        self.assertEqual(plan["requested_days"], 5)
        plan = turn(plan, days=3, question="What if I take only 3 days?")
        self.assertEqual(plan["start_date"], MONDAY)
        self.assertEqual(plan["requested_days"], 3)
        plan = turn(plan, intent="PTO_BALANCE_PROJECTION", question="What would be my remaining balance?")
        self.assertEqual(plan["start_date"], MONDAY)
        plan = turn(plan, expression="postpone it by one week", question="What if I postpone it by one week?")
        self.assertEqual(plan["start_date"], "2027-01-04")
        self.assertEqual(plan["requested_days"], 3)

    def test_slotless_projection_preserves_draft_even_if_action_is_misclassified(self):
        prior = {"requested_days": 3, "start_date": MONDAY, "date_issue": None}
        for action in ("none", "new", "update"):
            with self.subTest(action=action):
                plan = turn(prior, intent="PTO_BALANCE_PROJECTION", action=action,
                            question="What would be my remaining balance?")
                self.assertEqual(plan, prior)

    def test_postponement_preserves_draft_after_read_only_projection(self):
        prior = {"requested_days": 3, "start_date": MONDAY, "date_issue": None}
        plan = turn(prior, intent="PTO_BALANCE_PROJECTION", action="none",
                    question="What would be my remaining balance?")
        plan = turn(plan, action="new", expression="postpone it by one week",
                    question="What if I postpone it by one week?")
        self.assertEqual(plan["requested_days"], 3)
        self.assertEqual(plan["start_date"], "2027-01-04")

    def test_ambiguous_change_does_not_reuse_old_date(self):
        plan = turn({"requested_days": 3, "start_date": MONDAY}, expression="next week",
                    question="Let's do next week instead")
        self.assertIsNone(plan["start_date"])
        self.assertEqual(plan["requested_days"], 3)
        self.assertTrue(plan["date_issue"])

    def test_missing_prior_date_for_postponement(self):
        plan = turn({"requested_days": 3}, expression="postpone it by one week",
                    question="What if I postpone it by one week?")
        self.assertIsNone(plan["start_date"])
        self.assertIn("no confirmed", plan["date_issue"])

    def test_model_invented_date_rejected(self):
        plan = turn({"requested_days": 5}, expression="2027-01-02",
                    question="Can I take them from coming Monday?")
        self.assertIsNone(plan["start_date"])
        self.assertTrue(plan["date_issue"])

    def test_new_plan_does_not_reuse_old_slots(self):
        plan = turn({"requested_days": 3, "start_date": MONDAY}, action="new", days=8)
        self.assertEqual(plan["requested_days"], 8)
        self.assertIsNone(plan["start_date"])

    def test_no_overwrite_on_balance_and_clear_on_topic_switch(self):
        prior = {"requested_days": 3, "start_date": MONDAY, "date_issue": None}
        self.assertEqual(turn(prior, intent="BALANCE_INQUIRY", action="none"), prior)
        self.assertEqual(turn(prior, intent="POLICY_INQUIRY", action="none"), {})

    def test_stale_date_not_reused(self):
        plan = turn({"requested_days": 3, "start_date": MONDAY}, days=2,
                    today=date(2026, 12, 29))
        self.assertIsNone(plan["start_date"])
        self.assertTrue(plan["date_issue"])

    def test_notice_is_computed_from_real_calendar(self):
        first = calculate_notice_period(5, MONDAY, TODAY)
        self.assertEqual(first["actual_notice_days"], 2)
        self.assertEqual(first["notice_shortfall_days"], 26)
        changed = calculate_notice_period(3, MONDAY, TODAY)
        self.assertEqual(changed["required_notice_days"], 14)
        self.assertEqual(changed["notice_shortfall_days"], 12)
        postponed = calculate_notice_period(3, "2027-01-04", TODAY)
        self.assertEqual(postponed["actual_notice_days"], 9)
        self.assertEqual(postponed["notice_shortfall_days"], 5)
        text = format_notice_assessment("2027-01-04", postponed)
        self.assertIn("Notice shortfall: 5 calendar days", text)
        self.assertIn("Proposed start date: 2027-01-04", text)
        self.assertIn("not an automatic rejection", text)


if __name__ == "__main__":
    unittest.main()
