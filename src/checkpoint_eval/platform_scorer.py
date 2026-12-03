"""Deterministic scorer for structured fact assertions.

What it measures: given a case's required facts and one output's list of
asserted ``fact_id``s, it reports

- ``missing`` — required fact_ids the output did not assert, and
- ``unsupported`` — asserted fact_ids that are not required facts of the
  case (nothing in the transcript supports them).

Missing and unsupported are scored separately. Matching is by exact
``fact_id`` only: the scorer does not judge paraphrases, synonyms or
free-form prose, so a note that states a fact in different words without
the matching assertion still counts as missing. That is a deliberate
MVP limitation — fixtures are structured assertions, not raw notes.
"""

from __future__ import annotations

SCORER_VERSION = "fact-assertions-1.0.0"
RUBRIC_VERSION = "visit-fidelity-1.0.0"

RULE_MISSING = "missing_fact"
RULE_UNSUPPORTED = "unsupported_assertion"


class FixtureError(ValueError):
    """Raised when an output fixture is malformed or references unknown cases."""


def validate_fixture(fixture: dict, dataset) -> str:
    """Validate a fixture against the dataset; return its model/candidate id.

    Invalid (raises): not an object, no model id, unknown case id, an
    output that is not ``{"assertions": [{fact_id, text}, ...]}``.
    An asserted fact_id outside the case's required set is NOT invalid —
    that is exactly what the unsupported rule scores.
    """
    if not isinstance(fixture, dict):
        raise FixtureError("fixture must be a JSON object")
    model_id = fixture.get("model_id") or fixture.get("candidate_id")
    if not model_id or not isinstance(model_id, str):
        raise FixtureError("fixture needs a string model_id (or candidate_id)")
    outputs = fixture.get("outputs")
    if not isinstance(outputs, dict) or not outputs:
        raise FixtureError("fixture needs a non-empty outputs object keyed by case id")
    known = set(dataset.case_ids)
    for case_id, output in outputs.items():
        if case_id not in known:
            raise FixtureError(f"fixture references unknown case id: {case_id}")
        if not isinstance(output, dict) or not isinstance(output.get("assertions"), list):
            raise FixtureError(f"case {case_id}: output must have an assertions list")
        for assertion in output["assertions"]:
            if not isinstance(assertion, dict) or not assertion.get("fact_id"):
                raise FixtureError(f"case {case_id}: every assertion needs a fact_id")
            if not assertion.get("text"):
                raise FixtureError(f"case {case_id}: assertion {assertion['fact_id']} needs text")
    return model_id


def score_case(case: dict, assertions: list[dict]) -> dict:
    """Score one output's assertions against one case's required facts."""
    required = {fact["fact_id"]: fact for fact in case["required_facts"]}
    asserted_ids = [a["fact_id"] for a in assertions]
    asserted = set(asserted_ids)
    missing = [
        {
            "fact_id": fact["fact_id"],
            "text": fact["text"],
            "evidence_excerpt": fact["evidence_excerpt"],
        }
        for fact in case["required_facts"]
        if fact["fact_id"] not in asserted
    ]
    unsupported = [
        {"fact_id": a["fact_id"], "text": a["text"]}
        for a in assertions
        if a["fact_id"] not in required
    ]
    return {"missing": missing, "unsupported": unsupported, "asserted": asserted_ids}
