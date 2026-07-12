"""Command-line entry point for PORT-MAPER."""

import json
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from port_maper.config import ScannerConfig, load_config

app = typer.Typer(
    name="port-maper",
    help="Privacy-first portfolio evidence mapper for unconventional builders.",
    no_args_is_help=True,
    add_completion=False,
)
config_app = typer.Typer(
    help="Inspect the effective fail-closed scanner configuration.",
    no_args_is_help=True,
)
app.add_typer(config_app, name="config")


@app.callback()
def main() -> None:
    """Map project evidence into a reviewable portfolio manifest."""


def _safe_validation_message(error: ValidationError) -> str:
    """Identify known invalid fields without echoing values or custom messages."""
    known_fields = sorted(
        {
            str(issue["loc"][0])
            for issue in error.errors(include_input=False, include_url=False)
            if issue["loc"] and str(issue["loc"][0]) in ScannerConfig.model_fields
        }
    )
    if known_fields:
        return f"invalid scanner configuration fields: {', '.join(known_fields)}"
    return "invalid scanner configuration"


@config_app.command("show")
def show_config(
    config_path: Annotated[
        Path | None,
        typer.Option(
            "--config",
            help="Optional project TOML configuration.",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
        ),
    ] = None,
) -> None:
    """Print the effective bounded scanner configuration as JSON."""
    try:
        config = load_config(config_path)
    except ValidationError as exc:
        raise typer.BadParameter(
            _safe_validation_message(exc),
            param_hint="--config",
        ) from exc
    except OSError as exc:
        raise typer.BadParameter(
            "configuration file could not be read",
            param_hint="--config",
        ) from exc
    except ValueError as exc:
        raise typer.BadParameter(
            "configuration file is invalid",
            param_hint="--config",
        ) from exc

    payload = config.model_dump(mode="json")
    payload["ignore_directories"] = sorted(config.ignore_directories)
    payload["allowed_text_extensions"] = sorted(config.allowed_text_extensions)
    payload["allowed_image_extensions"] = sorted(config.allowed_image_extensions)
    typer.echo(json.dumps(payload, indent=2, sort_keys=True))
