"""Synthetic scenario corpus: Meridian Contact Cloud (fictional).

Every scenario carries a reference transcript, one output transcript per
checkpoint of a fictional voice-model family (checkpoint A = baseline,
checkpoint B = candidate), per-checkpoint metadata (accent, background
noise, speaker overlap) and a frozen human rating. All data is synthetic
and labelled as such; no real customer, call or model is used.

Outputs are generated deterministically from the reference by named
transforms, so the detectors in ``detectors.py`` measure real differences
(word errors, speaker swaps, tone words) rather than reading a verdict
stored in the corpus:

- ``wer_heavy`` — every third word replaced (WER about 0.33)
- ``wer_light`` — one word per utterance replaced (WER about 0.10)
- ``speaker_swap2`` / ``speaker_swap1`` — that many utterances swap speaker
- ``tone_negative`` — negative tone words appended to customer utterances
- ``tone_light`` — one negative tone word appended to one customer utterance
"""

from __future__ import annotations

import copy

CUSTOMER = "Meridian Contact Cloud (fictional)"
MODEL_FAMILY = "Meridian Voice (fictional)"
CHECKPOINT_A = "meridian-voice-a-baseline"
CHECKPOINT_B = "meridian-voice-b-candidate"

TOPICS: list[list[tuple[str, str]]] = [
    [
        ("agent", "hello thanks for calling meridian we are glad to help you today"),
        ("customer", "my bill doubled this month and nobody explained the extra charge"),
        ("agent", "i can check the invoice now and explain each charge clearly"),
        ("customer", "please walk me through the total before i pay anything"),
    ],
    [
        ("agent", "welcome to meridian support i am glad to help with your booking"),
        ("customer", "i need to move my installation appointment to next tuesday morning"),
        ("agent", "that slot is open and i can hold it for you right away"),
        ("customer", "great please confirm the new time by text message"),
    ],
    [
        ("agent", "thanks for calling meridian let me help you with the outage report"),
        ("customer", "our office phones stopped working after the storm last night"),
        ("agent", "i see the fault on your street and a crew is already assigned"),
        ("customer", "please tell me when service should come back today"),
    ],
    [
        ("agent", "hello and welcome to meridian onboarding we are happy to help you start"),
        ("customer", "i am setting up call routing for a small clinic reception desk"),
        ("agent", "we can route urgent calls first and hold the rest in a queue"),
        ("customer", "that sounds right please enable the after hours greeting too"),
    ],
    [
        ("agent", "thanks for reaching meridian billing i can help with your refund request"),
        ("customer", "i was charged twice for the same headset order last week"),
        ("agent", "i found both charges and can reverse the duplicate one today"),
        ("customer", "thanks please send the confirmation number when it is done"),
    ],
    [
        ("agent", "welcome to meridian technical support glad to help with your headset"),
        ("customer", "the audio cuts out whenever two people speak at the same time"),
        ("agent", "that points to an overlap setting we can adjust together now"),
        ("customer", "please change it and tell me how to test the fix"),
    ],
]

ACCENTS = ["us_general", "us_southern", "british_rp", "indian_english", "australian", "irish"]
AREAS = ["billing", "booking", "outage", "onboarding", "refund", "support"]


def _apply(text: str, transform: str) -> str:
    words = text.split()
    if transform == "wer_heavy":
        return " ".join("garbled" if i % 3 == 2 else w for i, w in enumerate(words))
    if transform == "wer_light":
        if len(words) > 5:
            words[4] = "garbled"
        return " ".join(words)
    return text


def _build_output(reference: list[tuple[str, str]], transforms: list[str]) -> list[dict]:
    utterances = [{"speaker": s, "text": t} for s, t in reference]
    for transform in transforms:
        if transform in ("wer_heavy", "wer_light"):
            for utt in utterances:
                utt["text"] = _apply(utt["text"], transform)
        elif transform in ("speaker_swap1", "speaker_swap2"):
            count = 1 if transform == "speaker_swap1" else 2
            for utt in utterances[:count]:
                utt["speaker"] = "customer" if utt["speaker"] == "agent" else "agent"
        elif transform == "tone_negative":
            for utt in utterances:
                if utt["speaker"] == "customer":
                    utt["text"] = utt["text"] + " this is terrible awful frustrating"
        elif transform == "tone_light":
            for utt in utterances:
                if utt["speaker"] == "customer":
                    utt["text"] = utt["text"] + " frustrating"
                    break
        else:  # pragma: no cover - authored specs only
            raise ValueError(f"unknown transform: {transform}")
    return utterances


