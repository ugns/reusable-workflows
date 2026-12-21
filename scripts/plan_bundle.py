"""Local plan bundle integrity only. This does not establish provenance."""
import datetime as dt
import hashlib
import json
import pathlib
import re
import stat
import zipfile

FILES = {"plan.tfplan", "manifest.json", "plan.sha256", "plan-summary.json"}
MAX_PLAN = 128 * 1024 * 1024
MAX_JSON = 64 * 1024
FIELDS = set("""schema repository repository_id source_sha caller_workflow
reusable_workflow reusable_sha run_id run_attempt root terraform_version
runner_os runner_arch lockfile_sha256 module_sha256 environment state_identity
backend_sha256 profiles plan_sha256 summary_sha256 created_at has_changes""".split())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value
    return result


def parse(raw):
    require(len(raw) <= MAX_JSON, "JSON too large")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    require(canonical(value) == raw, "Noncanonical JSON")
    return value


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_manifest(m, now, max_age=7 * 86400):
    require(type(m) is dict and set(m) == FIELDS, "Invalid manifest fields")
    require(m["schema"] == "plan-bundle-v1", "Invalid schema")
    for key in ("repository_id", "run_id", "run_attempt"):
        require(type(m[key]) is int and m[key] > 0, "Invalid numeric identity")
    for key in ("source_sha", "reusable_sha"):
        require(type(m[key]) is str and re.fullmatch("[0-9a-f]{40}", m[key]), "Invalid revision")
    for key in ("lockfile_sha256", "module_sha256", "backend_sha256",
                "plan_sha256", "summary_sha256"):
        require(type(m[key]) is str and re.fullmatch("[0-9a-f]{64}", m[key]), "Invalid digest")
    for key in FIELDS - {"repository_id", "run_id", "run_attempt", "profiles", "has_changes"}:
        require(type(m[key]) is str and 0 < len(m[key]) <= 1024
                and not any(ord(c) < 32 for c in m[key]), "Invalid text field")
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", m["terraform_version"]), "Invalid version")
    root = pathlib.PurePosixPath(m["root"])
    require(not root.is_absolute() and ".." not in root.parts
            and re.fullmatch(r"[A-Za-z0-9_./-]+", m["root"]), "Invalid root")
    profiles = m["profiles"]
    require(type(profiles) is list and all(type(p) is str and
            re.fullmatch(r"terraform-(state|workload(?:-[a-z0-9_-]+)?)", p)
            for p in profiles), "Invalid profiles")
    require(profiles == sorted(set(profiles)) and "terraform-state" in profiles, "Invalid profile set")
    require(type(m["has_changes"]) is bool, "Invalid change flag")
    require(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", m["created_at"]), "Invalid timestamp")
    created = dt.datetime.fromisoformat(m["created_at"].replace("Z", "+00:00"))
    require(0 < max_age <= 7 * 86400, "Invalid maximum age")
    require(0 <= (now - created).total_seconds() <= max_age, "Expired or future bundle")


def validate_summary(summary, has_changes):
    require(type(summary) is dict and set(summary) == {"add", "change", "destroy", "other"}, "Invalid summary")
    require(all(type(n) is int and 0 <= n <= 1000000 for n in summary.values()), "Invalid counts")
    require(bool(sum(summary.values())) == has_changes, "Inconsistent change flag")


def create_bundle(plan, metadata, summary, now):
    require(type(plan) is bytes and 0 < len(plan) <= MAX_PLAN, "Invalid plan size")
    summary_bytes = canonical(summary)
    manifest = dict(metadata, schema="plan-bundle-v1", plan_sha256=digest(plan),
                    summary_sha256=digest(summary_bytes))
    validate_manifest(manifest, now)
    validate_summary(summary, manifest["has_changes"])
    return {"plan.tfplan": plan, "manifest.json": canonical(manifest),
            "plan.sha256": (digest(plan) + "\n").encode("ascii"),
            "plan-summary.json": summary_bytes}


def verify_bundle(archive, expected, now, max_age=7 * 86400):
    """Verify local bytes and expected metadata; caller MUST verify signed provenance separately."""
    require(pathlib.Path(archive).stat().st_size <= MAX_PLAN + 3 * MAX_JSON, "Archive too large")
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        require(len(entries) == 4 and {e.filename for e in entries} == FILES, "Invalid archive entries")
        data = {}
        for e in entries:
            mode = (e.external_attr >> 16) & 0xffff
            require(not e.is_dir() and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                    and not e.flag_bits & 1, "Invalid archive entry type")
            limit = MAX_PLAN if e.filename == "plan.tfplan" else MAX_JSON
            require(0 < e.file_size <= limit, "Invalid entry size")
            with z.open(e) as stream:
                data[e.filename] = stream.read(limit + 1)
            require(len(data[e.filename]) == e.file_size, "Invalid extracted size")
    m = parse(data["manifest.json"])
    validate_manifest(m, now, max_age)
    validate_summary(parse(data["plan-summary.json"]), m["has_changes"])
    require(digest(data["plan.tfplan"]) == m["plan_sha256"], "Plan digest mismatch")
    require(data["plan.sha256"] == (m["plan_sha256"] + "\n").encode("ascii"), "Checksum mismatch")
    require(digest(data["plan-summary.json"]) == m["summary_sha256"], "Summary digest mismatch")
    require(set(expected) == FIELDS - {"schema", "created_at", "summary_sha256", "has_changes"}, "Incomplete expected context")
    require(all(m[k] == v for k, v in expected.items()), "Context mismatch")
    require(m["has_changes"], "No-change plan")
    return data, digest(data["manifest.json"])
