# Terraform usage

All workflows accept working-directory (default .) and an optional terraform-version override. Otherwise read .terraform-version at the repository root. Use the same version and root for plan and apply.

Plan and apply require a target environment input. Only the apply wrapper binds the job to a GitHub environment; plan uses the input as deployment metadata so AWS OIDC plan subjects remain branch or pull-request based. Use the same target configuration, workspace, backend and variables for both; custom jobs own their authorization environments. GitHub environment variables are not automatically exported to Terraform. Plan publishes a job summary and uploads a native saved-plan artifact only when changes exist. The summary includes run ID, attempt, target details and a dispatch command for the consumer apply workflow (apply-workflow input, default terraform-apply.yml). Apply requires a separate workflow_dispatch, plan-run-id, plan-attempt, environment, and optionally plan-workflow (caller workflow filename, default terraform-plan.yml). The caller grants contents: read and actions: read for apply. Configure required human reviewers on the environment if supported. Apply checks successful same-repository plan run metadata, workflow identity, attempt and commit, then checks the current target branch tip immediately before applying. After successful apply, a fresh plan verifies no remaining changes (exit 0 succeeds, 1 or 2 fails). The summary distinguishes apply failure from verification failure. Use main or another consumer-selected deployment branch. A branch check is not an atomic lock; Terraform backend locking and stale-state checks still apply.

Optional aws-authentication enables the centralized UGNS OIDC action with mode-specific organization role variables, optional aws-workload-roles JSON and aws-region. Set backend-key for a partial S3 backend; configure terraform-state and terraform-workload profiles in Terraform. Callers must grant id-token: write to plan/apply (including non-AWS callers due to reusable workflow permission negotiation); validation remains read-only. Consumers own backend persistence and trusted triggers. Public deployment artifacts use GPG AES256 symmetric encryption with integrity checking; pass TERRAFORM_PLAN_ARTIFACT_PASSWORD explicitly to both workflows. Private/internal artifacts are plain. Unknown visibility fails closed. Only push and workflow_dispatch plans can publish deployment artifacts. Set publish-plan: false (boolean workflow input or string composite input) for plan-only execution, including offline CI; no artifact password is needed and no apply dispatch command is emitted. Apply uses the recorded format and rejects plaintext in public repositories. Old artifacts must be regenerated. Summaries and logs are not encrypted. Generated auxiliary files must be reproducible at apply time; this workflow transfers only the saved plan. Remote execution backends without local saved plans need a different workflow. Custom authentication steps cannot be injected into reusable workflow jobs; use consumer-owned jobs with the composite actions below.

Example caller apply job (inside a workflow_dispatch workflow with matching string inputs):

```yaml
jobs:
  apply:
    permissions:
      contents: read
      actions: read
      id-token: write
    uses: ugns/reusable-workflows/.github/workflows/terraform-apply.yml@COMMIT_SHA
    with:
      plan-run-id: ${{ inputs.plan_run_id }}
      plan-attempt: ${{ inputs.plan_attempt }}
      environment: production
```

## Custom authentication

For provider-specific authentication, own the caller job: checkout, authenticate (AWS OIDC, GitHub App, or other provider), then invoke `ugns/reusable-workflows/actions/terraform-plan@COMMIT_SHA` or `actions/terraform-apply@COMMIT_SHA` in that same job. Pass `plan-artifact-password` explicitly as a secret input. The caller owns permissions, environment, trusted triggers and concurrency. The composite actions do not authenticate providers. Validation is also available as `actions/terraform-validate`. Auxiliary generated files remain a consumer-owned exception. Reusable wrappers pin the composite implementation to an immutable commit; update that pin when changing actions.

Saved-plan manifests bind the artifact payload digest, format, repository, commit, run, attempt, Terraform version, working directory, backend key, target environment and dependency lockfile digest (or absence). Apply rejects missing, mismatched or expired manifests before unpacking. The manifest expires after 24 hours independently of artifact retention. Regenerate plans when upgrading both actions to this format. Temporary plan files are removed after execution. Terraform plan and apply use a 60-second lock timeout.
