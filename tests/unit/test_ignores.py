"""Tests for layered ignore rules and resolved path boundaries."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

import pytest

from port_maper.config import ScannerConfig
from port_maper.discovery.ignores import IgnorePolicy, SkipReason, safe_read_text

FIXTURE_TEMPLATE = Path(__file__).parents[1] / "fixtures" / "local_projects" / "path_safety"


@pytest.fixture
def fixture_root(tmp_path: Path) -> Path:
    """Materialize ignored paths without relying on ignored tracked files."""
    root = shutil.copytree(
        FIXTURE_TEMPLATE,
        tmp_path / "path_safety",
        symlinks=True,
    )
    (root / "ignored-by-git.fixture").rename(root / "ignored-by-git")
    (root / "nested" / "ignored-child.fixture").rename(root / "nested" / "ignored-child")
    (root / "drop.tmp.fixture").rename(root / "drop.tmp")
    (tmp_path / "outside.txt").write_text("outside fixture sentinel\n")
    return root


def test_root_and_nested_ignore_layers_report_reason_codes(fixture_root: Path) -> None:
    policy = IgnorePolicy(fixture_root, ScannerConfig())

    expected = {
        "ignored-by-git": SkipReason.GITIGNORE,
        "private": SkipReason.PORT_MAPER_IGNORE,
        "nested/ignored-child": SkipReason.GITIGNORE,
        "nested/policy-child": SkipReason.PORT_MAPER_IGNORE,
        "node_modules": SkipReason.BUILTIN_IGNORE,
    }

    for relative_path, reason in expected.items():
        decision = policy.decide(fixture_root / relative_path)
        assert decision.allowed is False
        assert decision.reason is reason
        assert decision.relative_path == relative_path


def test_gitignore_negation_keeps_explicit_file(fixture_root: Path) -> None:
    policy = IgnorePolicy(fixture_root, ScannerConfig())

    dropped = policy.decide(fixture_root / "drop.tmp")
    kept = policy.decide(fixture_root / "keep.tmp")

    assert dropped.allowed is False
    assert dropped.reason is SkipReason.GITIGNORE
    assert kept.allowed is True
    assert kept.reason is None


def test_symlink_escape_and_loop_are_skipped_without_resolution(
    fixture_root: Path,
) -> None:
    policy = IgnorePolicy(fixture_root, ScannerConfig())

    for relative_path in ("escape-link", "loop-link"):
        decision = policy.decide(fixture_root / relative_path)
        assert decision.allowed is False
        assert decision.reason is SkipReason.SYMLINK
        assert decision.relative_path == relative_path


def test_outside_root_and_excess_depth_are_rejected(fixture_root: Path) -> None:
    policy = IgnorePolicy(fixture_root, ScannerConfig(max_depth=2))

    outside = policy.decide(fixture_root.parent / "outside.txt")
    too_deep = policy.decide(fixture_root / "visible" / "deep" / "file.txt")

    assert outside.allowed is False
    assert outside.reason is SkipReason.OUTSIDE_ROOT
    assert outside.relative_path == "<outside-root>"
    assert too_deep.allowed is False
    assert too_deep.reason is SkipReason.MAX_DEPTH


def test_safe_read_returns_expected_text(fixture_root: Path) -> None:
    result = safe_read_text(
        fixture_root,
        fixture_root / "visible" / "README.md",
        max_bytes=4_096,
        max_depth=8,
    )

    assert result.text == "# Visible fixture\n"
    assert result.warning is None


def test_unreadable_policy_file_fails_closed(
    fixture_root: Path,
    monkeypatch: Any,
) -> None:
    real_open = os.open

    def deny_policy(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *args: Any,
        **kwargs: Any,
    ) -> int:
        if Path(os.fsdecode(path)).name == ".port-maper-ignore":
            raise PermissionError("synthetic denial")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", deny_policy)
    policy = IgnorePolicy(fixture_root, ScannerConfig())

    decision = policy.decide(fixture_root / "visible", is_directory=True)

    assert decision.allowed is False
    assert decision.reason is SkipReason.IGNORE_POLICY_ERROR
    assert any(warning.code is SkipReason.UNREADABLE for warning in policy.warnings)


def test_safe_read_returns_structured_warning_on_permission_error(
    fixture_root: Path,
    monkeypatch: Any,
) -> None:
    target = fixture_root / "visible" / "README.md"
    real_open = os.open

    def deny_target(
        path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
        *args: Any,
        **kwargs: Any,
    ) -> int:
        if Path(os.fsdecode(path)).name == target.name:
            raise PermissionError("synthetic denial")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(os, "open", deny_target)

    result = safe_read_text(
        fixture_root,
        target,
        max_bytes=4_096,
        max_depth=8,
    )

    assert result.text is None
    assert result.warning is not None
    assert result.warning.code is SkipReason.UNREADABLE
    assert result.warning.relative_path == "visible/README.md"
    assert "synthetic denial" not in result.warning.message


def test_safe_read_rejects_non_regular_file_without_blocking(fixture_root: Path) -> None:
    fifo = fixture_root / "visible" / "fixture.pipe"
    os.mkfifo(fifo)

    result = safe_read_text(
        fixture_root,
        fifo,
        max_bytes=4_096,
        max_depth=8,
    )

    assert result.text is None
    assert result.warning is not None
    assert result.warning.code is SkipReason.NON_REGULAR


def test_safe_read_never_reads_symlink_or_outside_path(fixture_root: Path) -> None:
    for target, reason in (
        (fixture_root / "escape-link", SkipReason.SYMLINK),
        (fixture_root.parent / "outside.txt", SkipReason.OUTSIDE_ROOT),
    ):
        result = safe_read_text(
            fixture_root,
            target,
            max_bytes=4_096,
            max_depth=8,
        )
        assert result.text is None
        assert result.warning is not None
        assert result.warning.code is reason
