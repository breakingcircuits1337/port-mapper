"""Tests for deterministic, explainable project-root detection."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

import pytest

from port_maper.config import ScannerConfig
from port_maper.discovery import detector as detector_module
from port_maper.discovery.detector import DetectionReasonCode, discover_project_roots
from port_maper.discovery.ignores import SkipReason

FIXTURE_TEMPLATE = Path(__file__).parents[1] / "fixtures" / "local_projects" / "detection"


@pytest.fixture
def fixture_root(tmp_path: Path) -> Path:
    """Materialize generated and VCS marker paths only in an isolated temp tree."""
    root = shutil.copytree(
        FIXTURE_TEMPLATE,
        tmp_path / "detection",
        symlinks=True,
    )
    (root / "generated.fixture").rename(root / "generated")
    (root / "vcs_project" / ".git.fixture").rename(root / "vcs_project" / ".git")
    return root


def test_fixture_projects_are_detected_with_explainable_reasons(
    fixture_root: Path,
) -> None:
    report = discover_project_roots(fixture_root, ScannerConfig())

    candidates = {candidate.relative_path: candidate for candidate in report.candidates}
    assert set(candidates) == {
        "docs_project",
        "node_project",
        "python_project",
        "rust_project",
        "static_site",
        "unreadable_project",
        "vcs_project",
    }

    expected_reason = {
        "docs_project": DetectionReasonCode.DOCUMENTATION,
        "node_project": DetectionReasonCode.MANIFEST,
        "python_project": DetectionReasonCode.MANIFEST,
        "rust_project": DetectionReasonCode.MANIFEST,
        "static_site": DetectionReasonCode.STATIC_ENTRYPOINT,
        "unreadable_project": DetectionReasonCode.MANIFEST,
        "vcs_project": DetectionReasonCode.VCS_METADATA,
    }
    for relative_path, reason_code in expected_reason.items():
        candidate = candidates[relative_path]
        assert candidate.score >= report.minimum_score
        assert candidate.reasons
        assert reason_code in {reason.code for reason in candidate.reasons}
        assert all(reason.points > 0 for reason in candidate.reasons)


def test_ordinary_generated_dependency_and_alias_paths_are_not_projects(
    fixture_root: Path,
) -> None:
    report = discover_project_roots(fixture_root, ScannerConfig())
    candidate_paths = {candidate.relative_path for candidate in report.candidates}

    assert "unknown_folder" not in candidate_paths
    assert not any("generated" in path for path in candidate_paths)
    assert not any("node_modules" in path for path in candidate_paths)
    assert "python-alias" not in candidate_paths


def test_discovery_is_deterministic(fixture_root: Path) -> None:
    first = discover_project_roots(fixture_root, ScannerConfig())
    second = discover_project_roots(fixture_root, ScannerConfig())

    assert first == second
    assert tuple(candidate.relative_path for candidate in first.candidates) == tuple(
        sorted(candidate.relative_path for candidate in first.candidates)
    )
    assert first.visited_directories == tuple(sorted(first.visited_directories))


def test_case_collisions_have_total_order_at_project_limit(
    fixture_root: Path,
) -> None:
    for name in ("CaseProject", "caseproject"):
        project = fixture_root / name
        project.mkdir()
        (project / "package.json").write_text("{}\n")

    report = discover_project_roots(fixture_root, ScannerConfig(max_projects=1))

    assert tuple(candidate.relative_path for candidate in report.candidates) == ("CaseProject",)


def test_ignored_directories_are_never_visited(
    fixture_root: Path,
    monkeypatch: Any,
) -> None:
    real_list_directory = detector_module.safe_list_directory
    forbidden_names = {"generated", "ignored_project", "node_modules"}

    def guarded_list_directory(
        root: Path,
        candidate: Path,
        *,
        max_depth: int,
    ) -> Any:
        assert not forbidden_names.intersection(candidate.parts)
        return real_list_directory(root, candidate, max_depth=max_depth)

    monkeypatch.setattr(
        detector_module,
        "safe_list_directory",
        guarded_list_directory,
    )

    report = discover_project_roots(fixture_root, ScannerConfig())

    assert report.candidates
    assert not any(
        forbidden_names.intersection(Path(path).parts) for path in report.visited_directories
    )


def test_unreadable_directory_warns_and_discovery_continues(
    fixture_root: Path,
    monkeypatch: Any,
) -> None:
    real_open = os.open

    def deny_directory(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *args: Any,
        **kwargs: Any,
    ) -> int:
        if Path(os.fsdecode(path)).name == "unreadable_project":
            raise PermissionError("synthetic denial")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", deny_directory)

    report = discover_project_roots(fixture_root, ScannerConfig())

    assert "python_project" in {candidate.relative_path for candidate in report.candidates}
    assert "unreadable_project" not in {candidate.relative_path for candidate in report.candidates}
    warning = next(
        warning for warning in report.warnings if warning.relative_path == "unreadable_project"
    )
    assert warning.code is SkipReason.UNREADABLE
    assert "synthetic denial" not in warning.message


def test_directory_swap_cannot_escape_descriptor_anchored_traversal(
    fixture_root: Path,
    monkeypatch: Any,
) -> None:
    target = fixture_root / "unknown_folder"
    backup = fixture_root / "unknown_folder.original"
    outside = fixture_root.parent / "outside_project"
    outside.mkdir()
    (outside / "package.json").write_text("{}\n")
    real_open = os.open
    swapped = False

    def swap_before_open(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *args: Any,
        **kwargs: Any,
    ) -> int:
        nonlocal swapped
        if (
            not swapped
            and os.fsdecode(path) == "unknown_folder"
            and kwargs.get("dir_fd") is not None
        ):
            target.rename(backup)
            target.symlink_to(outside, target_is_directory=True)
            swapped = True
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", swap_before_open)

    report = discover_project_roots(fixture_root, ScannerConfig())

    assert swapped is True
    assert "outside_project" not in {candidate.relative_path for candidate in report.candidates}
    assert "unknown_folder" not in report.visited_directories
    assert any(warning.relative_path == "unknown_folder" for warning in report.warnings)


def test_max_projects_stops_discovery_with_warning(fixture_root: Path) -> None:
    report = discover_project_roots(fixture_root, ScannerConfig(max_projects=2))

    assert len(report.candidates) == 2
    assert any(warning.code is SkipReason.MAX_PROJECTS for warning in report.warnings)
