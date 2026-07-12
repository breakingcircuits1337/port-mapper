"""Tests for the versioned project manifest and provenance contract."""

import json
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from port_maper.models import (
    SCHEMA_VERSION,
    Claim,
    Classification,
    EvidenceKind,
    EvidenceRecord,
    ProjectManifest,
    ReviewDecision,
    ReviewStatus,
    ScoreDimension,
    SourceKind,
    VisibilityDetected,
    WarningRecord,
    WarningSeverity,
    make_evidence_id,
    make_project_id,
)

NOW = datetime(2026, 7, 12, 12, 0, tzinfo=UTC)
README_HASH = "a" * 64
IMAGE_HASH = "b" * 64


def valid_manifest() -> ProjectManifest:
    readme = EvidenceRecord(
        evidence_id="ev-readme",
        kind=EvidenceKind.README,
        source_kind=SourceKind.LOCAL,
        source_ref="README.md",
        content_sha256=README_HASH,
        byte_count=512,
        observed_at=NOW,
    )
    image = EvidenceRecord(
        evidence_id="ev-screenshot",
        kind=EvidenceKind.IMAGE,
        source_kind=SourceKind.LOCAL,
        source_ref="docs/screenshot.png",
        content_sha256=IMAGE_HASH,
        byte_count=2_048,
        observed_at=NOW,
    )
    return ProjectManifest(
        project_id="local-1234567890abcdef",
        display_name="Example Project",
        source_kind=SourceKind.LOCAL,
        source_ref="example-project",
        visibility_detected=VisibilityDetected.UNKNOWN,
        visibility_decision=ReviewDecision(status=ReviewStatus.NEEDS_REVIEW),
        summary_draft=Claim(
            text="A bounded example project.",
            evidence_ids=("ev-readme",),
            needs_review=False,
        ),
        technologies=(Claim(text="Python", evidence_ids=("ev-readme",), needs_review=False),),
        evidence=(readme, image),
        classifications=(
            Classification(
                label="tooling",
                confidence=0.8,
                reasons=("README describes a command-line tool",),
                evidence_ids=("ev-readme",),
                needs_review=False,
            ),
        ),
        scores=(
            ScoreDimension(
                name="evidence_completeness",
                value=75.0,
                weight=1.0,
                reason="README and screenshot evidence are present.",
                evidence_ids=("ev-readme", "ev-screenshot"),
            ),
        ),
        warnings=(
            WarningRecord(
                code="visibility-unknown",
                severity=WarningSeverity.WARNING,
                message="Visibility requires human review.",
                evidence_id="ev-readme",
            ),
        ),
        screenshot_evidence_ids=("ev-screenshot",),
        created_at=NOW,
        updated_at=NOW,
    )


def test_manifest_round_trips_through_versioned_json() -> None:
    manifest = valid_manifest()

    restored = ProjectManifest.model_validate_json(manifest.model_dump_json())

    assert restored == manifest
    assert restored.schema_version == SCHEMA_VERSION
    assert restored.visibility_detected is VisibilityDetected.UNKNOWN
    assert restored.warnings[0].severity is WarningSeverity.WARNING


def test_manifest_rejects_unsupported_schema_version() -> None:
    payload = valid_manifest().model_dump(mode="json")
    payload["schema_version"] = "2.0"

    with pytest.raises(ValidationError, match="schema_version"):
        ProjectManifest.model_validate_json(json.dumps(payload))


def test_publishable_claim_requires_evidence() -> None:
    with pytest.raises(ValidationError, match="evidence_ids"):
        Claim(text="Unsupported public claim", evidence_ids=(), needs_review=False)


def test_contracts_reject_coerced_primitive_values() -> None:
    evidence_payload = valid_manifest().evidence[0].model_dump()
    evidence_payload["byte_count"] = "512"
    with pytest.raises(ValidationError, match="byte_count"):
        EvidenceRecord.model_validate(evidence_payload)

    with pytest.raises(ValidationError, match="needs_review"):
        Claim.model_validate(
            {
                "text": "Claim",
                "evidence_ids": ("ev-readme",),
                "needs_review": "false",
            }
        )

    with pytest.raises(ValidationError, match="confidence"):
        Classification.model_validate(
            {
                "label": "tooling",
                "confidence": "0.5",
                "reasons": ("reason",),
                "evidence_ids": ("ev-readme",),
                "needs_review": False,
            }
        )


