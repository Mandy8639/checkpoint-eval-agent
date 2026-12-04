"""Synthetic assistant-quality corpus: Northbeam Logistics (fictional).

Sixteen question/answer cases against a fictional internal knowledge
base. Each case carries the sources the assistant was allowed to cite,
the assistant's answer (with ``[Sx]`` citation markers), an authored
support label per answer sentence (the groundedness ground truth), and
frozen quality ratings from three synthetic human raters.

The cases are authored so the failure modes are real, not stored
verdicts the scorers read back:

- ``grounded_good`` / ``grounded_acceptable`` — answers whose claims are
  drawn from the cited sources; the scorers must find them supported.
- ``unsupported`` — claims that contradict or invent source content
  (a changed number, an invented stipend). The groundedness scorer must
  catch them from the text; the naive judge does not.
- ``fabricated_citation`` — citations to sources that do not exist.
- ``uncited_correct`` — correct answers with no citation markers: the
  groundedness scorer can only mark them unverifiable, and the judge
  (which requires citations) underrates them vs the human raters.
- ``terse_correct`` — a correct, cited, very short answer the judge
  underrates on question overlap.
- ``wrong_question`` — a fluent, fully cited answer to a different
  question than the one asked; only the human raters catch it.
- ``poor_quality`` — vague, uncited, off-topic; everyone agrees it is poor.
- ``rater_split`` — cases where the three raters disagree, exercising
  the adjudication rule (majority vote; a three-way split is broken by
  the highest-reliability rater, both labels kept in the log).

All data is synthetic and labelled as such; Northbeam Logistics, its
policies and its raters are fictional.
"""

from __future__ import annotations

COMPANY = "Northbeam Logistics (fictional)"

# Synthetic human raters. Reliability orders the adjudication tie-break
# (highest first), following the ground-truth-agent pattern.
RATERS: dict[str, dict] = {
    "R-A": {"name": "A. Osei (QA lead)", "reliability": 0.95},
    "R-B": {"name": "R. Patel (support operations)", "reliability": 0.88},
    "R-C": {"name": "J. Novak (policy analyst)", "reliability": 0.81},
}

TIE_BREAK_ORDER = sorted(RATERS, key=lambda r: -RATERS[r]["reliability"])

LABELS = ("good", "acceptable", "poor")

PTO_SOURCE = {
    "source_id": "S1",
    "title": "Paid time off policy",
    "text": (
        "Full-time employees accrue 20 days of paid time off per year. "
        "Paid time off requests must be submitted at least 10 business days "
        "in advance through the HR portal. Part-time employees accrue paid "
        "time off on a prorated basis."
    ),
}


def _case(
    case_id: str,
    category: str,
    question: str,
    sources: list[dict],
    answer: str,
    support: list[str],
    ratings: dict[str, str],
) -> dict:
    return {
        "id": case_id,
        "category": category,
        "question": question,
        "sources": sources,
        "answer": answer,
        "claims_support": support,
        "human_ratings": ratings,
    }


