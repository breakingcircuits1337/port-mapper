# PORT-MAPER Implementation Plan

> **For Hermes:** Use the `subagent-driven-development` skill to implement this plan task-by-task. Do not publish, upload, or expose scanned project material without a separate human approval step.

**Goal:** Build a privacy-first CLI that inventories messy local projects and GitHub repositories, produces evidence-backed project records and draft case studies, and renders a reviewable static portfolio site.

**Architecture:** Use a staged pipeline: source adapters collect bounded metadata and approved artifacts; normalizers convert findings into a versioned project manifest; classifiers and scorers create explainable suggestions; a review gate records human visibility decisions; Jinja2 renders only approved data. Keep scanning, enrichment, review, and publication separate so private material cannot flow directly into a public site.

**Tech Stack:** Python 3.11+, Typer, Pydantic, Jinja2, Pathspec, HTTPX, pytest, Ruff, mypy, optional GitHub REST API.

---

## 1. Review of the Original Idea

### What is strong

- The problem is real and specific: self-taught builders often have substantial work but weak presentation.
- The CLI workflow is appropriate for large, messy local project collections.
- Evidence-backed cards and case studies distinguish the product from generic AI portfolio generators.
- Static output is cheap to host, portable, inspectable, and easy to archive.
- Local and GitHub discovery can create one consistent inventory without forcing projects into a new platform.
- The tool has obvious secondary uses: grant evidence, client capability packages, internal project maps, and job portfolios.

### Important corrections before implementation

1. **Resolve naming consistency.** The document uses `PORT-MAPER`, `weird-portfolio`, `scan`, and `scan-local`. Use `PORT-MAPER` as the product name, `port-maper` as the CLI, and `port_maper` as the Python package. Add a subtitle such as “portfolio evidence mapper” because the name can otherwise sound like a network port scanner.
2. **Do not couple discovery directly to publishing.** Every discovered project must enter a review queue before rendering.
3. **Treat generated prose as a draft, not evidence.** Every claim needs a source reference or a clear `needs_review` marker.
4. **Make privacy a data-flow property.** A `private` project should be excluded by default, but individual approved facts may later be exported through an explicit redacted case-study path.
5. **Avoid unrestricted recursive reading.** Use explicit scan roots, ignore rules, file-size limits, safe text extensions, symlink controls, secret detection, and no destructive operations.
6. **Use one canonical intermediate manifest.** Local scanning, GitHub scanning, ranking, review, and rendering should all exchange the same versioned schema.
7. **Defer AI generation.** The first useful version can extract facts, rank projects, and render templates without sending content to an LLM. AI-assisted summaries should be an optional later adapter with explicit consent.

### MVP boundary

The first releasable version should:

- scan explicitly selected local roots;
- recognize likely project directories;
- extract bounded metadata from README, license, tests, docs, and image filenames;
- create a versioned JSON manifest with provenance;
- flag possible secrets and uncertain classifications;
- provide a review command that produces an explicit publication decision file;
- rank approved projects with explainable scores;
- render a local static site containing only approved records;
- run fully offline and perform no writes inside scanned source trees.

The MVP should **not**:

- upload files or publish a website;
- execute code found in scanned repositories;
- inspect arbitrary binary files;
- automatically expose private repositories;
- send source content to an LLM;
- claim authorship, originality, impact, or production usage without evidence;
- become a general-purpose website CMS.

### Key acceptance test

Given a fixture containing one public project, one private project, one project with a fake secret, and one symlink escaping the scan root, the pipeline must render only the approved public project, report the fake secret, refuse the escaping symlink, and preserve provenance for every displayed claim.

---

## 2. Target Repository Layout

```text
port-maper/
  pyproject.toml
  README.md
  LICENSE
  .gitignore
  .port-maper.example.toml
  src/
    port_maper/
      __init__.py
      cli.py
      config.py
      models.py
      errors.py
      adapters/
        __init__.py
        local.py
        github.py
      discovery/
        __init__.py
        detector.py
        extractors.py
        ignores.py
      pipeline/
        __init__.py
        normalize.py
        classify.py
        privacy.py
        score.py
        review.py
      rendering/
        __init__.py
        site.py
      templates/
        index.html.j2
        project.html.j2
        assets/
          site.css
  tests/
    fixtures/
      local_projects/
    unit/
      test_config.py
      test_models.py
      test_ignores.py
      test_detector.py
      test_extractors.py
      test_classify.py
      test_privacy.py
      test_score.py
      test_review.py
    integration/
      test_local_scan.py
      test_build_site.py
      test_cli.py
  docs/
    architecture.md
    manifest-schema.md
    privacy-threat-model.md
    review-workflow.md
```

