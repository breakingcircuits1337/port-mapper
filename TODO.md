# PORT-MAPER Permanent TODO

This is the durable implementation checklist for PORT-MAPER. It is intentionally ordered so privacy controls and evidence provenance exist before real repositories are scanned or rendered.

Source plan: `.hermes/plans/2026-07-12_125950-port-maper-implementation.md`

## Status legend

- `[ ]` not started
- `[-]` in progress
- `[x]` completed and verified
- `[!]` blocked; add the blocker directly below the item

## Ground rules

- Use a project-local `.venv` for all Python dependencies and tooling.
- Do not use Docker on this PC.
- Never permanently delete project artifacts; move displaced or retired items to `/home/kbun/Desktop/to-be-deleted`.
- Never modify scanned repositories.
- Start with fixture data, then a small curated real directory; do not begin with all of `~/Desktop`.
- Do not upload, deploy, or publish generated output without a separate human approval.
- Do not send repository content to an LLM in the MVP.
- Private, unknown, secret-flagged, and unreviewed records are denied publication by default.
- Every displayed factual claim must have provenance.
- Mark an item complete only after its listed verification passes.

## Decisions

- [x] Product spelling: `PORT-MAPER`.
- [x] CLI/package names: `port-maper` and `port_maper`.
- [x] Initial license: Apache-2.0.
- [x] Private-project policy for v0.1.0: exclude entirely.
- [-] Select a small curated directory before the first real-world scan; not required before Milestone 3.

## Milestone 0 — Project foundation

- [x] Initialize Git after explicit approval.
- [x] Create `pyproject.toml` for Python 3.11+.
- [x] Add Typer, Pydantic, Jinja2, Pathspec, and HTTPX.
- [x] Add pytest, Ruff, and mypy development tooling.
- [x] Create the `src/port_maper/` package.
- [x] Add a console-script entry point named `port-maper`.
- [x] Add `port-maper --help` integration test.
- [x] Verify clean `.venv` install and CLI help.
- [x] Commit: `chore: initialize port-maper CLI project`.

## Milestone 1 — Privacy and data contracts

- [x] Define bounded scanner configuration and safe defaults.
- [x] Ignore `.git`, virtual environments, dependency trees, build outputs, caches, and `.port-maper`.
- [x] Disable symlink following by default.
- [x] Add file-size, depth, extension, and total-project limits.
- [x] Write `docs/privacy-threat-model.md`.
- [x] Define `ProjectManifest` schema version `1.0`.
- [x] Define evidence, warning, classification, score, and review-decision models.
- [x] Require evidence IDs or `needs_review` on renderable claims.
- [x] Add JSON round-trip and invalid-reference tests.
- [x] Verify typed config and schema tests.
- [x] Commit: `feat: add bounded scanner configuration`.
- [x] Commit: `feat: define project manifest schema`.

## Milestone 2 — Safe local discovery

- [x] Implement `.gitignore` and `.port-maper-ignore` support.
- [x] Enforce resolved-path containment before reads.
- [x] Add fixtures for symlink escape, unreadable paths, and nested ignores.
- [x] Implement explainable project-root detection.
- [x] Add Python, Node, Rust, static HTML, docs-only, and unknown fixtures.
- [x] Prevent generated/dependency directories from becoming projects.
- [x] Commit: `feat: enforce scanner path boundaries`.
- [x] Commit: `feat: detect local project roots`.
- [ ] Implement bounded README, license, test, docs, technology, and image-candidate extraction.
- [ ] Reject or truncate oversized and malformed files safely.
- [ ] Detect common secret signatures and store redacted match metadata only.
- [ ] Verify path-safety, detector, and extractor tests.

## Milestone 3 — Local scan command

- [ ] Implement `src/port_maper/adapters/local.py`.
- [ ] Add `port-maper scan-local`.
- [ ] Add `--root`, `--out`, `--config`, and `--dry-run` behavior.
- [ ] Write output atomically.
- [ ] Produce deterministic project IDs and manifests.
- [ ] Aggregate warnings without hiding partial failures.
- [ ] Hash fixture trees before and after scanning to prove no source modifications.
- [ ] Verify repeated scans produce stable output.

## Milestone 4 — Classification and review gates

- [ ] Implement evidence-based project type classification.
- [ ] Add AI, security, infrastructure, web, tooling, research, and documentation rules.
- [ ] Implement `original`, `fork`, `mirror`, and `unknown` with conservative defaults.
- [ ] Add confidence, reasons, and evidence IDs to classifications.
- [ ] Implement fail-closed publication policy.
- [ ] Deny private, unknown, secret-flagged, and unreviewed records by default.
- [ ] Redact absolute paths from export/render models.
- [ ] Require approval for every screenshot candidate.
- [ ] Add durable review decisions: `approved_public`, `approved_redacted`, `private`, `exclude`, `needs_review`.
- [ ] Invalidate approvals when relevant evidence hashes change.
- [ ] Add `port-maper review`.
- [ ] Verify privacy and stale-review tests.

