# reusable-workflows

Reusable GitHub Actions workflows for infrastructure and software delivery. Apache-2.0 licensed, independently consumable and currently unreleased.

Initial scope: Terraform validation, planning and explicitly authorized saved-plan apply. No executable reusable workflows are available yet.

- [Architecture](docs/designs/terraform-workflows.md)
- [Consumer contract](docs/contracts/terraform-consumer.md)
- [Plan bundle contract](docs/contracts/plan-bundle-v1.md)
- [Risks and acceptance gates](docs/accepted-risks.md)
- [Contributing](CONTRIBUTING.md) and [security](SECURITY.md)

Consumers own AWS IAM, state configuration and deployment approvals. Production use is pending acceptance testing.