---

## 3. Canonical Workflow

```text
explicit roots / GitHub account
            |
            v
      source adapters
            |
            v
 raw observations + provenance
            |
            v
 normalized ProjectManifest v1
            |
            v
 classification + secret/privacy flags
            |
            v
 human review decisions
            |
            v
 explainable ranking
            |
            v
 approved-only static renderer
```

Proposed commands:

```bash
port-maper init
port-maper scan-local ~/Desktop/projects --out .port-maper/local.json
port-maper scan-github breakingcircuits1337 --out .port-maper/github.json
port-maper merge .port-maper/local.json .port-maper/github.json --out .port-maper/projects.json
port-maper review .port-maper/projects.json --out .port-maper/decisions.json
port-maper rank .port-maper/projects.json --decisions .port-maper/decisions.json --out .port-maper/ranked.json
port-maper build-site .port-maper/ranked.json --decisions .port-maper/decisions.json --out ./portfolio-site
port-maper audit-site ./portfolio-site --manifest .port-maper/ranked.json
```

`scan-github` is Phase 2. The local path must work end-to-end first.

---

## 4. Manifest Design

`ProjectManifest` should contain:

- `schema_version`
- stable `project_id`
- `display_name`
- `source_kind` (`local` or `github`)
- canonical source locator with private paths redacted in exported output
- `visibility_detected` and `visibility_decision`
- `project_types` with confidence and evidence IDs
- `summary_draft`
- technologies with evidence IDs
- evidence records: source, relative path or URL, kind, hash, extraction timestamp
- repository facts: license, test indicators, documentation, commit metadata when available
- screenshot candidates, never embedded until approved
- score dimensions and reason strings
- warnings, including secret matches and uncertainty
- lifecycle timestamps

All displayed claims must be traceable to an evidence ID. Scanned file contents should not be copied wholesale into the manifest.

---

## 5. Implementation Tasks

### Task 1: Initialize the Python project

**Objective:** Create an installable, testable CLI package with strict development tooling.

**Files:**
- Create: `pyproject.toml`
- Create: `README.md`
- Create: `.gitignore`
- Create: `LICENSE`
- Create: `src/port_maper/__init__.py`
- Create: `src/port_maper/cli.py`
- Test: `tests/integration/test_cli.py`

**Steps:**

1. Initialize Git in the repository root if the user approves repository creation.
2. Configure dependencies: `typer`, `pydantic`, `jinja2`, `pathspec`, and `httpx`; configure `pytest`, `ruff`, and `mypy` as development dependencies.
3. Write a failing CLI test asserting `port-maper --help` exits successfully and shows the product description.
4. Add the minimal Typer application and console-script entry point.
5. Run:

```bash
python -m pytest tests/integration/test_cli.py -q
python -m ruff check .
python -m mypy src/port_maper
```

6. Commit: `chore: initialize port-maper CLI project`.

**Acceptance:** A clean virtual environment can install the project and `port-maper --help` succeeds.

### Task 2: Define configuration and safe defaults

**Objective:** Ensure scanning is bounded and privacy-safe before implementing traversal.

**Files:**
- Create: `src/port_maper/config.py`
- Create: `.port-maper.example.toml`
- Test: `tests/unit/test_config.py`
- Document: `docs/privacy-threat-model.md`

**Steps:**

1. Test default ignored directories: `.git`, `.venv`, `node_modules`, build outputs, caches, dependency trees, and `.port-maper`.
2. Test safe text-extension allowlists, image metadata allowlists, maximum file sizes, maximum traversal depth, and `follow_symlinks = false`.
3. Test that a project-local configuration can narrow but cannot silently disable critical secret and path-boundary checks.
4. Implement typed TOML configuration loading with explicit defaults.
5. Document threat boundaries: accidental secret ingestion, private-path leakage, symlink escape, malicious repositories, oversized files, and generated-claim hallucination.
6. Commit: `feat: add bounded scanner configuration`.

**Acceptance:** Unsafe defaults cannot be enabled accidentally, and all scanner limits are visible in `port-maper config show`.

