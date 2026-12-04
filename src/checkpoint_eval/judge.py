"""Deterministic local judge + judge-vs-human alignment reporting.

HONESTY LABEL: the "judge" here is a deterministic heuristic rubric
scorer that runs locally at $0.00 with no model or API calls. It is a
stand-in for an LLM judge, not one: it never calls a model, and the
README and dashboard say so. Its value is that its behaviour is fully
reproducible, so its alignment against human labels can be measured
exactly — the same discipline a team would apply to a real LLM judge
before trusting it (golden set, agreement rate, Cohen's kappa,
disagreements surfaced case by case).

The judge scores an answer from two surface features only:

- citation coverage — the share of claims carrying at least one
  citation marker (validity is NOT checked; that is the groundedness
  scorer's job, and the judge's blind spot by design), and
- question overlap — content-token containment of the question in the
  answer.

Rules (constants of the procedure): coverage 0 or overlap below
``POOR_OVERLAP`` -> ``poor``; coverage at least ``GOOD_COVERAGE`` and
overlap at least ``GOOD_OVERLAP`` -> ``good``; otherwise ``acceptable``.

Human labels are adjudicated from the three frozen rater labels with
the ground-truth-agent rule: majority vote; a three-way split is broken
by the highest-reliability rater. Both the judge label and every rater
label are kept on every row — disagreements are surfaced, never hidden.
"""

from __future__ import annotations

from collections import Counter

from checkpoint_eval.assistant_corpus import LABELS, RATERS, TIE_BREAK_ORDER
from checkpoint_eval.groundedness import content_tokens, split_claims

GOOD_COVERAGE = 0.75
GOOD_OVERLAP = 0.30
POOR_OVERLAP = 0.12

JUDGE_ID = "deterministic-rubric-judge-v1 (local heuristic, not an LLM)"


def judge_case(case: dict) -> dict:
    """Score one case with the deterministic rubric judge."""
    claims = split_claims(case["answer"])
    cited = sum(1 for c in claims if c["cited"])
    coverage = round(cited / len(claims), 4) if claims else 0.0
    question_tokens = content_tokens(case["question"])
    answer_tokens = set(content_tokens(case["answer"]))
    if question_tokens:
        overlap = round(
            sum(1 for t in question_tokens if t in answer_tokens) / len(question_tokens), 4
        )
    else:
        overlap = 0.0
    if coverage == 0.0 or overlap < POOR_OVERLAP:
        label = "poor"
    elif coverage >= GOOD_COVERAGE and overlap >= GOOD_OVERLAP:
        label = "good"
    else:
        label = "acceptable"
    return {
        "label": label,
        "citation_coverage": coverage,
        "question_overlap": overlap,
    }


def adjudicate(ratings: dict[str, str]) -> dict:
    """Adjudicate rater labels into a gold label (ground-truth-agent rule).

    Majority vote; when all raters disagree, the highest-reliability
    rater breaks the tie. The rule used is returned with the label.
    """
    counts = Counter(ratings.values())
    top_label, top_count = counts.most_common(1)[0]
    if top_count >= 2:
        return {
            "gold": top_label,
            "rule": "majority",
            "tie_broken": False,
            "unanimous": len(counts) == 1,
        }
    gold = next(ratings[r] for r in TIE_BREAK_ORDER if r in ratings)
    return {
        "gold": gold,
        "rule": "tie-break: highest-reliability rater",
        "tie_broken": True,
        "unanimous": False,
    }


def _cohens_kappa(judge_labels: list[str], gold_labels: list[str]) -> float:
    """Multi-category Cohen's kappa from the two marginals."""
    n = len(judge_labels)
    if not n:
        return 0.0
    observed = sum(1 for j, g in zip(judge_labels, gold_labels) if j == g) / n
    expected = 0.0
    for label in LABELS:
        expected += (judge_labels.count(label) / n) * (gold_labels.count(label) / n)
    if expected >= 1.0:
        return 1.0
    return round((observed - expected) / (1 - expected), 4)


def alignment_report(cases: list[dict]) -> dict:
    """Judge-vs-human alignment over the assistant-quality corpus.

    Computed for real on every call — no number is stored or hard-coded.
    Rows keep the judge label, every rater label and the adjudicated
    gold label side by side; the disagreement list surfaces every case
    where the judge and the gold label differ.
    """
    rows = []
    disagreements = []
    rater_disagreements = []
    for case in cases:
        judge = judge_case(case)
        verdict = adjudicate(case["human_ratings"])
        agree = judge["label"] == verdict["gold"]
        row = {
            "case_id": case["id"],
            "category": case["category"],
            "judge_label": judge["label"],
            "judge_features": {
                "citation_coverage": judge["citation_coverage"],
                "question_overlap": judge["question_overlap"],
            },
            "human_ratings": case["human_ratings"],
            "human_gold": verdict["gold"],
            "adjudication_rule": verdict["rule"],
            "tie_broken": verdict["tie_broken"],
            "agree": agree,
        }
        rows.append(row)
        if not agree:
            disagreements.append(row)
        if not verdict["unanimous"]:
            rater_disagreements.append(
                {
                    "case_id": case["id"],
                    "human_ratings": case["human_ratings"],
                    "human_gold": verdict["gold"],
                    "adjudication_rule": verdict["rule"],
                    "tie_broken": verdict["tie_broken"],
                }
            )
    judge_labels = [r["judge_label"] for r in rows]
    gold_labels = [r["human_gold"] for r in rows]
    total = len(rows)
    agreed = sum(1 for r in rows if r["agree"])
    confusion: dict[str, int] = {}
    for j, g in zip(judge_labels, gold_labels):
        key = f"judge={j}|human={g}"
        confusion[key] = confusion.get(key, 0) + 1
    return {
        "judge": JUDGE_ID,
        "raters": {r: RATERS[r]["name"] for r in sorted(RATERS)},
        "cases": total,
        "agreed": agreed,
        "exact_agreement_pct": round(agreed / total * 100, 2) if total else 0.0,
        "cohens_kappa": _cohens_kappa(judge_labels, gold_labels),
        "confusion": dict(sorted(confusion.items())),
        "disagreements": disagreements,
        "rater_disagreements": rater_disagreements,
        "rows": rows,
    }
