import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ValidationContract(unittest.TestCase):
    def test_external_actions_are_pinned(self):
        for workflow in (ROOT / ".github/workflows").glob("*.yml"):
            for ref in re.findall(r"uses:\s*([^\s#]+)", workflow.read_text()):
                if not ref.startswith("./"):
                    self.assertRegex(ref, r"@[0-9a-f]{40}$")

    def test_validation_has_no_aws_or_write_permissions(self):
        workflow = (ROOT / "actions/terraform-validate/action.yml").read_text()
        self.assertNotIn("id-token:", workflow)
        self.assertNotIn("actions-configure-terraform-aws", workflow)
        self.assertNotRegex(workflow, r":\s*write\b")
        self.assertIn("persist-credentials: false", (ROOT / ".github/workflows/terraform-validate.yml").read_text())
        self.assertIn("init -backend=false", workflow)
        self.assertIn("-lockfile=readonly", workflow)
        self.assertIn("terraform fmt -check -recursive", workflow)
        self.assertIn("terraform validate", workflow)

    def test_input_validation_runtime(self):
        import os
        import subprocess
        import sys
        import tempfile

        workflow = (ROOT / "actions/terraform-validate/action.yml").read_text()
        script = workflow.split("python3 - <<'PY'\n", 1)[1].split("\n        PY", 1)[0]
        import textwrap
        script = textwrap.dedent(script)
        with tempfile.TemporaryDirectory() as directory:
            base = pathlib.Path(directory)
            (base / "nested").mkdir()
            cases = [
                (".", "1.17.3", True),
                ("nested", "1.17.3", True),
                ("../outside", "1.17.3", False),
                ("/tmp", "1.17.3", False),
                ("missing", "1.17.3", False),
                ("", "1.17.3", False),
                ("$(echo injected)", "1.17.3", False),
                (".", "latest", False),
                (".", "1.17", False),
                (".", "1.17.3; echo injected", False),
            ]
            for root, version, expected in cases:
                with self.subTest(root=root, version=version):
                    result = subprocess.run(
                        [sys.executable, "-c", script],
                        env={**os.environ, "ROOT": root, "VERSION": version,
                             "GITHUB_WORKSPACE": directory},
                        capture_output=True,
                    )
                    self.assertEqual(result.returncode == 0, expected, result.stderr)
            (base / "nested" / "escape").symlink_to("/tmp")
            result = subprocess.run(
                [sys.executable, "-c", script],
                env={**os.environ, "ROOT": "nested", "VERSION": "1.17.3",
                     "GITHUB_WORKSPACE": directory},
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)


class DeploymentContract(unittest.TestCase):
    def test_environment_and_version(self):
        for kind in ("plan", "apply"):
            workflow = (ROOT / f".github/workflows/terraform-{kind}.yml").read_text()
            self.assertIn("environment: ${{ inputs.environment }}", workflow)
            self.assertIn("cat .terraform-version", (ROOT / f"actions/terraform-{kind}/action.yml").read_text())

    def test_plan_handoff(self):
        workflow = (ROOT / "actions/terraform-plan/action.yml").read_text()
        for expected in ("-detailed-exitcode", "actions/upload-artifact@", "GITHUB_STEP_SUMMARY",
                         "plan_run_id=", "plan_attempt=", "No deployment required"):
            self.assertIn(expected, workflow)

    def test_apply_verification(self):
        workflow = (ROOT / "actions/terraform-apply/action.yml").read_text()
        for expected in ("workflow_dispatch", "actions/download-artifact@", "git/ref/heads/",
                         "terraform apply", "terraform plan -input=false -no-color -detailed-exitcode",
                         'exit "$code"', "GITHUB_STEP_SUMMARY"):
            self.assertIn(expected, workflow)
        self.assertLess(workflow.index("terraform apply"), workflow.index("Verify resulting state"))

    def test_artifact_and_aws_contract(self):
        for kind, mode in (("plan", "PLAN"), ("apply", "DEPLOY")):
            workflow = (ROOT / f".github/workflows/terraform-{kind}.yml").read_text()
            for expected in ("TERRAFORM_PLAN_ARTIFACT_PASSWORD", "inputs.aws-authentication", f"AWS_TERRAFORM_BROKER_{mode}_ROLE_ARN", "inputs.backend-key"):
                self.assertIn(expected, workflow)
            action = (ROOT / f"actions/terraform-{kind}/action.yml").read_text()
            for expected in ("github.event.repository.visibility", "gpg-v1", "plain-v1", "inputs.plan-artifact-password"):
                self.assertIn(expected, action)
        self.assertIn("github.event_name != 'pull_request'", (ROOT / "actions/terraform-plan/action.yml").read_text())
