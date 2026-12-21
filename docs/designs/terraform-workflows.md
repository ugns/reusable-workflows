# Terraform reusable workflows — proposed v1 design

Status: draft for review; not production-ready.

## Architecture
Expose independent workflow_call entry points terraform-validate.yml, terraform-plan.yml and terraform-apply.yml. Consumers own their triggers, IAM, state and deployment approval policy. No organization-specific configuration is embedded. Use ephemeral Linux runners, exact Terraform versions, reviewed full-SHA action dependencies and read-only provider lockfiles. Validation has no AWS identity. Plan and apply independently invoke the authentication action once per job; never implement credential handling or cleanup here.

## Trust boundaries
Treat caller inputs, event payloads, archives and Terraform configuration as untrusted until validated. Terraform providers, modules and external data sources execute code; credentialed planning is restricted to reviewed trusted revisions, never arbitrary fork code or pull_request_target checkout of untrusted code. Do not interpolate inputs into shell source; pass validated values through environment or argument arrays. Reject absolute paths, traversal and symlink escapes. Do not run consumer scripts as library verification code. Use inline library-owned verification or a separately reviewed helper pinned to an immutable SHA; never resolve helper code from the caller checkout or mutable branch.

## Lifecycle
Validate: checkout exact revision, fmt check, init -backend=false, validate. Plan: checkout trusted revision, initialize identical backend settings, plan -out with detailed exit code (0 no changes, 2 changes, 1 failure), package and attest only allowlisted files. Apply: verify provenance and target before approval; require consumer-controlled protected environment; after approval reverify bytes and freshness, checkout exact planned revision, initialize same backend, independently authenticate deploy roles, apply only the saved plan. No implicit replan, destroy mode, arbitrary CLI arguments or auto-approve bypass. A no-change plan is not applied.

Use separate broker/state/workload roles for plan and apply; IAM is the actual boundary. Planning may require narrowly scoped lock writes/deletes but no state-object or workload mutations. Apply must not accept plan role assignments as an authorization mechanism; IAM must deny escalation. Keep profile names, backend settings, Terraform version, OS/architecture, provider lockfile and module content identical. Pin remote module revisions; lockfiles do not lock modules. Never transfer .terraform or AWS configuration.

## Authorization and concurrency
Initial supported approval mechanism: pre-existing consumer GitHub Environment with required human reviewers, self-review prevention, restricted deployment refs and bypass disabled where supported. Environment name is trusted caller configuration. A name alone is not proof of protection. Verify protection via trusted governance evidence or a suitably authorized independent check; if unavailable, do not enable apply. Alternative approval mechanisms require a separately reviewed design. No boolean approval bypass. Reviewers must see source revision, target and plan digest before authorizing. Restrict deploy OIDC trust independently of workflow inputs. Consumer owners may change their policy; the library is not an independent IAM authority.

Serialize applies by canonical state identity within the caller repository; cancel-in-progress false. GitHub concurrency is repository-local and may replace pending jobs; backend locking is mandatory for shared state. Reject expired/stale plans; Terraform state checks are additional protection, not proof that external resources have not drifted.

## Delivery
Implement validation, bundle verification, plan, apply, then examples. Offline tests cover malformed inputs, artifact tampering, provenance mismatches, profile sets, shell injection, path escapes and no-change/error handling. Live acceptance requires separate authorization. See [consumer contract](../contracts/terraform-consumer.md), [bundle contract](../contracts/plan-bundle-v1.md) and [risks](../accepted-risks.md).
