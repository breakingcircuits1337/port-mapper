"""Command-line entry point for PORT-MAPER."""

import typer

app = typer.Typer(
    name="port-maper",
    help="Privacy-first portfolio evidence mapper for unconventional builders.",
    no_args_is_help=True,
    add_completion=False,
)


@app.callback()
def main() -> None:
    """Map project evidence into a reviewable portfolio manifest."""
