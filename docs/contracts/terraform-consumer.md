# Terraform consumer contract (draft v1)

All workflows use workflow_call. Inputs below are proposed, not implemented. Callers pin workflow commit SHAs and use reviewed caller configuration. No implicit secrets inheritance.

| Input | Type | Required / default |
|---|---|---|
| working-directory | string | . |
| terraform-version | string | exact version required |
| aws-region | string | plan/apply required |
| broker-role | string | plan/apply required |
| state-role | string | plan/apply required |
| workload-role | string | optional, empty |
| workload-roles | string | optional JSON object, {} |
| backend-config | string | optional JSON object of non-secret backend settings |
| environment | string | plan/apply required, trusted target |
| state-identity | string | plan/apply required, canonical consumer-defined state target |
| plan-artifact-id | string | apply required |
| plan-run-id | string | apply required |
| plan-run-attempt | string | apply required |
| source-sha | string | apply required |
| plan-digest | string | apply required, trusted reviewed digest |

Validation uses only the first two inputs. Plan outputs artifact-id, run-id, run-attempt, source-sha, plan-digest and has-changes (string true/false). Apply outputs no credentials or sensitive plan data. Validate permissions: contents: read; plan: contents: read, id-token: write, attestations: write (plus narrowly required artifact permissions); apply verification: contents: read, actions: read, attestations: read; deploy job additionally id-token: write. Caller grants only required permissions; called workflows cannot elevate them. Exact permissions and GitHub API behavior require implementation tests.

Authentication dependency: `ugns/actions-configure-terraform-aws@daad67358c395607d53841f03896c735b24046bd`. Pass role inputs directly; use terraform-state, terraform-workload (optional), terraform-workload-<name> (additional). State-only and named-only supported. No global AWS_PROFILE, ambient credentials, override of exported AWS SDK settings or explicit cleanup. Run once per ephemeral Linux job with Python 3.9+ and AWS CLI v2. Do not transfer action outputs containing file paths between jobs.

Consumers supply distinct plan/deploy role ARNs with identical logical profile sets, backend configuration and Terraform configuration. Backend configuration must not include credentials or role-specific session settings. State-only consumers may use non-AWS providers but must separately establish their provider authorization; arbitrary provider credentials are not part of v1. AWS state may be centralized or independently managed. Caller owns trusted triggers, reviewer policy, IAM and state locking. See the [authentication consumer contract](https://github.com/ugns/actions-configure-terraform-aws/blob/daad67358c395607d53841f03896c735b24046bd/docs/consumer-contract.md).

Public repositories must not upload sensitive plans as publicly accessible artifacts. A supported confidential artifact transport or explicitly non-sensitive fixture is required; private repositories must restrict artifact access and verify attestation availability. No production use until acceptance gates pass.

## Validation implementation

The validation workflow uses ubuntu-latest and tests Terraform 1.17.3. Consumers specify an exact stable X.Y.Z version and a relative root containing Terraform configuration. Symlinks are unsupported. Commit provider lockfiles for roots with external providers; initialization is read-only and may download modules/providers from their registries. No AWS access is required. This is not a network-isolated workflow. Do not pass secrets to validation.

Example (replace COMMIT_SHA with a reviewed full SHA):

```yaml
jobs:
  validate:
    permissions:
      contents: read
    uses: ugns/reusable-workflows/.github/workflows/terraform-validate.yml@COMMIT_SHA
    with:
      terraform-version: '1.17.3'
      working-directory: '.'
```
