import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ValidationContract(unittest.TestCase):
    def test_external_actions_are_pinned(self):
        for workflow in list((ROOT / ".github/workflows").glob("*.yml")) + list((ROOT / "actions").glob("*/action.yml")):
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
            if kind == "apply":
                self.assertIn("    environment: ${{ inputs.environment }}", workflow)
            else:
                self.assertNotIn("\n    environment:", workflow)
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
        action = (ROOT / "actions/terraform-plan/action.yml").read_text()
        guard = "inputs.publish-plan == 'true' && steps.plan.outputs.has-changes == 'true' && (github.event_name == 'push' || github.event_name == 'workflow_dispatch')"
        self.assertEqual(action.count("if: " + guard), 3)
        self.assertIn('PUBLISH_PLAN: ${{ inputs.publish-plan }}', action)
        self.assertIn('Plan only; no deployment artifact uploaded.', action)
        wrapper = (ROOT / ".github/workflows/terraform-plan.yml").read_text()
        self.assertIn("publish-plan: ${{ inputs.publish-plan }}", wrapper)
        ci = (ROOT / ".github/workflows/ci.yml").read_text()
        self.assertIn("publish-plan: false", ci)
        self.assertNotIn("secrets:", ci)

    def test_artifact_roundtrip(self):
        import os
        import subprocess
        import tempfile
        import textwrap
        def script(kind, name):
            content = (ROOT / f"actions/terraform-{kind}/action.yml").read_text()
            return textwrap.dedent(content.split(f"- name: {name}\n", 1)[1].split("run: |\n", 1)[1].split("\n    - ", 1)[0])
        package = script("plan", "Package deployment plan")
        unpack = script("apply", "Unpack deployment plan")
        for visibility, password, expected in (("public", "test-only-password", True), ("public", "", False), ("private", "", True), ("internal", "", True), ("", "", False)):
            with self.subTest(visibility=visibility, password=bool(password)), tempfile.TemporaryDirectory() as directory:
                root = pathlib.Path(directory)
                home = root / "gnupg"
                home.mkdir(mode=0o700)
                (root / "terraform.tfplan").write_bytes(b"test plan bytes")
                env = {**os.environ, "RUNNER_TEMP": directory, "GNUPGHOME": str(home), "VISIBILITY": visibility, "PLAN_PASSWORD": password}
                result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", package], env=env, capture_output=True)
                self.assertEqual(result.returncode == 0, expected, result.stderr)
                if not expected:
                    continue
                artifact = root / "plan-artifact"
                artifact.rename(root / "saved-plan")
                if visibility == "public":
                    self.assertFalse((root / "saved-plan/terraform.tfplan").exists())
                result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", unpack], env=env, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((root / "saved-plan/terraform.tfplan").read_bytes(), b"test plan bytes")
                if visibility != "public":
                    result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", unpack], env={**env, "VISIBILITY": "public"}, capture_output=True)
                    self.assertNotEqual(result.returncode, 0)

    def test_manifest_contract(self):
        plan = (ROOT / "actions/terraform-plan/action.yml").read_text()
        apply = (ROOT / "actions/terraform-apply/action.yml").read_text()
        self.assertIn("Generate plan manifest", plan)
        self.assertLess(apply.index("Verify plan manifest"), apply.index("Unpack deployment plan"))
        for field in ("repo", "sha", "run", "attempt", "version", "root", "key", "environment", "lock", "format", "digest"):
            self.assertIn(f".{field} == ${field}", apply)
        self.assertIn("($now - .created) <= 86400", apply)
        for action in (plan, apply):
            self.assertIn("-lock-timeout=60s", action)
            self.assertIn("Cleanup temporary plan files", action)

    def test_manifest_runtime(self):
        import json
        import os
        import subprocess
        import tempfile
        import textwrap
        import time

        def script(kind, name):
            content = (ROOT / f"actions/terraform-{kind}/action.yml").read_text()
            return textwrap.dedent(content.split(f"- name: {name}\n", 1)[1].split("run: |\n", 1)[1].split("\n    - ", 1)[0])

        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            artifact = root / "plan-artifact"
            artifact.mkdir()
            (artifact / "format").write_text("plain-v1\n")
            (artifact / "terraform.tfplan").write_bytes(b"test plan")
            (root / ".terraform.lock.hcl").write_text("test lock")
            env = {**os.environ, "RUNNER_TEMP": directory, "GITHUB_REPOSITORY": "test/repo",
                   "GITHUB_SHA": "test-sha", "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1",
                   "PLAN_RUN": "123", "PLAN_ATTEMPT": "1", "ROOT": ".", "VERSION": "1.17.3",
                   "BACKEND_KEY": "test/repo/terraform.tfstate", "TARGET_ENV": "test"}
            def run(kind, name, overrides=None):
                return subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script(kind, name)],
                                      cwd=root, env={**env, **(overrides or {})}, capture_output=True)
            result = run("plan", "Generate plan manifest")
            self.assertEqual(result.returncode, 0, result.stderr)
            saved = root / "saved-plan"
            artifact.rename(saved)
            result = run("apply", "Verify plan manifest")
            self.assertEqual(result.returncode, 0, result.stderr)
            for field in ("PLAN_RUN", "PLAN_ATTEMPT", "GITHUB_SHA", "VERSION", "ROOT", "BACKEND_KEY", "TARGET_ENV"):
                with self.subTest(field=field):
                    self.assertNotEqual(run("apply", "Verify plan manifest", {field: "wrong"}).returncode, 0)
            payload = saved / "terraform.tfplan"
            payload.write_bytes(b"tampered")
            self.assertNotEqual(run("apply", "Verify plan manifest").returncode, 0)
            payload.write_bytes(b"test plan")
            manifest = saved / "manifest.json"
            data = json.loads(manifest.read_text())
            data["created"] = int(time.time()) - 86401
            manifest.write_text(json.dumps(data))
            self.assertNotEqual(run("apply", "Verify plan manifest").returncode, 0)
            manifest.unlink()
            self.assertNotEqual(run("apply", "Verify plan manifest").returncode, 0)