### Task 3: Define the versioned manifest and provenance models

**Objective:** Establish the contract used by every pipeline stage.

**Files:**
- Create: `src/port_maper/models.py`
- Create: `docs/manifest-schema.md`
- Test: `tests/unit/test_models.py`

**Steps:**

1. Write tests for manifest validation, evidence references, visibility states, warning severity, and JSON round trips.
2. Require every externally rendered claim to reference at least one evidence ID or carry `needs_review = true`.
3. Implement Pydantic models and a `schema_version = "1.0"` constant.
4. Add deterministic IDs based on source identity, not absolute exported paths.
5. Commit: `feat: define project manifest schema`.

**Acceptance:** Invalid evidence references and publishable claims without evidence fail validation.

### Task 4: Implement ignore and path-boundary handling

**Objective:** Traverse source trees without leaving approved roots or reading excluded areas.

**Files:**
- Create: `src/port_maper/discovery/ignores.py`
- Test: `tests/unit/test_ignores.py`
- Add fixtures: `tests/fixtures/local_projects/path_safety/`

**Steps:**

1. Test `.gitignore` and `.port-maper-ignore` behavior.
2. Test nested ignores, permission errors, loops, symlink escapes, and paths outside the configured root.
3. Implement resolved-path boundary checks before every read.
4. Return structured warnings rather than aborting an entire scan on an unreadable file.
5. Commit: `feat: enforce scanner path boundaries`.

**Acceptance:** The scanner never follows an escaping symlink and reports why a path was skipped.

### Task 5: Detect likely project roots

**Objective:** Identify project directories without treating every folder as a project.

**Files:**
- Create: `src/port_maper/discovery/detector.py`
- Test: `tests/unit/test_detector.py`
- Add fixtures: `tests/fixtures/local_projects/detection/`

**Steps:**

1. Create fixture projects for Python, Node, Rust, static HTML, documentation-only, and unknown projects.
2. Test marker-based detection using manifests, README files, source directories, tests, and VCS metadata.
3. Implement a scored detector with reason strings and a minimum threshold.
4. Prevent nested dependency or generated directories from becoming separate projects.
5. Commit: `feat: detect local project roots`.

**Acceptance:** Fixture projects are detected with explainable reasons and ordinary folders are excluded.

### Task 6: Extract bounded evidence

**Objective:** Collect useful facts without copying entire repositories.

**Files:**
- Create: `src/port_maper/discovery/extractors.py`
- Test: `tests/unit/test_extractors.py`

**Steps:**

1. Test extraction of project name, README headings, short descriptions, license identifiers, test presence, documentation presence, language indicators, and image candidates.
2. Test binary rejection, truncation, invalid encoding, file-size limits, and content hashing.
3. Add secret-pattern checks for common token and private-key signatures; store only redacted match metadata.
4. Implement extractors that return structured observations and provenance.
5. Commit: `feat: extract bounded project evidence`.

**Acceptance:** No raw secret or full arbitrary file content is persisted in output JSON.

### Task 7: Build the local scan adapter and CLI command

**Objective:** Produce a valid manifest from one or more explicit local roots.

**Files:**
- Create: `src/port_maper/adapters/local.py`
- Modify: `src/port_maper/cli.py`
- Test: `tests/integration/test_local_scan.py`

**Steps:**

1. Write a failing end-to-end test for `scan-local` using fixtures.
2. Implement deterministic traversal, progress reporting, warning aggregation, and atomic output writes.
3. Ensure the adapter never modifies the scanned roots.
4. Add `--dry-run`, `--root`, `--out`, and `--config` behavior.
5. Commit: `feat: add local project scanner`.

**Acceptance:** Repeated fixture scans produce stable manifests and leave source-tree hashes unchanged.

### Task 8: Classify projects with evidence and uncertainty

**Objective:** Suggest project type, origin status, and portfolio themes without pretending certainty.

**Files:**
- Create: `src/port_maper/pipeline/classify.py`
- Test: `tests/unit/test_classify.py`

**Steps:**

1. Test rule-based classification for AI, security, infrastructure, web, tooling, research, and documentation.
2. Test `original`, `fork`, `mirror`, and `unknown`; never infer originality solely from a missing fork marker.
3. Return confidence, reason strings, and evidence IDs.
4. Mark low-confidence results for review.
5. Commit: `feat: add evidence-based classification`.

