"""Versioned data contracts for project evidence and portfolio manifests."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from hashlib import sha256
from pathlib import PurePosixPath, PureWindowsPath
from typing import Final, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SCHEMA_VERSION: Final = "1.0"
SHA256_PATTERN: Final = r"^[0-9a-f]{64}$"
IDENTIFIER_PATTERN: Final = r"^[a-z0-9][a-z0-9._-]{1,127}$"


class ContractModel(BaseModel):
    """Base class for immutable, strict manifest contract objects."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


def _require_relative_local_ref(source_kind: SourceKind, source_ref: str) -> None:
    """Reject local absolute paths and parent escapes before they reach exports."""
    if source_kind is not SourceKind.LOCAL:
        return

    normalized = source_ref.replace("\\", "/")
    posix_path = PurePosixPath(normalized)
    windows_path = PureWindowsPath(source_ref)
    if (
        posix_path.is_absolute()
        or windows_path.is_absolute()
        or bool(windows_path.drive)
        or bool(windows_path.root)
        or ".." in posix_path.parts
        or ".." in windows_path.parts
    ):
        raise ValueError("local source_ref must be a relative path within the project root")


def _require_unique_references(value: tuple[str, ...]) -> tuple[str, ...]:
    """Reject repeated IDs inside one provenance-reference field."""
    seen: set[str] = set()
    duplicates: set[str] = set()
    for evidence_id in value:
        if evidence_id in seen:
            duplicates.add(evidence_id)
        seen.add(evidence_id)
    if duplicates:
        names = ", ".join(sorted(duplicates))
        raise ValueError(f"duplicate evidence references: {names}")
    return value


class SourceKind(StrEnum):
    """Supported origins for project observations."""

    LOCAL = "local"
    GITHUB = "github"


class EvidenceKind(StrEnum):
    """Kinds of bounded evidence that may support portfolio claims."""

    README = "readme"
    LICENSE = "license"
    TEST = "test"
    DOCUMENTATION = "documentation"
    IMAGE = "image"
    MANIFEST = "manifest"
    REPOSITORY_METADATA = "repository_metadata"
    SOURCE = "source"


class VisibilityDetected(StrEnum):
    """Visibility inferred from a source adapter, never a publication decision."""

    PUBLIC = "public"
    PRIVATE = "private"
    UNKNOWN = "unknown"


class ReviewStatus(StrEnum):
    """Human review outcomes used by the later publication gate."""

    NEEDS_REVIEW = "needs_review"
    APPROVED_PUBLIC = "approved_public"
    APPROVED_REDACTED = "approved_redacted"
    PRIVATE = "private"
    EXCLUDE = "exclude"


class WarningSeverity(StrEnum):
    """Severity levels for bounded scan and validation warnings."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class EvidenceRecord(ContractModel):
    """A bounded observation with provenance but without copied source content."""

    evidence_id: str = Field(pattern=IDENTIFIER_PATTERN)
    kind: EvidenceKind
    source_kind: SourceKind
    source_ref: str = Field(min_length=1, max_length=2_048)
    content_sha256: str = Field(pattern=SHA256_PATTERN)
    byte_count: int = Field(ge=0)
    observed_at: datetime

    @field_validator("observed_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Keep serialized timestamps unambiguous."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must include a timezone")
        return value

    @model_validator(mode="after")
    def keep_local_references_relative(self) -> Self:
        """Prevent local absolute paths or parent escapes from entering manifests."""
        _require_relative_local_ref(self.source_kind, self.source_ref)
        return self


class Claim(ContractModel):
    """Draft portfolio prose tied to evidence or explicitly held for review."""

    text: str = Field(min_length=1, max_length=10_000)
    evidence_ids: tuple[str, ...] = ()
    needs_review: bool = True

    @field_validator("evidence_ids")
    @classmethod
    def require_unique_evidence_ids(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Reject repeated provenance references within one claim."""
        return _require_unique_references(value)

    @model_validator(mode="after")
    def require_evidence_or_review(self) -> Self:
        """Block evidence-free claims from being marked publication-ready."""
        if not self.evidence_ids and not self.needs_review:
            raise ValueError("evidence_ids are required when needs_review is false")
        return self


