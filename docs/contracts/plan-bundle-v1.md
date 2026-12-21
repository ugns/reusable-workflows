# Plan bundle v1 (draft)

Allowlist exactly plan.tfplan, manifest.json, plan.sha256 and plan-summary.json. No symlinks, nested paths, duplicate entries, credentials, state, .terraform, raw plan JSON or arbitrary files. Bound archive and extracted sizes; reject traversal and malformed JSON including duplicate keys. Summary contains only change counts and non-sensitive identifiers; do not publish raw plan output.

Manifest fields: schema (plan-bundle-v1), repository and numeric repository ID, source SHA, caller workflow identity, trusted reusable workflow identity and SHA, run ID and attempt, root, Terraform version, runner OS/architecture, lockfile SHA-256, module content fingerprint, environment, state identity, backend fingerprint, sorted logical profile names, plan SHA-256, summary SHA-256, created-at UTC, has-changes. No role credentials or sensitive backend values. Canonicalize JSON deterministically (UTF-8, sorted keys, no duplicate keys); define exact schema and canonicalization fixtures before implementation.

Attest the manifest digest and bind all payload digests through it; independently verify signed provenance against trusted issuer, repository, workflow identity and immutable revision. Verify artifact ID belongs to expected successful run and attempt using GitHub metadata; reject expired, deleted, ambiguous or mismatched artifacts. Never trust artifact-supplied identity or checksum alone. Require expected source and target from trusted caller context and bind approval to the verified digest. Same-repository promotion only in v1. No fallback to unsigned checksums if attestations unavailable; alternative authenticated transport requires review.

Default maximum age and retention: seven days, configurable downward; enforce age independently of artifact retention. Recheck after approval. Reject no-change plans, mismatched backend/profile sets, source, module/lockfile fingerprints, version or architecture. Apply exact verified bytes, never regenerate a plan. Backend state checks and locks remain mandatory.

Saved plans may contain secrets even when Terraform marks values sensitive. Public GitHub artifacts are not confidential. Do not upload real plans to public repositories without a reviewed confidential transport; v1 may restrict such consumers to validation and non-sensitive test fixtures. Private artifact access is still broader than deployment authorization. Never log plan bytes, raw JSON or credentials. The precise attestation verification CLI/API, confidential transport and schema are implementation review gates.

## Local integrity implementation

The Python library in scripts/plan_bundle.py creates the four payloads and verifies ZIP archives without extracting them to disk. It does not authenticate provenance or authorize deployment.

Canonical JSON is UTF-8, sorted object keys, compact separators, no ASCII escaping of Unicode, no nonfinite numbers, and exactly one trailing LF. Duplicate keys and noncanonical encodings are rejected. The manifest has exactly these fields:

| Fields | Type and constraints |
| --- | --- |
| schema | Literal plan-bundle-v1 |
| repository, caller_workflow, reusable_workflow, runner_os, runner_arch, environment, state_identity | Nonempty strings, at most 1024 characters, no ASCII control characters |
| repository_id, run_id, run_attempt | Positive integers |
| source_sha, reusable_sha | Lowercase 40-character hexadecimal |
| lockfile_sha256, module_sha256, backend_sha256, plan_sha256, summary_sha256 | Lowercase 64-character hexadecimal |
| root | Relative POSIX path, no parent traversal, restricted ASCII path characters |
| terraform_version | Exact stable numeric X.Y.Z |
| profiles | Sorted unique logical state/workload profile names, including terraform-state |
| created_at | UTC timestamp YYYY-MM-DDTHH:MM:SSZ |
| has_changes | Boolean |

Summary has exactly add, change, destroy and other integer counts (0 through 1000000 each); their sum must agree with has_changes. The checksum file is the lowercase plan digest followed by LF.

Plan limit: 128 MiB. Each other ZIP entry is limited to 64 KiB; total archive size is limited to 128 MiB plus three times 64 KiB. Only regular unencrypted entries are allowed. Maximum age is seven days, configurable downward; future timestamps and no-change deployment candidates are rejected.

The verifier requires independently supplied expected values for every manifest field except schema, created_at, summary_sha256 and has_changes. Its returned manifest digest must be bound to trusted signed provenance and approval by subsequent workflow integration. The caller must not construct expected context from the untrusted manifest. No live plan or credentials are used in these tests.
