import copy
import json

import pytest

from checkpoint_eval.platform_dataset import (
    Dataset,
    DatasetError,
    DatasetRegistry,
    content_hash,
    load_dataset,
)


def _dataset():
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "platform_data" / "visit_notes_v1.json"
    return load_dataset(path), path


def test_checked_in_dataset_shape():
    dataset, _ = _dataset()
    assert dataset.dataset_id == "visit-notes"
    assert dataset.version == "1.0.0"
    assert len(dataset.cases) == 30
    assert dataset.case_ids == [f"VD-{i:02d}" for i in range(1, 31)]
    assert dataset.hash == content_hash(dataset.cases)
    phenomena = [c["phenomenon"] for c in dataset.cases]
    assert phenomena.count("corrected_statement") >= 3
    assert phenomena.count("omission_prone") >= 3
    assert phenomena.count("unsupported_prone") >= 3


def test_evidence_excerpts_are_verbatim():
    dataset, _ = _dataset()
    for case in dataset.cases:
        for fact in case["required_facts"]:
            assert fact["evidence_excerpt"] in case["transcript"]


def test_hash_mismatch_rejected(tmp_path):
    dataset, _ = _dataset()
    payload = {
        "dataset_id": dataset.dataset_id,
        "version": dataset.version,
        "content_hash": "0" * 64,
        "cases": dataset.cases,
    }
    path = tmp_path / "tampered.json"
    path.write_text(json.dumps(payload))
    with pytest.raises(DatasetError, match="hash mismatch"):
        load_dataset(path)


def test_registry_immutability():
    dataset, _ = _dataset()
    registry = DatasetRegistry()
    registry.register(dataset)
    # Same content again is fine (idempotent).
    registry.register(dataset)
    changed = copy.deepcopy(dataset.cases)
    changed[0]["required_facts"][0]["text"] = "altered label"
    other = Dataset(dataset_id=dataset.dataset_id, version=dataset.version, cases=changed)
    assert other.hash != dataset.hash
    with pytest.raises(DatasetError, match="new version"):
        registry.register(other)


def test_changed_content_needs_new_version():
    dataset, _ = _dataset()
    registry = DatasetRegistry()
    registry.register(dataset)
    changed = copy.deepcopy(dataset.cases)
    changed[0]["transcript"] += " Patient: One more detail."
    changed[0]["required_facts"].append(
        {
            "fact_id": "VD-01-F9",
            "text": "One more detail",
            "evidence_excerpt": "One more detail",
        }
    )
    v2 = Dataset(dataset_id=dataset.dataset_id, version="1.1.0", cases=changed)
    registry.register(v2)
    assert registry.versions("visit-notes") == ["1.0.0", "1.1.0"]
    assert registry.get("visit-notes", "1.1.0").hash == v2.hash


def test_missing_file_and_bad_case_rejected(tmp_path):
    with pytest.raises(DatasetError):
        load_dataset(tmp_path / "nope.json")
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "dataset_id": "x",
                "version": "1",
                "cases": [{"id": "C1", "transcript": "hello", "required_facts": []}],
            }
        )
    )
    with pytest.raises(DatasetError):
        load_dataset(path)
