"""Layered ignore rules and descriptor-anchored path safety."""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Final

from pathspec.gitignore import GitIgnoreSpec

from port_maper.config import ScannerConfig

MAX_IGNORE_FILE_SIZE_BYTES: Final[int] = 64 * 1024


class SkipReason(StrEnum):
    """Stable reason codes for skipped paths and nonfatal warnings."""

    OUTSIDE_ROOT = "outside_root"
    SYMLINK = "symlink"
    MAX_DEPTH = "max_depth"
    BUILTIN_IGNORE = "builtin_ignore"
    GITIGNORE = "gitignore"
    PORT_MAPER_IGNORE = "port_maper_ignore"
    UNREADABLE = "unreadable"
    NON_REGULAR = "non_regular"
    OVERSIZED = "oversized"
    MALFORMED_TEXT = "malformed_text"
    INVALID_IGNORE = "invalid_ignore"
    IGNORE_POLICY_ERROR = "ignore_policy_error"
    MAX_PROJECTS = "max_projects"


@dataclass(frozen=True, slots=True)
class PathDecision:
    """Explain whether a candidate path may be visited."""

    allowed: bool
    relative_path: str
    reason: SkipReason | None = None


@dataclass(frozen=True, slots=True)
class DiscoveryWarning:
    """A nonfatal, export-safe discovery warning."""

    code: SkipReason
    relative_path: str
    message: str


@dataclass(frozen=True, slots=True)
class SafeReadResult:
    """Bounded text-read result that never raises ordinary path errors."""

    text: str | None
    warning: DiscoveryWarning | None = None


@dataclass(frozen=True, slots=True)
class SafeDirectoryEntry:
    """Race-resistant snapshot of one directory entry."""

    name: str
    is_directory: bool
    is_file: bool
    is_symlink: bool


@dataclass(frozen=True, slots=True)
class SafeListResult:
    """Descriptor-anchored directory listing plus sanitized warnings."""

    entries: tuple[SafeDirectoryEntry, ...]
    warning: DiscoveryWarning | None = None
    entry_warnings: tuple[DiscoveryWarning, ...] = ()


@dataclass(frozen=True, slots=True)
class _IgnoreLayer:
    base_relative: PurePosixPath
    reason: SkipReason
    specification: GitIgnoreSpec


def _relative_label(root: Path, candidate: Path) -> str:
    try:
        relative = candidate.relative_to(root)
    except ValueError:
        return "<outside-root>"
    label = relative.as_posix()
    return label if label else "."


def inspect_path(
    root: Path,
    candidate: Path,
    *,
    max_depth: int,
) -> PathDecision:
    """Validate lexical and resolved containment without following symlinks."""
    root_resolved = root.resolve(strict=True)
    candidate_path = candidate if candidate.is_absolute() else root_resolved / candidate

    try:
        lexical_relative = candidate_path.relative_to(root_resolved)
    except ValueError:
        return PathDecision(False, "<outside-root>", SkipReason.OUTSIDE_ROOT)

    if ".." in lexical_relative.parts:
        return PathDecision(False, "<outside-root>", SkipReason.OUTSIDE_ROOT)

    relative_label = _relative_label(root_resolved, candidate_path)
    if len(lexical_relative.parts) > max_depth:
        return PathDecision(False, relative_label, SkipReason.MAX_DEPTH)

    current = root_resolved
    for part in lexical_relative.parts:
        current /= part
        try:
            if current.is_symlink():
                return PathDecision(False, relative_label, SkipReason.SYMLINK)
        except OSError:
            return PathDecision(False, relative_label, SkipReason.UNREADABLE)

    try:
        resolved = candidate_path.resolve(strict=False)
        resolved.relative_to(root_resolved)
    except (OSError, RuntimeError, ValueError):
        return PathDecision(False, "<outside-root>", SkipReason.OUTSIDE_ROOT)

    return PathDecision(True, relative_label)


def warning_from_decision(decision: PathDecision) -> DiscoveryWarning:
    """Convert a rejected path decision into an export-safe warning."""
    reason = decision.reason or SkipReason.UNREADABLE
    messages = {
        SkipReason.OUTSIDE_ROOT: "path resolves outside the approved root",
        SkipReason.SYMLINK: "symbolic links are not followed",
        SkipReason.MAX_DEPTH: "path exceeds the configured depth limit",
        SkipReason.UNREADABLE: "path could not be read safely",
        SkipReason.NON_REGULAR: "path is not a regular file",
        SkipReason.IGNORE_POLICY_ERROR: "ignore policy could not be loaded safely",
    }
    return DiscoveryWarning(
        code=reason,
        relative_path=decision.relative_path,
        message=messages.get(reason, "path was skipped by policy"),
    )


