
import re

PLACEHOLDER_PATTERN = re.compile(
    r"\[\s*e\.g\.\s*,?\s*[^\]]+\]",
    re.IGNORECASE
)

def find_placeholders(text):
    return PLACEHOLDER_PATTERN.findall(text)


def annotate_placeholders(text):
    def replace_placeholder(match):
        original = match.group(0)
        return (
            f"{original} "
            "[UNCONFIRMED EXAMPLE — NOT AN APPROVED POLICY VALUE]"
        )

    return PLACEHOLDER_PATTERN.sub(replace_placeholder, text)


def get_unconfirmed_values(evidence):
    """
    Extract numerical values inside [e.g., ...] placeholders.
    """
    values = set()

    for placeholder in find_placeholders(evidence):
        numbers = re.findall(r"\d+(?:\.\d+)?", placeholder)
        values.update(numbers)

    return values



POLICY_FIELDS = {
    "sick_leave_entitlement": {
        "keywords": ("sick leave", "guaranteed"),
        "section": "Entitlement",
        "statement_prefix": "All full-time employees",
        "label": "guaranteed paid sick leave entitlement",
    },
    "pto_carry_forward": {
        "keywords": ("carry-forward", "pto"),
        "section": "Leave Carry-Forward",
        "statement_prefix": "Paid Time Off (PTO):",
        "label": "approved PTO carry-forward limit",
    },
}



def resolve_policy_placeholder(question, results):
    """
    Return a safe answer only when a known policy field
    is supported by a retrieved section containing
    an illustrative placeholder.

    Otherwise return None and let the normal RAG
    answer-generation flow continue.
    """
    question_lower = question.lower()

    for field in POLICY_FIELDS.values():

        if not all(
            keyword in question_lower
            for keyword in field["keywords"]
        ):
            continue

        for result in results:
            section = result.get("section", "")
            text = result.get("text", "")
            pages = result.get("pages", [])

            if section.lower() != field["section"].lower():
                continue

            
            prefix = field["statement_prefix"]

            start = text.lower().find(prefix.lower())

            if start == -1:
                continue

            # Stop at the next bullet or paragraph.
            remaining = text[start:]
            statement = remaining.split("\n\n", 1)[0]

            placeholders = find_placeholders(statement)


            if not placeholders:
                continue

            return (
                f"The policy mentions {', '.join(placeholders)} "
                f"as illustrative values, but does not specify "
                f"the final {field['label']}. "
                f"(Source: Leave Policy.pdf, "
                f"Section: {section}, Page: {pages})"
            )

    return None


def validate_claims(evidence, claims):
    """
    Reject claims that present example-only numbers
    as confirmed policy values.
    """
    unconfirmed = get_unconfirmed_values(evidence)
    violations = []

    for claim in claims:
        value = str(claim.get("value", "")).strip()
        status = claim.get("status", "")

        if value in unconfirmed and status == "confirmed":
            violations.append(
                f"Value {value} appears in an example placeholder "
                "but was classified as confirmed."
            )

    return violations


def validate_answer(evidence, answer, claims):
    violations = validate_claims(evidence, claims)

    unconfirmed_values = get_unconfirmed_values(evidence)

    # First safeguard:
    # If an example-only value appears in the answer,
    # block it unless the answer explicitly communicates
    # that it is unconfirmed.
    uncertainty_terms = (
        "unconfirmed",
        "not specified",
        "not finalized",
        "not approved",
        "illustrative",
        "example",
        "e.g."
    )

    for value in unconfirmed_values:
        pattern = rf"(?<!\d){re.escape(value)}(?!\d)"

        if re.search(pattern, answer):
            if not any(
                term in answer.lower()
                for term in uncertainty_terms
            ):
                violations.append(
                    f"Example value {value} appears without "
                    "an uncertainty qualification."
                )

    return violations

if __name__ == "__main__":
    test_cases = [
        "Employees receive [e.g., 12] sick leave days.",
        "Maximum carry-forward is [e.g., 5] days.",
        "Fitness certificate required after [e.g., 10] days.",
        "Medical certificate required after 3 consecutive days."
    ]

    for text in test_cases:
        print("Input:", text)
        print("Detected:", find_placeholders(text))
        print()

    
    evidence = """
    Medical certificate required after 3 consecutive days.
    PTO carry-forward maximum is [e.g., 5] days.
    Sick leave entitlement is [e.g., 12] days.
    """

    claims = [
        {"value": "3", "status": "confirmed"},
        {"value": "5", "status": "confirmed"},
        {"value": "12", "status": "unconfirmed_example"},
    ]

    violations = validate_claims(evidence, claims)

    print("Violations:", violations)

