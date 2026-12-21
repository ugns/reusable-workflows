# Accepted risks and open acceptance gates

Draft: risks below are identified, not blanket production acceptance.

- GitHub Environment approval availability varies by plan and visibility. Consumer governance and IAM remain authoritative; missing independently verified protection blocks deployment.
- Saved plans may contain secrets; public artifact transport is not confidential. Private artifact readers may still see sensitive data. Confidential transport and attestation compatibility must be resolved before production.
- Repository-local concurrency cannot coordinate different repositories; backend locking is required. State checks do not detect every external drift event.
- Terraform executes provider/module code; trusted revisions and pinned dependencies are required. Lockfiles do not pin module contents.
- Ephemeral runners reduce credential persistence; abrupt termination may prevent cleanup. Persistent runners are unsupported initially.
- Pending live gates: nested post-action ordering, OIDC, role chaining, identity denial, saved-plan portability (including aliases and different runtime role ARNs), session expiration, long applies, backend locks and cross-tenant denial.
- Pending workflow gates: attestation identity verification, protected environment enforcement, artifact confidentiality, negative tests and exact dependency pin verification.

Offline development is authorized; live AWS testing, releases and deployment require explicit authorization. No production adoption until relevant gates are reviewed and passed.