def test_classification_reasons_must_be_nonblank() -> None:
    with pytest.raises(ValidationError, match="reasons cannot be blank"):
        Classification(
            label="tooling",
            confidence=0.5,
            reasons=("",),
            evidence_ids=("ev-readme",),
            needs_review=False,
        )


def test_manifest_rejects_unknown_evidence_reference() -> None:
    payload = valid_manifest().model_dump(mode="json")
    payload["summary_draft"]["evidence_ids"] = ["ev-missing"]

    with pytest.raises(ValidationError, match="unknown evidence IDs: ev-missing"):
        ProjectManifest.model_validate_json(json.dumps(payload))


def test_manifest_rejects_duplicate_evidence_ids() -> None:
    payload = valid_manifest().model_dump(mode="json")
    payload["evidence"].append(payload["evidence"][0])

    with pytest.raises(ValidationError, match="duplicate evidence IDs: ev-readme"):
        ProjectManifest.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize(
    ("field", "nested_field"),
    [
        ("summary_draft", "evidence_ids"),
        ("classifications", "evidence_ids"),
        ("scores", "evidence_ids"),
    ],
)
def test_manifest_rejects_duplicate_evidence_references(
    field: str,
    nested_field: str,
) -> None:
    payload = valid_manifest().model_dump(mode="json")
    target = payload[field]
    if isinstance(target, list):
        target = target[0]
    target[nested_field] = ["ev-readme", "ev-readme"]

    with pytest.raises(ValidationError, match="duplicate evidence references"):
        ProjectManifest.model_validate_json(json.dumps(payload))


def test_manifest_rejects_duplicate_screenshot_references() -> None:
    payload = valid_manifest().model_dump(mode="json")
    payload["screenshot_evidence_ids"] = ["ev-screenshot", "ev-screenshot"]

    with pytest.raises(ValidationError, match="duplicate evidence references"):
        ProjectManifest.model_validate_json(json.dumps(payload))


def test_screenshot_reference_must_point_to_image_evidence() -> None:
    payload = valid_manifest().model_dump(mode="json")
    payload["screenshot_evidence_ids"] = ["ev-readme"]

    with pytest.raises(ValidationError, match="not image evidence: ev-readme"):
        ProjectManifest.model_validate_json(json.dumps(payload))


def test_local_references_cannot_be_absolute_or_escape_root() -> None:
    for unsafe_ref in (
        "/home/user/private/README.md",
        "../outside.txt",
        "C:/Users/name/private.txt",
        "C:\\Users\\name\\private.txt",
        "C:..\\private.txt",
        "D:private.txt",
    ):
        with pytest.raises(ValidationError, match="relative"):
            EvidenceRecord(
                evidence_id="ev-unsafe",
                kind=EvidenceKind.DOCUMENTATION,
                source_kind=SourceKind.LOCAL,
                source_ref=unsafe_ref,
                content_sha256=README_HASH,
                byte_count=1,
                observed_at=NOW,
            )

        payload = valid_manifest().model_dump(mode="json")
        payload["source_ref"] = unsafe_ref
        with pytest.raises(ValidationError, match="relative"):
            ProjectManifest.model_validate_json(json.dumps(payload))


def test_ids_are_deterministic_and_do_not_expose_local_paths() -> None:
    source_identity = "/home/user/Desktop/private-project"

    first_project_id = make_project_id(SourceKind.LOCAL, source_identity)
    second_project_id = make_project_id(SourceKind.LOCAL, source_identity)
    evidence_id = make_evidence_id(first_project_id, "README.md", README_HASH)

    assert first_project_id == second_project_id
    assert first_project_id.startswith("local-")
    assert source_identity not in first_project_id
    assert evidence_id.startswith("ev-")
    assert "README" not in evidence_id
