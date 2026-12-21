# Terraform usage

All workflows accept working-directory (default .) and an optional terraform-version override. Otherwise read .terraform-version at the repository root. Use the same version and root for plan and apply.

Plan and apply require an environment. Use the same target configuration, workspace, backend and variables for both; separate authorization environments are supported when equivalent target configuration is maintained. GitHub environment variables are not automatically exported to Terraform. Plan publishes a job summary and uploads a native saved-plan artifact only when changes exist. The summary includes run ID, attempt, target details and a dispatch command for the consumer apply workflow (apply-workflow input, default terraform-apply.yml). Apply requires a separate workflow_dispatch, plan-run-id, plan-attempt, environment, and optionally plan-workflow (caller workflow filename, default terraform-plan.yml). The caller grants contents: read and actions: read for apply. Configure required human reviewers on the environment if supported. Apply checks successful same-repository plan run metadata, workflow identity, attempt and commit, then checks the current target branch tip immediately before applying. After successful apply, a fresh plan verifies no remaining changes (exit 0 succeeds, 1 or 2 fails). The summary distinguishes apply failure from verification failure. Use main or another consumer-selected deployment branch. A branch check is not an atomic lock; Terraform backend locking and stale-state checks still apply.

Consumers own authentication, backend persistence, trusted triggers and artifact confidentiality. Public artifacts and summaries may expose sensitive information. Remote execution backends without local saved plans need a different workflow. Custom authentication steps cannot be injected into reusable workflow jobs; use consumer-owned jobs when needed.

Example caller apply job (inside a workflow_dispatch workflow with matching string inputs):

```yaml
jobs:
  apply:
    permissions:
      contents: read
      actions: read
    uses: ugns/reusable-workflows/.github/workflows/terraform-apply.yml@COMMIT_SHA
    with:
      plan-run-id: ${{ inputs.plan_run_id }}
      plan-attempt: ${{ inputs.plan_attempt }}
      environment: production
```
