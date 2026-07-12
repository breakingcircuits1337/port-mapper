"""Tests for bounded, fail-closed scanner configuration."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from port_maper.cli import app
from port_maper.config import (
    DEFAULT_IGNORED_DIRECTORIES,
    DEFAULT_IMAGE_EXTENSIONS,
    DEFAULT_TEXT_EXTENSIONS,
    HARD_MAX_DEPTH,
    HARD_MAX_FILE_SIZE_BYTES,
    HARD_MAX_PROJECTS,
    MAX_CONFIG_FILE_SIZE_BYTES,
    ScannerConfig,
    load_config,
)

runner = CliRunner()


def test_defaults_are_bounded_and_fail_closed() -> None:
    config = ScannerConfig()

    assert config.ignore_directories >= DEFAULT_IGNORED_DIRECTORIES
    assert {
        ".git",
        ".venv",
        "node_modules",
        "build",
        "dist",
        "__pycache__",
        ".port-maper",
    } <= config.ignore_directories
    assert config.allowed_text_extensions == DEFAULT_TEXT_EXTENSIONS
    assert config.allowed_image_extensions == DEFAULT_IMAGE_EXTENSIONS
    assert config.follow_symlinks is False
    assert config.secret_detection_enabled is True
    assert config.enforce_root_boundary is True
    assert 0 < config.max_file_size_bytes <= HARD_MAX_FILE_SIZE_BYTES
    assert 0 < config.max_depth <= HARD_MAX_DEPTH
    assert 0 < config.max_projects <= HARD_MAX_PROJECTS

    with pytest.raises(ValidationError, match="mandatory ignore directories"):
        ScannerConfig(ignore_directories=frozenset())


def test_project_config_can_narrow_allowlists_and_add_ignores(tmp_path: Path) -> None:
    config_path = tmp_path / "port-maper.toml"
    config_path.write_text(
        """
[scan]
ignore_directories = ["private-notes"]
allowed_text_extensions = [".md", ".toml"]
allowed_image_extensions = [".png"]
max_file_size_bytes = 65536
max_depth = 4
max_projects = 25
follow_symlinks = false
secret_detection_enabled = true
enforce_root_boundary = true
""".strip(),
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.ignore_directories >= DEFAULT_IGNORED_DIRECTORIES
    assert "private-notes" in config.ignore_directories
    assert config.allowed_text_extensions == frozenset({".md", ".toml"})
    assert config.allowed_image_extensions == frozenset({".png"})
    assert config.max_file_size_bytes == 65_536
    assert config.max_depth == 4
    assert config.max_projects == 25


@pytest.mark.parametrize(
    ("setting", "unsafe_value"),
    [
        ("follow_symlinks", "true"),
        ("secret_detection_enabled", "false"),
        ("enforce_root_boundary", "false"),
    ],
)
def test_project_config_cannot_disable_critical_guards(
    tmp_path: Path,
    setting: str,
    unsafe_value: str,
) -> None:
    config_path = tmp_path / "unsafe.toml"
    config_path.write_text(f"[scan]\n{setting} = {unsafe_value}\n", encoding="utf-8")

    with pytest.raises(ValidationError):
        load_config(config_path)


@pytest.mark.parametrize(
    ("setting", "unsafe_value"),
    [
        ("max_file_size_bytes", str(HARD_MAX_FILE_SIZE_BYTES + 1)),
        ("max_depth", str(HARD_MAX_DEPTH + 1)),
        ("max_projects", str(HARD_MAX_PROJECTS + 1)),
        ("allowed_text_extensions", '[".exe"]'),
        ("allowed_image_extensions", '[".svg"]'),
        ("unexpected_setting", "true"),
    ],
)
def test_project_config_rejects_values_outside_hard_bounds(
    tmp_path: Path,
    setting: str,
    unsafe_value: str,
) -> None:
    config_path = tmp_path / "unsafe.toml"
    config_path.write_text(f"[scan]\n{setting} = {unsafe_value}\n", encoding="utf-8")

    with pytest.raises(ValidationError):
        load_config(config_path)


def test_unknown_top_level_configuration_is_rejected(tmp_path: Path) -> None:
    config_path = tmp_path / "misspelled.toml"
    config_path.write_text("[scna]\nmax_depth = 3\n", encoding="utf-8")

    with pytest.raises(ValueError, match="unknown top-level"):
        load_config(config_path)


def test_configuration_file_size_is_bounded(tmp_path: Path) -> None:
    config_path = tmp_path / "oversized.toml"
    config_path.write_bytes(b" " * (MAX_CONFIG_FILE_SIZE_BYTES + 1))

    with pytest.raises(ValueError, match="exceeds"):
        load_config(config_path)


def test_scanner_config_rejects_coerced_primitive_values() -> None:
    with pytest.raises(ValidationError, match="max_depth"):
        ScannerConfig.model_validate({"max_depth": "3"})


def test_config_show_redacts_rejected_values(tmp_path: Path) -> None:
    secret_value = "TOP-SECRET-VALUE"
    config_path = tmp_path / "unsafe.toml"
    config_path.write_text(
        f'[scan]\napi_token = "{secret_value}"\n',
        encoding="utf-8",
    )

    result = runner.invoke(app, ["config", "show", "--config", str(config_path)])

    assert result.exit_code != 0
    assert secret_value not in result.output
    assert "invalid scanner configuration" in result.output


@pytest.mark.parametrize(
    "config_text",
    [
        '[scan]\nallowed_text_extensions = ["SYNTHETIC-SENSITIVE-VALUE"]\n',
        "[SYNTHETIC-SENSITIVE-SECTION]\nmax_depth = 3\n",
    ],
)
def test_config_show_does_not_echo_values_or_unknown_sections(
    tmp_path: Path,
    config_text: str,
) -> None:
    config_path = tmp_path / "unsafe.toml"
    config_path.write_text(config_text, encoding="utf-8")

    result = runner.invoke(app, ["config", "show", "--config", str(config_path)])

    assert result.exit_code != 0
    assert "SYNTHETIC-SENSITIVE" not in result.output
    assert "configuration" in result.output


def test_config_show_exposes_effective_limits(tmp_path: Path) -> None:
    config_path = tmp_path / "port-maper.toml"
    config_path.write_text("[scan]\nmax_depth = 3\n", encoding="utf-8")

    result = runner.invoke(app, ["config", "show", "--config", str(config_path)])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["max_depth"] == 3
    assert payload["follow_symlinks"] is False
    assert payload["secret_detection_enabled"] is True
    assert payload["enforce_root_boundary"] is True
    assert payload["ignore_directories"] == sorted(payload["ignore_directories"])
    assert payload["allowed_text_extensions"] == sorted(payload["allowed_text_extensions"])
    assert payload["allowed_image_extensions"] == sorted(payload["allowed_image_extensions"])