def _directory_flags() -> int:
    flags = os.O_RDONLY
    flags |= getattr(os, "O_DIRECTORY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    return flags


def _open_directory_beneath(root: Path, parts: tuple[str, ...]) -> int:
    """Open a directory by walking no-follow components below an anchored root."""
    descriptor = os.open(root, _directory_flags())
    try:
        for part in parts:
            next_descriptor = os.open(
                part,
                _directory_flags(),
                dir_fd=descriptor,
            )
            os.close(descriptor)
            descriptor = next_descriptor
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def safe_read_text(
    root: Path,
    candidate: Path,
    *,
    max_bytes: int,
    max_depth: int,
) -> SafeReadResult:
    """Read a regular UTF-8 file through root-anchored descriptors with a byte cap."""
    decision = inspect_path(root, candidate, max_depth=max_depth)
    if not decision.allowed:
        return SafeReadResult(None, warning_from_decision(decision))

    relative = PurePosixPath(decision.relative_path)
    if not relative.parts or decision.relative_path == ".":
        return SafeReadResult(
            None,
            warning_from_decision(
                PathDecision(False, decision.relative_path, SkipReason.NON_REGULAR)
            ),
        )

    root_resolved = root.resolve(strict=True)
    try:
        parent_descriptor = _open_directory_beneath(
            root_resolved,
            tuple(relative.parts[:-1]),
        )
    except OSError:
        return SafeReadResult(
            None,
            warning_from_decision(
                PathDecision(False, decision.relative_path, SkipReason.UNREADABLE)
            ),
        )

    file_flags = os.O_RDONLY
    file_flags |= getattr(os, "O_NOFOLLOW", 0)
    file_flags |= getattr(os, "O_NONBLOCK", 0)
    file_flags |= getattr(os, "O_CLOEXEC", 0)
    try:
        descriptor = os.open(
            relative.parts[-1],
            file_flags,
            dir_fd=parent_descriptor,
        )
    except OSError:
        os.close(parent_descriptor)
        return SafeReadResult(
            None,
            warning_from_decision(
                PathDecision(False, decision.relative_path, SkipReason.UNREADABLE)
            ),
        )
    os.close(parent_descriptor)

    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return SafeReadResult(
                None,
                warning_from_decision(
                    PathDecision(
                        False,
                        decision.relative_path,
                        SkipReason.NON_REGULAR,
                    )
                ),
            )

        chunks: list[bytes] = []
        remaining = max_bytes + 1
        while remaining > 0:
            chunk = os.read(descriptor, remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
    except OSError:
        return SafeReadResult(
            None,
            warning_from_decision(
                PathDecision(False, decision.relative_path, SkipReason.UNREADABLE)
            ),
        )
    finally:
        os.close(descriptor)

    if len(raw) > max_bytes:
        return SafeReadResult(
            None,
            DiscoveryWarning(
                code=SkipReason.OVERSIZED,
                relative_path=decision.relative_path,
                message="text file exceeds the configured byte limit",
            ),
        )

    try:
        return SafeReadResult(raw.decode("utf-8"))
    except UnicodeDecodeError:
        return SafeReadResult(
            None,
            DiscoveryWarning(
                code=SkipReason.MALFORMED_TEXT,
                relative_path=decision.relative_path,
                message="text file is not valid UTF-8",
            ),
        )


def safe_list_directory(
    root: Path,
    candidate: Path,
    *,
    max_depth: int,
) -> SafeListResult:
    """List a directory through no-follow descriptors anchored to the root."""
    decision = inspect_path(root, candidate, max_depth=max_depth)
    if not decision.allowed:
        return SafeListResult((), warning_from_decision(decision))

    relative = PurePosixPath(decision.relative_path)
    parts = () if decision.relative_path == "." else tuple(relative.parts)
    try:
        descriptor = _open_directory_beneath(root.resolve(strict=True), parts)
    except OSError:
        return SafeListResult(
            (),
            warning_from_decision(
                PathDecision(False, decision.relative_path, SkipReason.UNREADABLE)
            ),
        )

    entries: list[SafeDirectoryEntry] = []
    warnings: list[DiscoveryWarning] = []
    try:
        if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
            return SafeListResult(
                (),
                warning_from_decision(
                    PathDecision(False, decision.relative_path, SkipReason.UNREADABLE)
                ),
            )
        with os.scandir(descriptor) as iterator:
            for entry in iterator:
                child_label = (
                    entry.name
                    if decision.relative_path == "."
                    else f"{decision.relative_path}/{entry.name}"
                )
                try:
                    entries.append(
                        SafeDirectoryEntry(
                            name=entry.name,
                            is_directory=entry.is_dir(follow_symlinks=False),
                            is_file=entry.is_file(follow_symlinks=False),
                            is_symlink=entry.is_symlink(),
                        )
                    )
                except OSError:
                    warnings.append(
                        DiscoveryWarning(
                            SkipReason.UNREADABLE,
                            child_label,
                            "directory entry could not be inspected safely",
                        )
                    )
    except OSError:
        return SafeListResult(
            (),
            warning_from_decision(
                PathDecision(False, decision.relative_path, SkipReason.UNREADABLE)
            ),
        )
    finally:
        os.close(descriptor)

    return SafeListResult(
        tuple(sorted(entries, key=lambda entry: (entry.name.casefold(), entry.name))),
        entry_warnings=tuple(
            sorted(
                warnings,
                key=lambda warning: (
                    warning.relative_path,
                    warning.code.value,
                    warning.message,
                ),
            )
        ),
    )


class IgnorePolicy:
    """Evaluate built-in, Git, and PORT-MAPER ignore layers deterministically."""

    def __init__(self, root: Path, config: ScannerConfig) -> None:
        self.root = root.resolve(strict=True)
        self.config = config
        self._layer_cache: dict[tuple[Path, SkipReason], _IgnoreLayer | None] = {}
        self._warnings: list[DiscoveryWarning] = []
        self._failed_policy_bases: set[PurePosixPath] = set()

    @property
    def warnings(self) -> tuple[DiscoveryWarning, ...]:
        """Return warnings produced while loading ignore files."""
        return tuple(self._warnings)

    def decide(
        self,
        candidate: Path,
        *,
        is_directory: bool | None = None,
    ) -> PathDecision:
        """Return the effective path decision and stable reason code."""
        boundary = inspect_path(self.root, candidate, max_depth=self.config.max_depth)
        if not boundary.allowed:
            return boundary

        relative = PurePosixPath(boundary.relative_path)
        if any(part in self.config.ignore_directories for part in relative.parts):
            return PathDecision(
                False,
                boundary.relative_path,
                SkipReason.BUILTIN_IGNORE,
            )

        layers = self._layers_for(relative)
        if any(
            base == PurePosixPath(".") or relative == base or base in relative.parents
            for base in self._failed_policy_bases
        ):
            return PathDecision(
                False,
                boundary.relative_path,
                SkipReason.IGNORE_POLICY_ERROR,
            )

        ignored = False
        reason: SkipReason | None = None
        candidate_is_directory = candidate.is_dir() if is_directory is None else is_directory
        for layer in layers:
            try:
                layer_relative = relative.relative_to(layer.base_relative)
            except ValueError:
                continue
            candidate_label = layer_relative.as_posix()
            if candidate_is_directory:
                candidate_label = f"{candidate_label}/"
            result = layer.specification.check_file(candidate_label)
            if result.include is not None:
                ignored = result.include
                reason = layer.reason if ignored else None

        if ignored:
            return PathDecision(False, boundary.relative_path, reason)
        return boundary

    def _layers_for(self, relative: PurePosixPath) -> tuple[_IgnoreLayer, ...]:
        directories: list[PurePosixPath] = [PurePosixPath(".")]
        parent = relative.parent
        if str(parent) != ".":
            current = PurePosixPath(".")
            for part in parent.parts:
                current /= part
                directories.append(current)

        git_layers = [
            layer
            for directory in directories
            if (layer := self._load_layer(directory, SkipReason.GITIGNORE)) is not None
        ]
        policy_layers = [
            layer
            for directory in directories
            if (layer := self._load_layer(directory, SkipReason.PORT_MAPER_IGNORE)) is not None
        ]
        return tuple(git_layers + policy_layers)

    def _record_policy_failure(
        self,
        base_relative: PurePosixPath,
        warning: DiscoveryWarning,
    ) -> None:
        self._failed_policy_bases.add(base_relative)
        self._warnings.append(warning)

    def _load_layer(
        self,
        base_relative: PurePosixPath,
        reason: SkipReason,
    ) -> _IgnoreLayer | None:
        base = self.root if str(base_relative) == "." else self.root / Path(base_relative)
        filename = ".gitignore" if reason is SkipReason.GITIGNORE else ".port-maper-ignore"
        ignore_file = base / filename
        cache_key = (ignore_file, reason)
        if cache_key in self._layer_cache:
            return self._layer_cache[cache_key]

        try:
            ignore_file.lstat()
        except FileNotFoundError:
            self._layer_cache[cache_key] = None
            return None
        except OSError:
            warning = DiscoveryWarning(
                code=SkipReason.UNREADABLE,
                relative_path=_relative_label(self.root, ignore_file),
                message="ignore file could not be inspected safely",
            )
            self._record_policy_failure(base_relative, warning)
            self._layer_cache[cache_key] = None
            return None

        result = safe_read_text(
            self.root,
            ignore_file,
            max_bytes=MAX_IGNORE_FILE_SIZE_BYTES,
            max_depth=self.config.max_depth,
        )
        if result.warning is not None:
            self._record_policy_failure(base_relative, result.warning)
            self._layer_cache[cache_key] = None
            return None

        try:
            specification = GitIgnoreSpec.from_lines((result.text or "").splitlines())
        except (TypeError, ValueError):
            warning = DiscoveryWarning(
                code=SkipReason.INVALID_IGNORE,
                relative_path=_relative_label(self.root, ignore_file),
                message="ignore file contains an invalid pattern",
            )
            self._record_policy_failure(base_relative, warning)
            self._layer_cache[cache_key] = None
            return None

        layer = _IgnoreLayer(base_relative, reason, specification)
        self._layer_cache[cache_key] = layer
        return layer