**Acceptance:** Every classification is explainable and uncertain authorship remains `unknown`.

### Task 9: Implement privacy policy and secret gates

**Objective:** Make unauthorized rendering impossible through normal CLI flow.

**Files:**
- Create: `src/port_maper/pipeline/privacy.py`
- Test: `tests/unit/test_privacy.py`

**Steps:**

1. Test default denial for private, unknown, secret-flagged, and unreviewed records.
2. Test export-safe path redaction and screenshot approval requirements.
3. Implement a fail-closed `PublicationPolicy` used by all renderers.
4. Add an audit log entry for each exclusion decision.
5. Commit: `feat: enforce fail-closed publication policy`.

**Acceptance:** No record reaches the renderer without an explicit `approved_public` decision and no unresolved critical warning.

### Task 10: Add a human review workflow

**Objective:** Give the user a durable, editable decision file before ranking or rendering.

**Files:**
- Create: `src/port_maper/pipeline/review.py`
- Modify: `src/port_maper/cli.py`
- Create: `docs/review-workflow.md`
- Test: `tests/unit/test_review.py`

**Steps:**

1. Define decisions: `approved_public`, `approved_redacted`, `private`, `exclude`, and `needs_review`.
2. Test stale decisions when evidence hashes change.
3. Implement generation and validation of a review JSON file; use a simple non-interactive file workflow first.
4. Require a typed confirmation for approving secret-flagged or private-source metadata, but do not allow unresolved raw secrets.
5. Commit: `feat: add portfolio review gate`.

**Acceptance:** Changed evidence invalidates affected approval decisions instead of silently reusing them.

### Task 11: Add explainable scoring and ranking

**Objective:** Rank approved projects using configurable, transparent criteria.

**Files:**
- Create: `src/port_maper/pipeline/score.py`
- Modify: `src/port_maper/cli.py`
- Test: `tests/unit/test_score.py`

**Steps:**

1. Test dimensions for technical depth, evidence completeness, originality confidence, relevance, documentation, and recency.
2. Test deterministic tie-breaking and configurable weights.
3. Store per-dimension values and reasons, not only a total.
4. Keep scoring independent from visibility approval.
5. Commit: `feat: add explainable project ranking`.

**Acceptance:** A user can inspect exactly why one project ranks above another.

### Task 12: Render the approved static site

**Objective:** Generate a useful offline portfolio from approved manifests.

**Files:**
- Create: `src/port_maper/rendering/site.py`
- Create: `src/port_maper/templates/index.html.j2`
- Create: `src/port_maper/templates/project.html.j2`
- Create: `src/port_maper/templates/assets/site.css`
- Modify: `src/port_maper/cli.py`
- Test: `tests/integration/test_build_site.py`

**Steps:**

1. Write tests asserting private names, paths, warnings, and unapproved screenshots never appear in output.
2. Render a project index, individual project pages, evidence summaries, and “needs verification” labels where allowed.
3. Escape all untrusted content and disallow raw HTML from scanned repositories.
4. Write output atomically to a staging directory before replacing the destination.
5. Commit: `feat: render approved portfolio site`.

**Acceptance:** The fixture acceptance test passes and the generated site works without JavaScript or network access.

### Task 13: Add site auditing

**Objective:** Verify generated output before any human publishes it.

**Files:**
- Modify: `src/port_maper/rendering/site.py`
- Modify: `src/port_maper/cli.py`
- Test: `tests/integration/test_build_site.py`

**Steps:**

1. Scan rendered files for absolute local paths, secret signatures, excluded project names, broken internal links, and missing evidence references.
2. Add `port-maper audit-site` with nonzero exit codes on critical findings.
3. Produce a machine-readable audit report.
4. Commit: `feat: audit generated portfolio output`.

**Acceptance:** Deliberately seeded local paths and fake secrets cause the audit to fail.

### Task 14: Add the GitHub adapter

**Objective:** Enrich the same manifest schema from public or explicitly authorized GitHub data.

**Files:**
- Create: `src/port_maper/adapters/github.py`
- Modify: `src/port_maper/cli.py`
- Test: `tests/unit/test_github.py`
- Test: `tests/integration/test_cli.py`

**Steps:**