class Classification(ContractModel):
    """An explainable project classification suggestion."""

    label: str = Field(min_length=1, max_length=100)
    confidence: float = Field(ge=0.0, le=1.0)
    reasons: tuple[str, ...] = Field(min_length=1)
    evidence_ids: tuple[str, ...] = ()
    needs_review: bool = True

    @field_validator("reasons")
    @classmethod
    def require_nonblank_reasons(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Keep explanations useful and bounded."""
        if any(not reason.strip() or len(reason) > 2_000 for reason in value):
            raise ValueError("classification reasons cannot be blank or exceed 2000 characters")
        return value

    @field_validator("evidence_ids")
    @classmethod
    def require_unique_evidence_ids(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Reject repeated provenance references within one classification."""
        return _require_unique_references(value)

    @model_validator(mode="after")
    def require_evidence_or_review(self) -> Self:
        """Block unsupported classifications from appearing settled."""
        if not self.evidence_ids and not self.needs_review:
            raise ValueError("evidence_ids are required when needs_review is false")
        return self


class ScoreDimension(ContractModel):
    """One transparent score component, not an opaque total."""

    name: str = Field(min_length=1, max_length=100)
    value: float = Field(ge=0.0, le=100.0)
    weight: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1, max_length=2_000)
    evidence_ids: tuple[str, ...] = ()

    @field_validator("evidence_ids")
    @classmethod
    def require_unique_evidence_ids(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Reject repeated provenance references within one score component."""
        return _require_unique_references(value)


class WarningRecord(ContractModel):
    """A structured warning that never stores raw secret material."""

    code: str = Field(pattern=IDENTIFIER_PATTERN)
    severity: WarningSeverity
    message: str = Field(min_length=1, max_length=2_000)
    evidence_id: str | None = None


class ReviewDecision(ContractModel):
    """A durable human visibility decision for a specific evidence state."""

    status: ReviewStatus = ReviewStatus.NEEDS_REVIEW
    evidence_digest: str | None = Field(default=None, pattern=SHA256_PATTERN)
    reviewer: str | None = Field(default=None, min_length=1, max_length=200)
    reason: str | None = Field(default=None, min_length=1, max_length=2_000)
    reviewed_at: datetime | None = None

    @field_validator("reviewed_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        """Keep review timestamps unambiguous when supplied."""
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("reviewed_at must include a timezone")
        return value


class ProjectManifest(ContractModel):
    """Canonical schema exchanged by every future PORT-MAPER pipeline stage."""

    schema_version: Literal["1.0"] = "1.0"
    project_id: str = Field(pattern=IDENTIFIER_PATTERN)
    display_name: str = Field(min_length=1, max_length=300)
    source_kind: SourceKind
    source_ref: str = Field(min_length=1, max_length=2_048)
    visibility_detected: VisibilityDetected = VisibilityDetected.UNKNOWN
    visibility_decision: ReviewDecision = Field(default_factory=ReviewDecision)
    summary_draft: Claim | None = None
    technologies: tuple[Claim, ...] = ()
    evidence: tuple[EvidenceRecord, ...] = ()
    classifications: tuple[Classification, ...] = ()
    scores: tuple[ScoreDimension, ...] = ()
    warnings: tuple[WarningRecord, ...] = ()
    screenshot_evidence_ids: tuple[str, ...] = ()
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        """Keep lifecycle timestamps unambiguous."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("manifest timestamps must include a timezone")
        return value

    @field_validator("screenshot_evidence_ids")
    @classmethod
    def require_unique_screenshot_ids(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        """Reject repeated screenshot provenance references."""
        return _require_unique_references(value)

    @model_validator(mode="after")
    def validate_provenance_graph(self) -> Self:
        """Reject unsafe paths and invalid evidence graph relationships."""
        _require_relative_local_ref(self.source_kind, self.source_ref)

        evidence_by_id: dict[str, EvidenceRecord] = {}
        duplicates: set[str] = set()
        for record in self.evidence:
            if record.evidence_id in evidence_by_id:
                duplicates.add(record.evidence_id)
            evidence_by_id[record.evidence_id] = record

        if duplicates:
            names = ", ".join(sorted(duplicates))
            raise ValueError(f"duplicate evidence IDs: {names}")

        referenced_ids: set[str] = set(self.screenshot_evidence_ids)
        if self.summary_draft is not None:
            referenced_ids.update(self.summary_draft.evidence_ids)
        for claim in self.technologies:
            referenced_ids.update(claim.evidence_ids)
        for classification in self.classifications:
            referenced_ids.update(classification.evidence_ids)
        for score in self.scores:
            referenced_ids.update(score.evidence_ids)
        for warning in self.warnings:
            if warning.evidence_id is not None:
                referenced_ids.add(warning.evidence_id)

        unknown = referenced_ids - evidence_by_id.keys()
        if unknown:
            names = ", ".join(sorted(unknown))
            raise ValueError(f"unknown evidence IDs: {names}")

        non_images = {
            evidence_id
            for evidence_id in self.screenshot_evidence_ids
            if evidence_by_id[evidence_id].kind is not EvidenceKind.IMAGE
        }
        if non_images:
            names = ", ".join(sorted(non_images))
            raise ValueError(f"screenshot references are not image evidence: {names}")

        if self.updated_at < self.created_at:
            raise ValueError("updated_at cannot be earlier than created_at")

        return self


def make_project_id(source_kind: SourceKind, source_identity: str) -> str:
    """Create a stable project ID without embedding a local path or account URL."""
    normalized_identity = source_identity.strip().replace("\\", "/").rstrip("/")
    if not normalized_identity:
        raise ValueError("source_identity cannot be empty")
    digest = sha256(f"{source_kind.value}\0{normalized_identity}".encode()).hexdigest()[:20]
    return f"{source_kind.value}-{digest}"


def make_evidence_id(project_id: str, source_ref: str, content_sha256: str) -> str:
    """Create a stable evidence ID without embedding a file or URL reference."""
    if not project_id.strip() or not source_ref.strip():
        raise ValueError("project_id and source_ref cannot be empty")
    if len(content_sha256) != 64 or any(
        character not in "0123456789abcdef" for character in content_sha256
    ):
        raise ValueError("content_sha256 must be a lowercase SHA-256 digest")
    digest = sha256(f"{project_id}\0{source_ref}\0{content_sha256}".encode()).hexdigest()[:24]
    return f"ev-{digest}"
