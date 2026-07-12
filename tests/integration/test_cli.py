"""Integration tests for the PORT-MAPER command-line interface."""

import subprocess
import sys
from pathlib import Path

from typer.testing import CliRunner

from port_maper.cli import app

runner = CliRunner()


def test_help_describes_portfolio_evidence_mapper() -> None:
    """The Typer application should identify its purpose in help output."""
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "portfolio evidence mapper" in result.stdout.lower()


def test_installed_console_script_help() -> None:
    """The installed console script should resolve and display help successfully."""
    executable = Path(sys.executable).with_name("port-maper")

    result = subprocess.run(
        [executable, "--help"],
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert "portfolio evidence mapper" in result.stdout.lower()
