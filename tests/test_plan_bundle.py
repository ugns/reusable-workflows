import datetime as dt
import pathlib
import tempfile
import unittest
import zipfile

from scripts import plan_bundle as b


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.now = dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc)
        self.metadata = dict(repository="example/repo", repository_id=1,
            source_sha="a"*40, caller_workflow="caller.yml",
            reusable_workflow="plan.yml", reusable_sha="b"*40,
            run_id=2, run_attempt=1, root=".", terraform_version="1.17.3",
            runner_os="Linux", runner_arch="X64", lockfile_sha256="c"*64,
            module_sha256="d"*64, environment="production", state_identity="example",
            backend_sha256="e"*64, profiles=["terraform-state"],
            created_at="2026-12-20T00:00:00Z", has_changes=True)
        self.data = b.create_bundle(b"synthetic plan", self.metadata,
            dict(add=1, change=0, destroy=0, other=0), self.now)
        self.expected = {k:v for k,v in b.parse(self.data["manifest.json"]).items()
                         if k not in {"schema", "created_at", "summary_sha256", "has_changes"}}

    def verify(self, data, expected=None, now=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "bundle.zip"
            with zipfile.ZipFile(path, "w") as z:
                for name, raw in data.items():
                    z.writestr(name, raw)
            return b.verify_bundle(path, self.expected if expected is None else expected,
                                   self.now if now is None else now)

    def test_roundtrip(self):
        data, manifest_digest = self.verify(self.data)
        self.assertEqual(data, self.data)
        self.assertEqual(manifest_digest, b.digest(data["manifest.json"]))

    def test_rejections(self):
        for name, raw in [("plan.tfplan", b"tampered"), ("plan.sha256", b"bad"),
                          ("plan-summary.json", b"{}"), ("../escape", b"x"),
                          ("manifest.json", b'{"schema":1,"schema":2}')]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify(dict(self.data, **{name:raw}))
        with self.assertRaises(ValueError):
            self.verify(self.data, dict(self.expected, run_id=99))
        with self.assertRaises(ValueError):
            self.verify(self.data, {})
        with self.assertRaises(ValueError):
            self.verify(self.data, now=self.now + dt.timedelta(days=8))

    def test_archive_entry_types(self):
        import stat
        import warnings
        for kind in ("duplicate", "symlink", "directory"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                path = pathlib.Path(tmp) / "bundle.zip"
                with zipfile.ZipFile(path, "w") as z:
                    for name, raw in self.data.items():
                        if kind == "symlink" and name == "plan.tfplan":
                            entry = zipfile.ZipInfo(name)
                            entry.create_system = 3
                            entry.external_attr = (stat.S_IFLNK | 0o777) << 16
                            z.writestr(entry, raw)
                        else:
                            z.writestr(name, raw)
                    if kind == "duplicate":
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore", UserWarning)
                            z.writestr("plan.tfplan", b"duplicate")
                    if kind == "directory":
                        z.writestr("extra/", b"")
                with self.assertRaises(ValueError):
                    b.verify_bundle(path, self.expected, self.now)

    def test_future_and_no_change(self):
        with self.assertRaises(ValueError):
            self.verify(self.data, now=self.now - dt.timedelta(seconds=1))
        metadata = dict(self.metadata, has_changes=False)
        data = b.create_bundle(b"synthetic plan", metadata,
                               dict(add=0, change=0, destroy=0, other=0), self.now)
        expected = dict(self.expected, plan_sha256=b.digest(data["plan.tfplan"]))
        with self.assertRaisesRegex(ValueError, "No-change"):
            self.verify(data, expected)
