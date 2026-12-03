"""Versioned evaluation-dataset registry for the platform layer.

A registered dataset has a stable ``dataset_id``, a ``version``, a
``content_hash`` (sha256 over the canonical JSON of its cases) and stable
case IDs. Registration is immutable: registering different content under
an existing ``(dataset_id, version)`` raises :class:`DatasetError`.
Changed cases or labels must be published as a new version.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path


class DatasetError(ValueError):
    """Raised for any invalid, tampered or conflicting dataset."""


def canonical_cases_json(cases: list[dict]) -> str:
    """Canonical JSON of the case list (sorted keys, compact separators)."""
    return json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_hash(cases: list[dict]) -> str:
    return hashlib.sha256(canonical_cases_json(cases).encode("utf-8")).hexdigest()


@dataclass
class Dataset:
    dataset_id: str
    version: str
    cases: list[dict]
    synthetic: bool = True
    description: str = ""
    hash: str = field(default="")

    def __post_init__(self) -> None:
        if not self.hash:
            self.hash = content_hash(self.cases)

    @property
    def case_ids(self) -> list[str]:
        return [case["id"] for case in self.cases]

    def case(self, case_id: str) -> dict:
        for case in self.cases:
            if case["id"] == case_id:
                return case
        raise DatasetError(f"unknown case id: {case_id}")


def _validate_cases(cases: list[dict]) -> None:
    if not cases:
        raise DatasetError("dataset has no cases")
    seen: set[str] = set()
    for case in cases:
        case_id = case.get("id")
        if not case_id or not isinstance(case_id, str):
            raise DatasetError(f"case missing a string id: {case!r}")
        if case_id in seen:
            raise DatasetError(f"duplicate case id: {case_id}")
        seen.add(case_id)
        transcript = case.get("transcript")
        if not transcript or not isinstance(transcript, str):
            raise DatasetError(f"case {case_id}: transcript must be a non-empty string")
        facts = case.get("required_facts")
        if not facts:
            raise DatasetError(f"case {case_id}: required_facts must be a non-empty list")
        fact_ids: set[str] = set()
        for fact in facts:
            fact_id = fact.get("fact_id")
            if not fact_id or fact_id in fact_ids:
                raise DatasetError(f"case {case_id}: bad or duplicate fact_id {fact_id!r}")
            fact_ids.add(fact_id)
            if not fact.get("text"):
                raise DatasetError(f"case {case_id} fact {fact_id}: text is required")
            excerpt = fact.get("evidence_excerpt")
            if not excerpt or excerpt not in transcript:
                raise DatasetError(
                    f"case {case_id} fact {fact_id}: evidence_excerpt must be a verbatim "
                    "substring of the transcript"
                )


def load_dataset(path: str | Path, expected_hash: str | None = None) -> Dataset:
    """Load a dataset JSON file, validate it and verify its content hash.

    The file may carry a ``content_hash`` field; when present (or when
    ``expected_hash`` is given) the computed hash must match, otherwise a
    :class:`DatasetError` is raised — a registered version is immutable,
    so any edit without a version bump is tampering.
    """
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DatasetError(f"dataset file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise DatasetError(f"dataset file is not valid JSON: {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise DatasetError("dataset file must be a JSON object")
    dataset_id = raw.get("dataset_id")
    version = raw.get("version")
    cases = raw.get("cases")
    if not dataset_id or not version or not isinstance(cases, list):
        raise DatasetError("dataset file needs dataset_id, version and a cases list")
    _validate_cases(cases)
    computed = content_hash(cases)
    declared = raw.get("content_hash") or expected_hash
    if declared and declared != computed:
        raise DatasetError(
            f"content hash mismatch for {dataset_id} v{version}: "
            f"declared {declared}, computed {computed}"
        )
    return Dataset(
        dataset_id=dataset_id,
        version=version,
        cases=cases,
        synthetic=bool(raw.get("synthetic", True)),
        description=str(raw.get("description", "")),
        hash=computed,
    )


class DatasetRegistry:
    """In-memory registry enforcing (dataset_id, version) immutability."""

    def __init__(self) -> None:
        self._datasets: dict[tuple[str, str], Dataset] = {}

    def register(self, dataset: Dataset) -> Dataset:
        key = (dataset.dataset_id, dataset.version)
        existing = self._datasets.get(key)
        if existing is not None:
            if existing.hash != dataset.hash:
                raise DatasetError(
                    f"dataset {dataset.dataset_id} v{dataset.version} is already "
                    "registered with different content; publish a new version instead"
                )
            return existing
        self._datasets[key] = dataset
        return dataset

    def get(self, dataset_id: str, version: str) -> Dataset:
        try:
            return self._datasets[(dataset_id, version)]
        except KeyError as exc:
            raise DatasetError(f"dataset not registered: {dataset_id} v{version}") from exc

    def versions(self, dataset_id: str) -> list[str]:
        return sorted(v for (d, v) in self._datasets if d == dataset_id)