# (suffix, a_transforms, b_transforms, human_regression, human_severity)
SPECS: list[tuple[str, list[str], list[str], bool, str]] = [
    # True regressions (human: B is worse than A)
    ("01", [], ["wer_heavy"], True, "high"),
    ("02", [], ["speaker_swap2"], True, "high"),
    ("03", [], ["tone_negative"], True, "medium"),
    ("04", [], ["wer_heavy", "speaker_swap2"], True, "critical"),
    ("05", [], ["wer_heavy", "tone_negative"], True, "high"),
    ("06", [], ["speaker_swap2", "tone_negative"], True, "high"),
    ("07", ["wer_light"], ["wer_heavy"], True, "medium"),
    ("08", [], ["wer_heavy"], True, "high"),
    ("09", [], ["speaker_swap2"], True, "medium"),
    ("10", [], ["wer_heavy", "speaker_swap2", "tone_negative"], True, "critical"),
    # Improvements (human: B is better than A, no regression)
    ("11", ["wer_heavy"], [], False, "none"),
    ("12", ["speaker_swap2"], [], False, "none"),
    ("13", ["tone_negative"], [], False, "none"),
    ("14", ["wer_heavy", "speaker_swap2"], ["wer_light"], False, "none"),
    ("15", ["wer_heavy"], [], False, "none"),
    ("16", ["speaker_swap2"], [], False, "none"),
    ("17", ["tone_negative"], [], False, "none"),
    ("18", ["wer_heavy"], ["wer_light"], False, "none"),
    # No change (human: A and B equivalent)
    ("19", [], [], False, "none"),
    ("20", ["wer_light"], ["wer_light"], False, "none"),
    ("21", [], [], False, "none"),
    ("22", ["speaker_swap2"], ["speaker_swap2"], False, "none"),
    ("23", ["tone_negative"], ["tone_negative"], False, "none"),
    ("24", ["wer_light"], ["wer_light"], False, "none"),
    ("25", [], [], False, "none"),
    ("26", ["wer_light"], ["wer_light"], False, "none"),
    # Detector edge cases (human: drift present, below regression thresholds)
    ("27", [], ["wer_light"], False, "none"),
    ("28", [], ["speaker_swap1"], False, "none"),
    ("29", [], ["tone_light"], False, "none"),
    ("30", [], ["wer_light", "speaker_swap1"], False, "none"),
    ("31", [], ["wer_light"], False, "none"),
    ("32", [], ["speaker_swap1"], False, "none"),
    ("33", [], ["tone_light"], False, "none"),
    ("34", [], ["wer_light"], False, "none"),
    # Calibration-only disagreements (not used by the frozen eval cases):
    # a subtle combined drift a human flagged but the thresholds miss,
    # and a heavy word-error case a human judged acceptable for its accent.
    ("35", [], ["wer_light", "tone_light"], True, "low"),
    ("36", [], ["wer_heavy"], False, "none"),
]


def _scenario(index: int, spec: tuple[str, list[str], list[str], bool, str]) -> dict:
    suffix, a_t, b_t, human_regression, severity = spec
    topic = TOPICS[index % len(TOPICS)]
    area = AREAS[index % len(AREAS)]
    accent = ACCENTS[index % len(ACCENTS)]
    noise = ["quiet", "street", "office", "cafe"][index % 4]
    overlap = [0, 10, 25, 40][index % 4]
    reference = [{"speaker": s, "text": t} for s, t in topic]
    return {
        "id": f"SC-{suffix}",
        "title": f"{area} scenario {suffix} ({accent}, {noise} noise)",
        "area": area,
        "customer": CUSTOMER,
        "model_family": MODEL_FAMILY,
        "synthetic": True,
        "reference": reference,
        "checkpoints": {
            "a": {
                "checkpoint": CHECKPOINT_A,
                "utterances": _build_output(topic, a_t),
                "metadata": {"accent": accent, "noise": noise, "overlap_pct": overlap},
            },
            "b": {
                "checkpoint": CHECKPOINT_B,
                "utterances": _build_output(topic, b_t),
                "metadata": {"accent": accent, "noise": noise, "overlap_pct": overlap},
            },
        },
        "human_rating": {
            "regression": human_regression,
            "severity": severity,
            "rater": "frozen synthetic human-rating set",
            "synthetic": True,
        },
    }


SCENARIOS: list[dict] = [_scenario(i, spec) for i, spec in enumerate(SPECS)]
BY_ID: dict[str, dict] = {s["id"]: s for s in SCENARIOS}
REQUESTERS = [
    {"id": "REQ-01", "name": "Priya Nair (Evals Lead)"},
    {"id": "REQ-02", "name": "Tom Alvarez (Voice QA)"},
    {"id": "REQ-03", "name": "June Park (Deployment)"},
]
REQUESTER_BY_ID = {r["id"]: r for r in REQUESTERS}


def scenario_copy(scenario_id: str) -> dict:
    return copy.deepcopy(BY_ID[scenario_id])
