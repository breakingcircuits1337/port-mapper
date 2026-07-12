"""Typed, fail-closed configuration for future PORT-MAPER scans."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DEFAULT_IGNORED_DIRECTORIES: Final[frozenset[str]] = frozenset(
    {
        ".git",
        ".hg",
        ".mypy_cache",
        ".nox",
        ".port-maper",
        ".pytest_cache",
        ".ruff_cache",
        ".svn",
        ".tox",
        ".venv",
        "__pycache__",
        "build",
        "dist",
        "node_modules",
        "target",
        "vendor",
        "venv",
    }
)

DEFAULT_TEXT_EXTENSIONS: Final[frozenset[str]] = frozenset(
    {
        ".bash",
        ".c",
        ".cpp",
        ".cs",
        ".css",
        ".fish",
        ".go",
        ".h",
        ".hpp",
        ".html",
        ".java",
        ".js",
        ".json",
        ".jsx",
        ".kt",
        ".kts",
        ".md",
        ".markdown",
        ".php",
        ".py",
        ".rb",
        ".rs",
        ".rst",
        ".scss",
        ".sh",
        ".sql",
        ".toml",
        ".ts",
        ".tsx",
        ".txt",
        ".xml",
        ".yaml",
        ".yml",
        ".zsh",
    }
)

DEFAULT_IMAGE_EXTENSIONS: Final[frozenset[str]] = frozenset(
    {".gif", ".jpeg", ".jpg", ".png", ".webp"}
)

HARD_MAX_FILE_SIZE_BYTES: Final[int] = 2 * 1024 * 1024
HARD_MAX_DEPTH: Final[int] = 32
HARD_MAX_PROJECTS: Final[int] = 1_000
MAX_CONFIG_FILE_SIZE_BYTES: Final[int] = 64 * 1024

DEFAULT_MAX_FILE_SIZE_BYTES: Final[int] = 1024 * 1024
DEFAULT_MAX_DEPTH: Final[int] = 8
DEFAULT_MAX_PROJECTS: Final[int] = 250


class ScannerConfig(BaseModel):
    """Effective scanner policy with non-disableable critical guards."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    ignore_directories: frozenset[str] = DEFAULT_IGNORED_DIRECTORIES
    allowed_text_extensions: frozenset[str] = DEFAULT_TEXT_EXTENSIONS
    allowed_image_extensions: frozenset[str] = DEFAULT_IMAGE_EXTENSIONS
    max_file_size_bytes: int = Field(
        default=DEFAULT_MAX_FILE_SIZE_BYTES,
        ge=1,
        le=HARD_MAX_FILE_SIZE_BYTES,
    )
    max_depth: int = Field(default=DEFAULT_MAX_DEPTH, ge=1, le=HARD_MAX_DEPTH)
    max_projects: int = Field(default=DEFAULT_MAX_PROJECTS, ge=1, le=HARD_MAX_PROJECTS)
    follow_symlinks: Literal[False] = False
    secret_detection_enabled: Literal[True] = True
    enforce_root_boundary: Literal[True] = True

    @field_validator("ignore_directories")
    @classmethod
    def preserve_mandatory_ignores(cls, value: frozenset[str]) -> frozenset[str]:
        """Prevent direct model construction from dropping mandatory ignores."""
        missing = DEFAULT_IGNORED_DIRECTORIES - value
        if missing:
            missing_names = ", ".join(sorted(missing))
            raise ValueError(f"mandatory ignore directories are missing: {missing_names}")
        return value

    @field_validator("allowed_text_extensions")
    @classmethod
    def restrict_text_extensions(cls, value: frozenset[str]) -> frozenset[str]:
        """Allow project configuration to narrow, but not broaden, text types."""
        unsupported = value - DEFAULT_TEXT_EXTENSIONS
        if unsupported:
            raise ValueError(
                "configured text extensions must be a subset of the built-in allowlist"
            )
        return value

    @field_validator("allowed_image_extensions")
    @classmethod
    def restrict_image_extensions(cls, value: frozenset[str]) -> frozenset[str]:
        """Allow project configuration to narrow, but not broaden, image types."""
        unsupported = value - DEFAULT_IMAGE_EXTENSIONS
        if unsupported:
            raise ValueError(
                "configured image extensions must be a subset of the built-in allowlist"
            )
        return value


def load_config(path: Path | None = None) -> ScannerConfig:
    """Load a bounded TOML scanner policy or return fail-closed defaults."""
    if path is None:
        return ScannerConfig()

    with path.open("rb") as config_file:
        raw_config = config_file.read(MAX_CONFIG_FILE_SIZE_BYTES + 1)
    if len(raw_config) > MAX_CONFIG_FILE_SIZE_BYTES:
        raise ValueError(f"configuration exceeds the {MAX_CONFIG_FILE_SIZE_BYTES}-byte limit")

    document = tomllib.loads(raw_config.decode("utf-8"))
    unknown_top_level = set(document) - {"scan"}
    if unknown_top_level:
        raise ValueError("unknown top-level configuration sections are not allowed")

    scan_section = document.get("scan", {})
    if not isinstance(scan_section, dict):
        raise ValueError("the [scan] section must be a TOML table")

    payload = dict(scan_section)
    configured_ignores = payload.get("ignore_directories")
    if configured_ignores is not None:
        if not isinstance(configured_ignores, list) or not all(
            isinstance(item, str) for item in configured_ignores
        ):
            raise ValueError("scan.ignore_directories must be a list of strings")
        payload["ignore_directories"] = DEFAULT_IGNORED_DIRECTORIES | frozenset(configured_ignores)

    for field_name in ("allowed_text_extensions", "allowed_image_extensions"):
        configured_extensions = payload.get(field_name)
        if configured_extensions is None:
            continue
        if not isinstance(configured_extensions, list) or not all(
            isinstance(item, str) for item in configured_extensions
        ):
            raise ValueError(f"scan.{field_name} must be a list of strings")
        payload[field_name] = frozenset(configured_extensions)

    return ScannerConfig.model_validate(payload)
