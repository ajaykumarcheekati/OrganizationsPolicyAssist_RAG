"""Deterministic draft PTO state and relative-date resolution.

The draft is not a submitted request, a balance cache, or authorization.
Only the current user's explicit changes should update its slots.
"""
import re
from datetime import date, timedelta
from zoneinfo import ZoneInfo
from datetime import datetime
from typing import Any

PLAN_INTENTS = {"PTO_PLANNING", "PTO_BALANCE_PROJECTION", "PTO_PAY_INQUIRY"}
WEEKDAYS = {
    name.lower(): index
    for index, name in enumerate(
        ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    )
}
MONTHS = {
    name.lower(): index
    for index, name in enumerate(
        ("January", "February", "March", "April", "May", "June",
         "July", "August", "September", "October", "November", "December"), 1
    )
}
NUMBERS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
NUMBER_PATTERN = r"\d{1,3}|a|an|one|two|three|four|five|six|seven|eight|nine|ten"


def business_today() -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def _number(value: str) -> int:
    return int(value) if value.isdigit() else NUMBERS[value]


def resolve_start_date(
    expression: str, today: date, previous_start: str | None = None
) -> tuple[str | None, str | None]:
    """Return (ISO date, clarification reason). Never guess a day of a week."""
    phrase = " ".join(expression.lower().split()).strip(" .?!,")
    try:
        if phrase == "today":
            resolved = today
        elif phrase == "tomorrow":
            resolved = today + timedelta(days=1)
        elif re.fullmatch(r"(?:coming |next |this )?(?:" + "|".join(WEEKDAYS) + ")", phrase):
            weekday = WEEKDAYS[phrase.split()[-1]]
            # "Next/coming Monday" means the next occurrence strictly after today.
            # "This Monday" is the Monday in the current Monday-Sunday week.
            if phrase.startswith("this "):
                resolved = today + timedelta(days=weekday - today.weekday())
            else:
                delta = (weekday - today.weekday()) % 7
                resolved = today + timedelta(days=delta or 7)
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", phrase):
            resolved = date.fromisoformat(phrase)
        elif match := re.fullmatch(rf"in ({NUMBER_PATTERN}) (day|week)s?", phrase):
            count = _number(match[1])
            resolved = today + timedelta(days=count * (7 if match[2] == "week" else 1))
        elif match := re.fullmatch(
            rf"(?:postpone|delay|push back|move) (?:it |them |the leave )?(?:by )?"
            rf"({NUMBER_PATTERN}) (day|week)s?", phrase
        ):
            if not previous_start:
                return None, "There is no confirmed draft start date to postpone."
            base = date.fromisoformat(previous_start)
            resolved = base + timedelta(days=_number(match[1]) * (7 if match[2] == "week" else 1))
        else:
            # Accept explicitly stated calendar dates with a year; do not
            # infer a missing year or choose a day from "next week".
            month_names = "|".join(MONTHS)
            month_first = re.fullmatch(
                rf"({month_names}) (\d{{1,2}})(?:st|nd|rd|th)?[,]? (\d{{4}})", phrase
            )
            day_first = re.fullmatch(
                rf"(\d{{1,2}})(?:st|nd|rd|th)? ({month_names}) (\d{{4}})", phrase
            )
            if month_first:
                resolved = date(int(month_first[3]), MONTHS[month_first[1]], int(month_first[2]))
            elif day_first:
                resolved = date(int(day_first[3]), MONTHS[day_first[2]], int(day_first[1]))
            else:
                return None, "Please specify the exact start date (YYYY-MM-DD)."
        if resolved < today:
            return None, "The proposed start date is in the past."
        return resolved.isoformat(), None
    except (ValueError, OverflowError):
        return None, "The proposed date is invalid; please provide a valid date."


def update_pto_plan(
    previous: dict[str, Any] | None,
    *,
    intent: str,
    action: str,
    requested_days: int | None,
    date_expression: str | None,
    question: str,
    today: date,
) -> dict[str, Any]:
    """Merge an explicit turn delta into a conversation-scoped draft.

    An unrelated topic ends the active draft. Actual-balance questions
    don't modify it. A distinct new proposal with explicit changes starts
    fresh; a slotless follow-up or postponement preserves the draft.
    """
    previous = previous or {}
    if intent not in PLAN_INTENTS:
        return dict(previous) if intent == "BALANCE_INQUIRY" else {}
    # A read-only follow-up has no slot changes; even if the classifier
    # labels it "none" or "new", it must not erase an active PTO draft.
    has_delta = requested_days is not None or date_expression is not None
    is_postponement = bool(
        date_expression
        and re.match(r"^(postpone|delay|push back|move)\b", date_expression.strip(), re.IGNORECASE)
    )
    start_new = action == "new" and has_delta and not is_postponement
    base = {} if start_new else previous
    plan = {
        "requested_days": requested_days if requested_days is not None else base.get("requested_days"),
        "start_date": base.get("start_date"),
        "date_issue": base.get("date_issue"),
    }
    if date_expression is not None:
        # The model extracts the actual words; only Python resolves them.
        # Do not accept a normalized date invented by the model.
        source = " ".join(question.casefold().split())
        expression = " ".join(date_expression.casefold().split())
        if not expression or expression not in source:
            plan["start_date"] = None
            plan["date_issue"] = "Please confirm the proposed start date."
        else:
            plan["start_date"], plan["date_issue"] = resolve_start_date(
                date_expression, today, base.get("start_date")
            )
    elif plan["start_date"]:
        try:
            if date.fromisoformat(plan["start_date"]) < today:
                plan["start_date"] = None
                plan["date_issue"] = "The previous draft start date is now in the past."
        except ValueError:
            plan["start_date"] = None
            plan["date_issue"] = "Please confirm the proposed start date."
    return plan


def format_notice_assessment(start_date: str, assessment: dict[str, Any]) -> str:
    """Render computed dates/numbers without asking the model to recalculate."""
    text = (
        f"Proposed start date: {start_date}.\n"
        f"Recommended notice: {assessment['required_notice_days']} calendar days.\n"
        f"Notice if requested today: {assessment['actual_notice_days']} calendar days.\n"
        f"Recommended submission date: {assessment['recommended_submission_date']}.\n"
    )
    if assessment["recommended_notice_met"]:
        return text + "The recommended notice period is met."
    return text + (
        f"Notice shortfall: {assessment['notice_shortfall_days']} calendar days. "
        "This is not an automatic rejection."
    )
