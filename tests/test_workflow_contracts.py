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
        workflow = (ROOT / ".github/workflows/terraform-validate.yml").read_text()
        self.assertNotIn("id-token:", workflow)
        self.assertNotIn("actions-configure-terraform-aws", workflow)
        self.assertNotRegex(workflow, r":\s*write\b")
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("init -backend=false", workflow)
        self.assertIn("-lockfile=readonly", workflow)
        self.assertIn("terraform fmt -check -recursive", workflow)
        self.assertIn("terraform validate", workflow)
