import unittest
from scripts.terraform_plan import backend_arguments, summarize


class PlanningTests(unittest.TestCase):
    def test_backend(self):
        self.assertEqual(backend_arguments('{"bucket":"example","key":"owner/repo/state"}'),
            ["-backend-config=bucket=example", "-backend-config=encrypt=true",
             "-backend-config=key=owner/repo/state", "-backend-config=profile=terraform-state",
             "-backend-config=use_lockfile=true"])

    def test_reject_backend(self):
        for raw in ('{"access_key":"secret"}', '{"profile":"deploy"}',
                    '{"encrypt":false}', '{"use_lockfile":false}',
                    '{"bucket":"a","bucket":"b"}', '[]', '{"endpoints":{}}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                backend_arguments(raw)

    def test_summary(self):
        plan = {"format_version":"1.2", "resource_changes":[
            {"address":"secret-name", "change":{"actions":["delete","create"],"before":"secret"}},
            {"change":{"actions":["update"]}},
            {"change":{"actions":["no-op"]}}],
            "output_changes":{"secret-output":{"actions":["create"],"after":"secret"}}}
        self.assertEqual(summarize(plan), dict(add=1, change=1, destroy=1, other=1))

    def test_reject_plan(self):
        for plan in ({"format_version":"2.0"}, {"format_version":"1.2","complete":False},
                     {"format_version":"1.2","errored":True},
                     {"format_version":"1.2","resource_changes":[{"change":{"actions":["unknown"]}}]}):
            with self.assertRaises(ValueError):
                summarize(plan)
