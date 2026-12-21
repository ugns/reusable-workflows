# Terraform cross-run acceptance testing

These manually dispatched workflows use a provider-free terraform_data fixture and the local backend. No cloud credentials, OIDC permissions, or external infrastructure are needed. The integration-test GitHub environment must be dedicated to testing and contain no production secrets. Configure any desired environment protection before dispatching.

After review and merge, dispatch the plan on main:

```bash
gh workflow run integration-plan.yml --ref main
```

Review the completed plan and its summary. After explicit authorization, use the summary command to dispatch integration-apply.yml on the same branch with the actual plan_run_id and plan_attempt. Expect one resource added and a successful verification with no remaining changes.

## Negative cases

With explicit authorization for each apply dispatch, test an incorrect run ID, incorrect attempt, unrelated workflow run, missing artifact, and a plan from an older commit after main advances naturally. Each must fail before terraform apply. Do not delete artifacts or change main solely to manufacture a failure without approval.

## Limits

Local state disappears when the apply runner is retired. The immediate post-apply verification exercises the resulting state on that runner, but subsequent runs start empty. Persistent-state lifecycle, replay protection based on remote state, and provider authentication require consumer integration testing. No automatic apply or release is configured. Artifact retention inherits GitHub policy.
