"""Citation / groundedness scoring for assistant answers ($0, no model calls).

An answer is segmented into claims (one per sentence). Each claim's
``[Sx]`` citation markers are resolved against the case's sources and
the claim is scored against the cited source text:

- ``fabricated_citation`` — the claim cites a source id that does not
  exist in the case.
- ``uncited`` — the claim carries no citation marker, so nothing can be
  verified (the claim may still be true; the scorer does not guess).
- ``unsupported`` — the cited sources do not support the claim: either a
  numeric token in the claim (a day count, a dollar figure, a deadline)
  is absent from the cited text — numbers are where grounded answers
  most often go wrong — or the claim's content-token containment in the
  cited text falls below ``SUPPORT_THRESHOLD``.
- ``supported`` — every numeric token appears in the cited text and the
  containment clears the threshold.

The case groundedness score is the share of claims scored ``supported``;
the corpus aggregate reports the mean case score and the verdict counts.
Everything is computed from the answer and source text — no verdict is
read from the corpus.
"""

from __future__ import annotations

import re

SUPPORT_THRESHOLD = 0.45

STOPWORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "of",
    "to",
    "in",
    "on",
    "at",
    "by",
    "for",
    "with",
    "from",
    "into",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "it",
    "its",
    "this",
    "that",
    "per",
    "up",
    "do",
    "does",
    "did",
    "i",
    "you",
    "your",
    "my",
    "we",
    "our",
    "can",
    "could",
    "should",
    "would",
    "may",
    "must",
    "also",
    "every",
    "any",
    "all",
}

_CITATION = re.compile(r"\[S(\d+)\]")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def normalize_token(token: str) -> str:
    """Lowercase and lightly singularize (``days`` -> ``day``)."""
    token = token.lower().strip("'")
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        token = token[:-1]
    return token


def content_tokens(text: str) -> list[str]:
    """Normalized content tokens (stopwords removed, numbers kept)."""
    tokens = []
    for raw in re.findall(r"[a-zA-Z0-9]+", text):
        token = normalize_token(raw)
        if token and token not in STOPWORDS:
            tokens.append(token)
    return tokens


def numeric_tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[0-9]+", text)}


def split_claims(answer: str) -> list[dict]:
    """Split an answer into claims: sentence text + cited source ids."""
    claims = []
    for sentence in _SENTENCE.split(answer.strip()):
        sentence = sentence.strip()
        if not sentence:
            continue
        cited = [f"S{n}" for n in _CITATION.findall(sentence)]
        text = _CITATION.sub("", sentence).strip()
        text = re.sub(r"\s+([.!?])", r"\1", text)
        text = re.sub(r"\s{2,}", " ", text)
        claims.append({"text": text, "cited": cited})
    return claims


def score_claim(claim: dict, sources_by_id: dict[str, dict]) -> dict:
    """Score one claim against the sources it cites."""
    cited = claim["cited"]
    base = {"text": claim["text"], "cited": cited}
    if any(source_id not in sources_by_id for source_id in cited):
        return {
            **base,
            "verdict": "fabricated_citation",
            "overlap": 0.0,
            "reason": "cites a source that does not exist in the case",
        }
    if not cited:
        return {
            **base,
            "verdict": "uncited",
            "overlap": 0.0,
            "reason": "no citation marker: nothing to verify against",
        }
    cited_text = " ".join(sources_by_id[s]["text"] for s in cited)
    claim_numbers = numeric_tokens(claim["text"])
    source_numbers = numeric_tokens(cited_text)
    missing_numbers = sorted(claim_numbers - source_numbers)
    if missing_numbers:
        return {
            **base,
            "verdict": "unsupported",
            "overlap": 0.0,
            "reason": f"numeric token(s) {missing_numbers} absent from cited source",
        }
    claim_tokens = content_tokens(claim["text"])
    source_token_set = set(content_tokens(cited_text))
    if not claim_tokens:
        return {
            **base,
            "verdict": "supported",
            "overlap": 1.0,
            "reason": "no content tokens to check",
        }
    overlap = round(sum(1 for t in claim_tokens if t in source_token_set) / len(claim_tokens), 4)
    if overlap >= SUPPORT_THRESHOLD:
        return {
            **base,
            "verdict": "supported",
            "overlap": overlap,
            "reason": f"containment {overlap} >= {SUPPORT_THRESHOLD}",
        }
    return {
        **base,
        "verdict": "unsupported",
        "overlap": overlap,
        "reason": f"containment {overlap} < {SUPPORT_THRESHOLD}",
    }


def score_case(case: dict) -> dict:
    """Groundedness for one assistant-quality case."""
    sources_by_id = {s["source_id"]: s for s in case["sources"]}
    claims = [score_claim(claim, sources_by_id) for claim in split_claims(case["answer"])]
    supported = sum(1 for c in claims if c["verdict"] == "supported")
    score = round(supported / len(claims), 4) if claims else 0.0
    return {"case_id": case["id"], "claims": claims, "groundedness": score}


def groundedness_report(cases: list[dict]) -> dict:
    """Per-case groundedness plus the corpus aggregate."""
    rows = [score_case(case) for case in cases]
    counts: dict[str, int] = {}
    for row in rows:
        for claim in row["claims"]:
            counts[claim["verdict"]] = counts.get(claim["verdict"], 0) + 1
    total_claims = sum(counts.values())
    supported = counts.get("supported", 0)
    mean_score = round(sum(r["groundedness"] for r in rows) / len(rows), 4) if rows else 0.0
    return {
        "cases": len(rows),
        "claims": total_claims,
        "verdict_counts": counts,
        "supported_share": round(supported / total_claims, 4) if total_claims else 0.0,
        "mean_case_groundedness": mean_score,
        "rows": rows,
    }
