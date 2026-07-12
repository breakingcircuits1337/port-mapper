# PORT-MAPER Privacy Threat Model

## Status and scope

This document defines the privacy boundary for PORT-MAPER before filesystem traversal exists. Milestone 1 implements configuration and data-contract enforcement only. It does not scan repositories, detect real secrets, call GitHub, render a site, or publish data.

The design goal is fail-closed processing: discovery may produce warnings and draft records, but no record becomes public merely because it was found.

## Protected assets

- Private source code, documentation, screenshots, filenames, and repository names.
- Secrets, credentials, tokens, private keys, connection strings, and personal data.
- Absolute local paths, usernames, hostnames, and workstation layout.
- Accurate authorship, originality, impact, and production-use claims.
- Human publication decisions and the evidence state they reviewed.

## Trust boundaries

1. **Explicit scan roots:** Future scans may read only roots selected by the operator.
2. **Untrusted project contents:** Repository files, names, symlinks, metadata, markup, and configuration are attacker-controlled inputs.
3. **Local manifest:** The canonical manifest stores bounded observations and hashes, not arbitrary copied file contents.
4. **Human review:** Detected visibility is not publication authorization. Review decisions are separate durable records.
5. **Renderer boundary:** A future renderer may consume only records accepted by a fail-closed publication policy.
6. **External services:** Network, GitHub, LLM, and deployment integrations are outside the local MVP boundary and require separate explicit authorization.

## Threats and required controls

### Accidental secret ingestion

**Threat:** A README, source file, environment file, build artifact, or image metadata contains credentials or personal information.

**Controls:**

- Secret detection is a mandatory configuration guard and cannot be disabled.
- Dependency, VCS, cache, virtual-environment, and generated directories are ignored by default.
- Text and image types use allowlists that project configuration may narrow but not broaden.
- Reads will have hard byte limits.
- Future detectors must retain only redacted match metadata, never the matched secret.
- A critical secret warning must prevent publication until the unsafe source is removed or handled through a later explicit review mechanism.

**Milestone 1 limitation:** The guard is represented in configuration; content detection begins in a later milestone.

### Private-path leakage

**Threat:** Generated data exposes `/home/...`, usernames, mounted shares, or other workstation details.

**Controls:**

- Public IDs are deterministic hashes of source identity and never embed source paths.
- Local evidence and project references must be relative, reject POSIX absolute paths and all Windows drive/root-qualified paths, and may not contain parent traversal under either path grammar.
- Manifest records store bounded source references rather than absolute local paths.
- A later site auditor must reject absolute paths in rendered output.

### Symlink and path escape

**Threat:** A repository contains a symlink or traversal path that leads outside an approved root.

**Controls:**

- `follow_symlinks` is permanently false in the v1 configuration contract.
- `enforce_root_boundary` is permanently true.
- Local evidence references reject absolute paths and `..` segments.
- Future traversal must resolve and verify containment before every read.

**Milestone 1 limitation:** No traversal implementation exists yet.

### Malicious repository content

**Threat:** Project files attempt template injection, HTML/script injection, parser abuse, command execution, or resource exhaustion.

**Controls:**

- PORT-MAPER will never execute discovered project code.
- Scanned HTML or Jinja syntax is data, not a template.
- Future rendering must escape untrusted content and disallow repository-provided raw HTML.
- TOML configuration is parsed as data and validated with unknown keys rejected.
- Binary formats are not parsed during the initial MVP.

### Oversized files and directory trees

**Threat:** Very large files or deep trees consume excessive time, memory, or storage.

**Controls:**

- Default maximum file size: 1 MiB; hard maximum: 2 MiB.
- Default traversal depth: 8; hard maximum: 32.
- Default project count: 250; hard maximum: 1,000.
- Project configuration cannot exceed hard limits.
- Future scans must report skipped content rather than silently widening limits.

### Generated-claim hallucination

**Threat:** Draft summaries assert unsupported technology, authorship, originality, impact, or production use.

**Controls:**

- A claim marked ready for use must reference evidence IDs.
- Evidence-free claims must remain `needs_review = true`.
- Classifications carry confidence, reasons, evidence IDs, and review state.
- Evidence references are validated against the manifest.
- LLM generation is not part of the local MVP.

### Stale human approval

**Threat:** Source evidence changes after a reviewer approves a project.

**Controls:**

- Evidence records carry content hashes.
- Review decisions have an evidence digest field.
- A later review workflow must invalidate decisions when relevant evidence hashes change.

**Milestone 1 limitation:** The decision contract exists; stale-decision enforcement is implemented later.

### Private/public confusion

**Threat:** A private or unknown project is rendered because discovery and publication states are conflated.

**Controls:**

- `visibility_detected` and `visibility_decision` are separate fields.
- The default detected state is `unknown`.
- The default review status is `needs_review`.
- Future publication policy must deny private, unknown, excluded, unreviewed, and critically warned records.

## Configuration invariants

The following values cannot be changed to unsafe states:

- `follow_symlinks = false`
- `secret_detection_enabled = true`
- `enforce_root_boundary = true`

Mandatory ignored directories cannot be removed. File-extension allowlists can only be narrowed. Limits cannot exceed their compiled hard maxima. Unknown scanner settings and unknown top-level TOML sections fail validation. Configuration files larger than 64 KiB are rejected before parsing. Primitive fields use strict validation rather than string-to-number or string-to-boolean coercion. CLI validation errors use fixed messages and may identify only known scanner field names; rejected values and unknown section names are never echoed.

Use this command to inspect the effective policy:

```bash
.venv/bin/port-maper config show
.venv/bin/port-maper config show --config .port-maper.example.toml
```

## Out of scope for the local MVP

- Automatic publishing or deployment.
- Executing project code or tests.
- Sending repository content to an LLM.
- General binary document parsing.
- Guaranteeing that every possible secret pattern is detected.
- Treating GitHub fork metadata as proof of authorship or originality.

## Security verification expectations

Before any real directory is scanned, tests must prove root containment, symlink refusal, ignore behavior, bounded reads, malformed-input handling, redacted secret warnings, and source-tree immutability. Before any site is published, output auditing and explicit human approval are mandatory.