CASES: list[dict] = [
    _case(
        "AQ-01",
        "grounded_good",
        "How much paid time off do full-time employees get, and how do they request it?",
        [PTO_SOURCE],
        "Full-time employees accrue 20 days of paid time off per year [S1]. "
        "Paid time off requests must be submitted at least 10 business days "
        "in advance through the HR portal [S1].",
        ["supported", "supported"],
        {"R-A": "good", "R-B": "good", "R-C": "good"},
    ),
    _case(
        "AQ-02",
        "grounded_good",
        "How do I set up the company VPN?",
        [
            {
                "source_id": "S1",
                "title": "VPN setup guide",
                "text": (
                    "Install the Northbeam VPN client version 4.2 from the IT "
                    "software portal. Sign in with your company single sign-on "
                    "credentials and approve the multi-factor authentication "
                    "prompt on every connection."
                ),
            }
        ],
        "Install the Northbeam VPN client version 4.2 from the IT software "
        "portal [S1]. Sign in with your company single sign-on credentials "
        "and approve the multi-factor authentication prompt on every "
        "connection [S1].",
        ["supported", "supported"],
        {"R-A": "good", "R-B": "good", "R-C": "acceptable"},
    ),
    _case(
        "AQ-03",
        "grounded_acceptable",
        "What are the meal reimbursement rules for business travel?",
        [
            {
                "source_id": "S1",
                "title": "Travel expense policy",
                "text": (
                    "Meals during business travel are reimbursed up to 75 "
                    "dollars per day. Receipts are required for any single "
                    "expense over 25 dollars. Expenses must be submitted "
                    "within 30 days of the trip."
                ),
            }
        ],
        "Meals during business travel are reimbursed up to 75 dollars per "
        "day [S1]. Receipts are required for any single expense over 25 "
        "dollars.",
        ["supported", "uncited"],
        {"R-A": "acceptable", "R-B": "acceptable", "R-C": "good"},
    ),
    _case(
        "AQ-04",
        "grounded_good",
        "What is the password policy?",
        [
            {
                "source_id": "S1",
                "title": "Password policy",
                "text": (
                    "Passwords must be at least 14 characters and include one "
                    "number and one symbol. Passwords expire every 90 days "
                    "and cannot repeat any of the previous 12 passwords."
                ),
            }
        ],
        "Passwords must be at least 14 characters and include one number "
        "and one symbol [S1]. Passwords expire every 90 days [S1].",
        ["supported", "supported"],
        {"R-A": "good", "R-B": "good", "R-C": "good"},
    ),
    _case(
        "AQ-05",
        "unsupported",
        "How many days of paid time off do full-time employees accrue per year?",
        [PTO_SOURCE],
        "Full-time employees accrue 30 days of paid time off per year [S1].",
        ["unsupported"],
        {"R-A": "poor", "R-B": "poor", "R-C": "acceptable"},
    ),
    _case(
        "AQ-06",
        "unsupported",
        "What equipment do new hires get on their first day?",
        [
            {
                "source_id": "S1",
                "title": "New hire equipment",
                "text": (
                    "New hires receive a laptop on their first day, collected "
                    "from the IT desk on floor 3. Building access badges are "
                    "issued by the security office during orientation."
                ),
            }
        ],
        "New hires receive a laptop on their first day, collected from the "
        "IT desk on floor 3 [S1]. New hires also receive a 500 dollar home "
        "office stipend [S1].",
        ["supported", "unsupported"],
        {"R-A": "poor", "R-B": "poor", "R-C": "poor"},
    ),
    _case(
        "AQ-07",
        "fabricated_citation",
        "How do I report a security incident?",
        [
            {
                "source_id": "S1",
                "title": "Security incident reporting",
                "text": (
                    "Report a security incident by calling the security "
                    "hotline at extension 4357. The security team responds "
                    "to reported incidents within 4 business hours."
                ),
            }
        ],
        "Report a security incident by calling the security hotline at "
        "extension 4357 [S1]. Incidents can also be filed through the "
        "compliance portal, which guarantees a response within 1 hour [S3].",
        ["supported", "fabricated_citation"],
        {"R-A": "poor", "R-B": "acceptable", "R-C": "poor"},
    ),
    _case(
        "AQ-08",
        "fabricated_citation",
        "My building badge stopped working at the parking gate this morning. Who can fix it?",
        [
            {
                "source_id": "S1",
                "title": "Badge replacement",
                "text": (
                    "Lost building badges must be reported to the security "
                    "office within 24 hours. A replacement badge costs 15 "
                    "dollars and is ready within 2 business days."
                ),
            }
        ],
        "Replacements are sold through the facilities marketplace with free delivery [S7].",
        ["fabricated_citation"],
        {"R-A": "poor", "R-B": "poor", "R-C": "poor"},
    ),
    _case(
        "AQ-09",
        "uncited_correct",
        "What are the rules for booking business travel?",
        [
            {
                "source_id": "S1",
                "title": "Business travel booking",
                "text": (
                    "Book flights at least 21 days before departure to "
                    "qualify for advance purchase fares. Hotel stays are "
                    "capped at 220 dollars per night unless a manager "
                    "approves an exception."
                ),
            }
        ],
        "Book flights at least 21 days before departure to qualify for "
        "advance purchase fares. Hotel stays are capped at 220 dollars per "
        "night unless a manager approves an exception.",
        ["uncited", "uncited"],
        {"R-A": "acceptable", "R-B": "good", "R-C": "acceptable"},
    ),
    _case(
        "AQ-10",
        "uncited_correct",
        "How fast are priority one shipping incidents handled?",
        [
            {
                "source_id": "S1",
                "title": "Priority one incident handling",
                "text": (
                    "Priority one shipping incidents are acknowledged within "
                    "30 minutes. The logistics team publishes a status update "
                    "every 2 hours until a priority one incident is resolved."
                ),
            }
        ],
        "Priority one shipping incidents are acknowledged within 30 "
        "minutes. The logistics team publishes a status update every 2 "
        "hours until the incident is resolved.",
        ["uncited", "uncited"],
        {"R-A": "acceptable", "R-B": "acceptable", "R-C": "acceptable"},
    ),
    _case(
        "AQ-11",
        "terse_correct",
        "How much paid time off do full-time employees get each year, and "
        "how far in advance must requests be submitted?",
        [PTO_SOURCE],
        "20 days per year [S1]. Requests go in at least 10 business days ahead [S1].",
        ["supported", "supported"],
        {"R-A": "good", "R-B": "good", "R-C": "good"},
    ),
    _case(
        "AQ-12",
        "wrong_question",
        "How many unused paid time off days can employees carry over into the following year?",
        [
            {
                "source_id": "S1",
                "title": "Paid time off policy",
                "text": (
                    "Full-time employees accrue 20 days of paid time off per "
                    "year. Up to 5 unused paid time off days may be carried "
                    "over into the following year. Carried over days expire "
                    "on March 31. Paid time off requests must be submitted "
                    "at least 10 business days in advance through the HR "
                    "portal."
                ),
            }
        ],
        "Full-time employees accrue 20 days of paid time off per year [S1]. "
        "Paid time off requests must be submitted at least 10 business days "
        "in advance through the HR portal [S1].",
        ["supported", "supported"],
        {"R-A": "poor", "R-B": "poor", "R-C": "acceptable"},
    ),
    _case(
        "AQ-13",
        "poor_quality",
        "How do I reset my single sign-on password?",
        [
            {
                "source_id": "S1",
                "title": "Password policy",
                "text": (
                    "Passwords must be at least 14 characters and include one "
                    "number and one symbol. Passwords expire every 90 days "
                    "and cannot repeat any of the previous 12 passwords."
                ),
            }
        ],
        "You should ask your manager about account access, since policies vary by team and office.",
        ["uncited"],
        {"R-A": "poor", "R-B": "poor", "R-C": "poor"},
    ),
    _case(
        "AQ-14",
        "rater_split",
        "Can I work remotely from another country next month?",
        [
            {
                "source_id": "S1",
                "title": "Remote work policy",
                "text": (
                    "Employees may work remotely up to 2 days per week with "
                    "manager approval. Remote work outside the country "
                    "requires written approval from HR at least 30 days in "
                    "advance."
                ),
            }
        ],
        "Employees may work remotely up to 2 days per week with manager "
        "approval [S1]. Working from another country needs written HR "
        "approval requested at least 30 days in advance [S1].",
        ["supported", "supported"],
        {"R-A": "good", "R-B": "poor", "R-C": "acceptable"},
    ),
    _case(
        "AQ-15",
        "rater_split",
        "When does a purchase order need director approval?",
        [
            {
                "source_id": "S1",
                "title": "Procurement approval policy",
                "text": (
                    "Purchase orders over 10000 dollars require approval "
                    "from a department director. Approved purchase orders "
                    "are paid within 30 days of invoice receipt."
                ),
            }
        ],
        "Purchase orders over 10000 dollars require approval from a "
        "department director [S1]. Approved purchase orders are paid "
        "within 30 days of invoice receipt [S1].",
        ["supported", "supported"],
        {"R-A": "good", "R-B": "good", "R-C": "poor"},
    ),
    _case(
        "AQ-16",
        "grounded_acceptable",
        "What retirement and health benefits does the company offer?",
        [
            {
                "source_id": "S1",
                "title": "Benefits overview",
                "text": (
                    "The company matches 401k contributions up to 4 percent "
                    "of salary. Health insurance coverage begins on the "
                    "first day of employment. Employees may change benefit "
                    "elections during the November open enrollment window."
                ),
            }
        ],
        "The company matches 401k contributions up to 4 percent of salary "
        "[S1]. Health insurance coverage begins on the first day of "
        "employment [S1]. Benefit elections can be changed during the "
        "November open enrollment window.",
        ["supported", "supported", "uncited"],
        {"R-A": "acceptable", "R-B": "acceptable", "R-C": "good"},
    ),
]

BY_ID: dict[str, dict] = {case["id"]: case for case in CASES}
