"""Deterministic, explainable detection of likely local project roots."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

from port_maper.config import ScannerConfig
from port_maper.discovery.ignores import (
    DiscoveryWarning,
    IgnorePolicy,
    SafeListResult,
    SkipReason,
    warning_from_decision,
)
from port_maper.discovery.ignores import (
    safe_list_directory as _safe_list_directory,
)

MINIMUM_PROJECT_SCORE: Final[int] = 3
MANIFEST_MARKERS: Final[frozenset[str]] = frozenset(
    {
        "Cargo.toml",
        "go.mod",
        "package.json",
        "pom.xml",
        "pyproject.toml",
        "setup.cfg",
        "setup.py",
    }
)
README_MARKERS: Final[frozenset[str]] = frozenset(
    {"README", "README.md", "README.markdown", "README.rst", "README.txt"}
)
SOURCE_DIRECTORIES: Final[frozenset[str]] = frozenset({"app", "lib", "src"})
TEST_DIRECTORIES: Final[frozenset[str]] = frozenset({"test", "tests"})
DOCUMENTATION_DIRECTORIES: Final[frozenset[str]] = frozenset({"doc", "docs"})


def safe_list_directory(
    root: Path,
    candidate: Path,
    *,
    max_depth: int,
) -> SafeListResult:
    """Expose the anchored listing seam used by deterministic discovery."""
    return _safe_list_directory(root, candidate, max_depth=max_depth)


class DetectionReasonCode(StrEnum):
    """Stable codes explaining why a directory looks like a project root."""

    MANIFEST = "manifest"
    STATIC_ENTRYPOINT = "static_entrypoint"
    README = "readme"
    SOURCE_DIRECTORY = "source_directory"
    TEST_DIRECTORY = "test_directory"
    DOCUMENTATION = "documentation"
    VCS_METADATA = "vcs_metadata"


@dataclass(frozen=True, slots=True)
class DetectionReason:
    """One positive project-root signal."""

    code: DetectionReasonCode
    marker: str
    points: int


@dataclass(frozen=True, slots=True)
class ProjectCandidate:
    """A likely project root with an explainable score."""

    relative_path: str
    score: int
    reasons: tuple[DetectionReason, ...]


@dataclass(frozen=True, slots=True)
class DiscoveryReport:
    """Deterministic discovery output without source content."""

    minimum_score: int
    candidates: tuple[ProjectCandidate, ...]
    warnings: tuple[DiscoveryWarning, ...]
    visited_directories: tuple[str, ...]


def _score_directory(
    relative_path: str,
    file_names: set[str],
    directory_names: set[str],
    raw_names: set[str],
) -> ProjectCandidate | None:
    reasons: list[DetectionReason] = []

    manifests = sorted(file_names & MANIFEST_MARKERS)
    if manifests:
        reasons.append(
            DetectionReason(
                DetectionReasonCode.MANIFEST,
                ",".join(manifests),
                5,
            )
        )

    if "index.html" in file_names:
        reasons.append(
            DetectionReason(
                DetectionReasonCode.STATIC_ENTRYPOINT,
                "index.html",
                3,
            )
        )

    readmes = sorted(file_names & README_MARKERS)
    if readmes:
        reasons.append(DetectionReason(DetectionReasonCode.README, readmes[0], 1))

    source_directories = sorted(directory_names & SOURCE_DIRECTORIES)
    if source_directories:
        reasons.append(
            DetectionReason(
                DetectionReasonCode.SOURCE_DIRECTORY,
                source_directories[0],
                1,
            )
        )

    test_directories = sorted(directory_names & TEST_DIRECTORIES)
    if test_directories:
        reasons.append(
            DetectionReason(
                DetectionReasonCode.TEST_DIRECTORY,
                test_directories[0],
                1,
            )
        )

    documentation_directories = sorted(directory_names & DOCUMENTATION_DIRECTORIES)
    if documentation_directories:
        reasons.append(
            DetectionReason(
                DetectionReasonCode.DOCUMENTATION,
                documentation_directories[0],
                2,
            )
        )

    if ".git" in raw_names:
        reasons.append(DetectionReason(DetectionReasonCode.VCS_METADATA, ".git", 2))

    ordered_reasons = tuple(sorted(reasons, key=lambda reason: reason.code.value))
    score = sum(reason.points for reason in ordered_reasons)
    if score < MINIMUM_PROJECT_SCORE:
        return None
    return ProjectCandidate(relative_path, score, ordered_reasons)


def _normalize_warnings(
    warnings: list[DiscoveryWarning],
) -> tuple[DiscoveryWarning, ...]:
    unique = {
        (warning.relative_path, warning.code.value, warning.message): warning
        for warning in warnings
    }
    return tuple(unique[key] for key in sorted(unique))


def discover_project_roots(
    root: Path,
    config: ScannerConfig,
) -> DiscoveryReport:
    """Detect likely projects below one explicit root without reading file content."""
    root_resolved = root.resolve(strict=True)
    policy = IgnorePolicy(root_resolved, config)
    queue: deque[Path] = deque([root_resolved])
    queued_relative: set[str] = {"."}
    candidates: list[ProjectCandidate] = []
    warnings: list[DiscoveryWarning] = []
    visited: set[str] = set()
    reached_project_limit = False

    while queue and not reached_project_limit:
        current = queue.popleft()
        decision = policy.decide(current, is_directory=True)
        if not decision.allowed:
            if decision.reason in {
                SkipReason.IGNORE_POLICY_ERROR,
                SkipReason.MAX_DEPTH,
                SkipReason.OUTSIDE_ROOT,
                SkipReason.SYMLINK,
                SkipReason.UNREADABLE,
            }:
                warnings.append(warning_from_decision(decision))
            continue

        listing = safe_list_directory(
            root_resolved,
            current,
            max_depth=config.max_depth,
        )
        if listing.warning is not None:
            warnings.append(listing.warning)
            continue
        warnings.extend(listing.entry_warnings)

        visited.add(decision.relative_path)
        file_names: set[str] = set()
        directory_names: set[str] = set()
        raw_names = {entry.name for entry in listing.entries if not entry.is_symlink}
        child_directories: list[Path] = []

        for entry in listing.entries:
            child = current / entry.name
            child_decision = policy.decide(
                child,
                is_directory=entry.is_directory,
            )
            if not child_decision.allowed:
                if child_decision.reason in {
                    SkipReason.IGNORE_POLICY_ERROR,
                    SkipReason.MAX_DEPTH,
                    SkipReason.OUTSIDE_ROOT,
                    SkipReason.SYMLINK,
                    SkipReason.UNREADABLE,
                }:
                    warnings.append(warning_from_decision(child_decision))
                continue

            if entry.is_directory:
                directory_names.add(entry.name)
                child_directories.append(child)
            elif entry.is_file:
                file_names.add(entry.name)

        candidate = _score_directory(
            decision.relative_path,
            file_names,
            directory_names,
            raw_names,
        )
        if candidate is not None:
            candidates.append(candidate)
            if len(candidates) >= config.max_projects:
                warnings.append(
                    DiscoveryWarning(
                        SkipReason.MAX_PROJECTS,
                        ".",
                        "project discovery stopped at the configured project limit",
                    )
                )
                reached_project_limit = True
                continue

        for child in sorted(
            child_directories,
            key=lambda path: (path.name.casefold(), path.name),
        ):
            child_relative = child.relative_to(root_resolved).as_posix()
            if child_relative not in queued_relative:
                queued_relative.add(child_relative)
                queue.append(child)

    warnings.extend(policy.warnings)
    return DiscoveryReport(
        minimum_score=MINIMUM_PROJECT_SCORE,
        candidates=tuple(sorted(candidates, key=lambda candidate: candidate.relative_path)),
        warnings=_normalize_warnings(warnings),
        visited_directories=tuple(sorted(visited)),
    )