## Milestone 5 — Ranking

- [ ] Define configurable ranking criteria and weights.
- [ ] Score technical depth, evidence completeness, originality confidence, relevance, documentation, and recency.
- [ ] Store per-dimension reasons and values.
- [ ] Add deterministic tie-breaking.
- [ ] Keep ranking independent from publication approval.
- [ ] Add `port-maper rank`.
- [ ] Verify deterministic score tests.

## Milestone 6 — Static site

- [ ] Create `index.html.j2`.
- [ ] Create `project.html.j2`.
- [ ] Create a dependency-free CSS theme.
- [ ] Escape all scanned text and disallow raw repository HTML.
- [ ] Render only records accepted by the publication policy.
- [ ] Add evidence summaries and appropriate uncertainty labels.
- [ ] Stage output before replacing the destination.
- [ ] Add `port-maper build-site`.
- [ ] Verify no private names, paths, warnings, or unapproved images leak into fixtures.
- [ ] Open the generated fixture site locally and perform a visual review.

## Milestone 7 — Output audit

- [ ] Detect absolute local paths in generated files.
- [ ] Detect secret signatures in generated files.
- [ ] Detect excluded project names.
- [ ] Check internal links.
- [ ] Check evidence references.
- [ ] Emit a machine-readable audit report.
- [ ] Add `port-maper audit-site` with nonzero failure codes.
- [ ] Seed deliberate leaks and verify the audit blocks them.

## Milestone 8 — GitHub adapter

- [ ] Implement mocked tests before making live API calls.
- [ ] Support public unauthenticated scans.
- [ ] Support optional `GITHUB_TOKEN` without persisting it.
- [ ] Handle pagination, rate limits, archived repositories, forks, and private repositories.
- [ ] Fetch only bounded, specifically selected text artifacts.
- [ ] Preserve URL/API provenance.
- [ ] Add `port-maper scan-github`.
- [ ] Add deterministic local/GitHub manifest merge.
- [ ] Verify tests do not require network access.

## Milestone 9 — Documentation and v0.1.0 gates

- [ ] Complete README installation and quick start.
- [ ] Document architecture and manifest schema.
- [ ] Document privacy guarantees and limitations accurately.
- [ ] Document the review workflow.
- [ ] Add a fixture demo covering scan → review → rank → build → audit.
- [ ] Run `python -m pytest -q`.
- [ ] Run `python -m ruff check .`.
- [ ] Run `python -m ruff format --check .`.
- [ ] Run `python -m mypy src/port_maper`.
- [ ] Run the full fixture pipeline offline.
- [ ] Manually inspect generated fixture output for leakage.
- [ ] Scan one small curated real directory.
- [ ] Review every real-project decision manually.
- [ ] Build and audit a private local preview.
- [ ] Do not publish during this milestone.
- [ ] Tag `v0.1.0` only after every gate passes.

## Explicitly deferred

- [ ] Optional local-LLM summary adapter.
- [ ] Browser-based review dashboard.
- [ ] Screenshot thumbnailing and metadata stripping.
- [ ] Git history/contribution analysis.
- [ ] Duplicate/fork clustering.
- [ ] Grant, résumé, and client export templates.
- [ ] Deployment/publishing command.
- [ ] Third-party adapter plugin system.

## Next implementation lane

Milestone 2 Tasks 4–5 are complete. The next bounded lane is Task 6: fixture-only evidence extraction.

1. Implement Task 6 only using TDD.
2. Extract bounded README excerpts, license/test/docs presence, technology markers, directory counts, and image candidate metadata from synthetic fixture projects.
3. Reject or truncate oversized and malformed files safely, and store only redacted secret-signature metadata.
4. Reuse descriptor-anchored path safety and layered ignore decisions before every read.
5. Verify focused tests, full tests, Ruff, formatting, mypy, bounded outputs, and unchanged fixture snapshots.
6. Stop before the `scan-local` command, any curated or real repository scan, GitHub access, rendering, deployment, or publishing.

Copy-paste kickoff prompt:

```text
Read port-maper.md, TODO.md, and .hermes/plans/2026-07-12_125950-port-maper-implementation.md. Implement Task 6 only using the project-local .venv and no Docker. Use TDD and synthetic fixtures to add bounded evidence extraction for README excerpts, license/test/docs presence, technology markers, directory counts, and image candidate metadata. Reuse descriptor-anchored path safety before every read; reject or truncate malformed and oversized files safely; store only redacted secret-signature metadata. Do not add the scan-local command, scan any curated or real repository, access GitHub, render, deploy, publish, or proceed to Task 7. Run and report the exact focused/full pytest, Ruff, formatting, mypy, bounded-output, and fixture-snapshot results before stopping.
```
