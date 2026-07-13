# PORT-MAPER

PORT-MAPER is a privacy-first portfolio evidence mapper for unconventional builders. It is being designed to inventory explicitly selected local projects, preserve provenance for extracted facts, require human publication decisions, and render an approved static portfolio.

The project is pre-alpha. Milestones 0 and 1 provide the installable CLI foundation, fail-closed configuration, and versioned manifest contracts. The completed first half of Milestone 2 adds fixture-tested path containment, layered ignore handling, and explainable project-root detection as library primitives. Metadata extraction, filesystem scan commands, rendering, deployment, and publishing are not implemented.

## Development environment

Use a project-local Python virtual environment. Docker is not used on this PC.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
```

## Configuration contract

Inspect the compiled fail-closed defaults or a project policy without scanning anything:

```bash
.venv/bin/port-maper config show
.venv/bin/port-maper config show --config .port-maper.example.toml
```

Critical guards cannot be disabled, extension allowlists can only be narrowed, limits cannot exceed compiled hard maxima, and malformed or oversized policy files fail closed. See `docs/privacy-threat-model.md` and `docs/manifest-schema.md`.

## Verification

Run all commands through the virtual environment:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m mypy src tests
.venv/bin/port-maper --help
```

## Safety boundary

PORT-MAPER will be implemented with fail-closed publication rules. The MVP will not upload or publish content, execute discovered project code, send repository content to an LLM, or expose private projects.

## License

Apache-2.0. See `LICENSE`.