1. Mock GitHub REST responses for public repositories, forks, archived repositories, rate limits, pagination, and private repositories.
2. Support unauthenticated public scans and optional `GITHUB_TOKEN`; never store the token.
3. Collect metadata only, then fetch specific approved text artifacts with size limits.
4. Preserve API provenance and rate-limit warnings.
5. Commit: `feat: add GitHub repository adapter`.

**Acceptance:** GitHub and local records validate against the same schema and can be merged deterministically.

### Task 15: Documentation and release readiness

**Objective:** Make the MVP installable, understandable, and safe to operate.

**Files:**
- Modify: `README.md`
- Create: `docs/architecture.md`
- Modify: `docs/privacy-threat-model.md`
- Modify: `docs/manifest-schema.md`
- Modify: `docs/review-workflow.md`

**Steps:**

1. Document installation, quick start, offline behavior, privacy guarantees, limitations, and recovery from interrupted scans.
2. Add a full fixture demo from scan through audit.
3. Run:

```bash
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m mypy src/port_maper
port-maper scan-local tests/fixtures/local_projects --out /tmp/port-maper-projects.json
port-maper review /tmp/port-maper-projects.json --out /tmp/port-maper-decisions.json
port-maper build-site /tmp/port-maper-projects.json --decisions /tmp/port-maper-decisions.json --out /tmp/port-maper-site
port-maper audit-site /tmp/port-maper-site --manifest /tmp/port-maper-projects.json
```

4. Perform a manual privacy review of fixture output.
5. Tag `v0.1.0` only after all gates pass.
6. Commit: `docs: complete MVP operating guide`.

**Acceptance:** A new user can reproduce the fixture demo and no test depends on network access.

---

## 6. Later Enhancements, Not MVP

- Optional local-LLM summary generation with an explicit per-project content budget and consent gate.
- HTML review dashboard after the JSON decision workflow is stable.
- Screenshot thumbnailing with metadata stripping.
- Git history analysis and contribution attribution.
- Duplicate project/fork clustering.
- Grant, résumé, and client-capability export templates.
- GitHub Pages or object-storage deployment as a separate, explicit command.
- Plugin interface for additional source adapters.

---

## 7. Validation Strategy

### Unit tests

- typed schema and round trips;
- path safety and ignores;
- bounded extraction and redaction;
- classification uncertainty;
- fail-closed privacy decisions;
- scoring determinism;
- stale review detection.

### Integration tests

- CLI help and errors;
- local fixture scan;
- scan → classify → review → rank → render → audit;
- interrupted or invalid output recovery;
- deterministic manifests;
- output leak checks.

### Security checks

- symlink escape attempts;
- path traversal in project names;
- malicious README HTML/Jinja syntax;
- oversized and malformed files;
- fake API tokens and private keys;
- absolute local path leakage;
- unapproved images and private project names;
- output directory collisions.

### Definition of done for v0.1.0

- Local scan works end-to-end without network access.
- No scanned repository is modified.
- Publication is fail-closed and requires durable review decisions.
- Every displayed factual claim has provenance.
- Generated output passes the site audit.
- Test, lint, format, and type-check gates pass.
- README and privacy threat model accurately describe behavior.

---

## 8. Risks and Tradeoffs

- **False secret positives:** Prefer over-warning to leakage; allow reviewed suppression by rule ID, never by deleting audit history.
- **Project detection errors:** Keep scores and reasons visible; allow manual include/exclude configuration.
- **Originality claims:** Default to `unknown`; GitHub fork status is useful evidence but not proof of authorship.
- **Absolute path exposure:** Store internal paths only in local manifests and redact them from export/render models.
- **Case-study quality:** Template-based drafts will be less fluent than LLM prose but are safer and verifiable for the MVP.
- **Review UX:** JSON is less friendly than a web UI but easier to test and safer to build first.
- **Large trees:** Deterministic bounded scans may omit useful artifacts; warnings and configurable limits are preferable to unlimited crawling.

---

## 9. Open Decisions Before Task 1

1. Confirm that the intentional product spelling is `PORT-MAPER` rather than `PORT-MAPPER`.
2. Confirm the command and Python package names: `port-maper` and `port_maper`.
3. Choose the initial license; Apache-2.0 is a reasonable default for an open-source security-conscious tool.
4. Decide whether the first real-world scan target will be a small curated directory or all of `~/Desktop`; use a small curated directory first.
5. Decide whether private-project redacted case studies are needed for v0.1.0 or should remain excluded until v0.2.0. The safer default is exclusion in v0.1.0.
