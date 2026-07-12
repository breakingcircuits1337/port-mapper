# PORT-MAPER Manifest Schema 1.0

## Purpose

`ProjectManifest` is the canonical contract shared by future local discovery, GitHub discovery, classification, scoring, human review, and rendering stages. The schema stores bounded facts and provenance references. It does not store arbitrary copied repository contents.

The implementation is in `src/port_maper/models.py`.

## Version

Every manifest contains:

```json
{"schema_version": "1.0"}
```

Unknown schema versions fail validation rather than being interpreted optimistically.

## Top-level fields

| Field | Type | Purpose |
|---|---|---|
| `schema_version` | literal `"1.0"` | Contract version. |
| `project_id` | string | Deterministic, non-path identifier derived from source identity. |
| `display_name` | string | Human-facing draft project name. |
| `source_kind` | `local` or `github` | Adapter that produced the record. |
| `source_ref` | string | Bounded source reference; local values must not be absolute paths. |
| `visibility_detected` | `public`, `private`, or `unknown` | Observation from the source, not publication approval. |
| `visibility_decision` | review object | Durable human decision; defaults to `needs_review`. |
| `summary_draft` | claim or null | Evidence-backed or explicitly unreviewed summary draft. |
| `technologies` | claim array | Technology claims with provenance. |
| `evidence` | evidence array | Bounded provenance records. |
| `classifications` | classification array | Explainable type/theme suggestions. |
| `scores` | score array | Transparent scoring components. |
| `warnings` | warning array | Structured safety and uncertainty findings. |
| `screenshot_evidence_ids` | string array | References that must point to image evidence. |
| `created_at` | timezone-aware datetime | Manifest creation time. |
| `updated_at` | timezone-aware datetime | Last update; cannot precede creation. |

Unknown fields are rejected throughout the contract.

## Evidence records

An `EvidenceRecord` contains:

- `evidence_id`: stable opaque identifier;
- `kind`: `readme`, `license`, `test`, `documentation`, `image`, `manifest`, `repository_metadata`, or `source`;
- `source_kind`: `local` or `github`;
- `source_ref`: bounded relative path or future remote reference;
- `content_sha256`: lowercase SHA-256 digest;
- `byte_count`: nonnegative observed size;
- `observed_at`: timezone-aware timestamp.

For local evidence, `source_ref` cannot be a POSIX absolute path or any Windows drive/root-qualified path and cannot contain a parent (`..`) segment under either path grammar. The same rule applies to the project-level local `source_ref`. Evidence records contain hashes and metadata, not the source text or image bytes.

## Claims

A `Claim` contains `text`, `evidence_ids`, and `needs_review`.

Invariant:

```text
if needs_review is false, evidence_ids must not be empty
```

The manifest also verifies that every referenced evidence ID exists.

## Classifications

A `Classification` contains:

- `label`;
- `confidence` from 0.0 through 1.0;
- one or more human-readable reasons;
- evidence IDs;
- `needs_review`.

An unsupported classification cannot be marked settled.

## Scores

A `ScoreDimension` contains a name, value from 0 through 100, weight from 0 through 1, reason, and optional evidence references. The schema deliberately stores components rather than only an opaque total.

## Warnings

A `WarningRecord` contains a code, severity (`info`, `warning`, or `critical`), message, and optional evidence reference. Raw secret matches must never be stored in the message.

## Review decisions

A `ReviewDecision` contains:

- `status`: `needs_review`, `approved_public`, `approved_redacted`, `private`, or `exclude`;
- optional reviewed evidence digest;
- optional reviewer label;
- optional reason;
- optional timezone-aware review timestamp.

Milestone 1 defines the contract only. A later workflow will enforce stale-decision invalidation and publication policy.

## Cross-record invariants

Validation rejects:

- unsupported schema versions;
- duplicate evidence records or repeated IDs within one reference field;
- unknown evidence references;
- screenshot references to non-image evidence;
- local POSIX absolute paths, Windows drive/root-qualified paths, and parent traversal under either path grammar;
- publication-ready claims or classifications without evidence;
- coercion of strings into numeric or boolean primitive fields;
- naive timestamps;
- `updated_at` values before `created_at`;
- unknown fields.

## Deterministic identifiers

`make_project_id(source_kind, source_identity)` hashes the source kind and source identity and emits an opaque ID such as `local-0123456789abcdefabcd`. The original path or URL is not embedded.

`make_evidence_id(project_id, source_ref, content_sha256)` hashes its inputs and emits an opaque `ev-...` identifier. The filename is not embedded.

These helpers are deterministic for the same inputs. They do not prove authorship, authenticity, or originality.

## Minimal example

```json
{
  "schema_version": "1.0",
  "project_id": "local-0123456789abcdefabcd",
  "display_name": "Example Project",
  "source_kind": "local",
  "source_ref": "example-project",
  "visibility_detected": "unknown",
  "visibility_decision": {
    "status": "needs_review",
    "evidence_digest": null,
    "reviewer": null,
    "reason": null,
    "reviewed_at": null
  },
  "summary_draft": null,
  "technologies": [],
  "evidence": [],
  "classifications": [],
  "scores": [],
  "warnings": [],
  "screenshot_evidence_ids": [],
  "created_at": "2026-07-12T12:00:00Z",
  "updated_at": "2026-07-12T12:00:00Z"
}
```
