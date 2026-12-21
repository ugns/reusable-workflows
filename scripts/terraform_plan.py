"""Offline planning input and summary primitives; no AWS or Terraform calls."""
import json
import re


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate input key")
        result[key] = value
    return result


def _object(raw):
    if len(raw.encode("utf-8")) > 65536:
        raise ValueError("Input too large")
    value = json.loads(raw, object_pairs_hook=_unique)
    if type(value) is not dict:
        raise ValueError("Expected JSON object")
    return value


def backend_arguments(raw):
    """Restricted S3 backend overrides; never accept credential or endpoint overrides."""
    values = _object(raw)
    allowed = {"bucket", "key", "region", "encrypt", "use_lockfile", "profile"}
    if not set(values) <= allowed:
        raise ValueError("Unsupported backend setting")
    for key, value in values.items():
        if key in {"encrypt", "use_lockfile"}:
            if value is not True:
                raise ValueError("Encryption and locking cannot be disabled")
        elif type(value) is not str or not value or any(ord(c) < 32 for c in value):
            raise ValueError("Invalid backend value")
    if values.get("profile", "terraform-state") != "terraform-state":
        raise ValueError("Invalid state profile")
    values.update(profile="terraform-state", encrypt=True, use_lockfile=True)
    return ["-backend-config=" + key + "=" +
            (str(value).lower() if type(value) is bool else value)
            for key, value in sorted(values.items())]


def summarize(plan):
    """Return counts only; never return resource names, values or raw JSON."""
    if type(plan) is not dict or not re.fullmatch(r"1\.\d+", plan.get("format_version", "")):
        raise ValueError("Unsupported plan JSON format")
    if plan.get("errored") or plan.get("complete") is False:
        raise ValueError("Incomplete or errored plan")
    counts = dict(add=0, change=0, destroy=0, other=0)
    for resource in plan.get("resource_changes", []):
        actions = resource["change"]["actions"]
        if actions == ["no-op"]:
            if resource.get("previous_address") or resource["change"].get("importing"):
                counts["other"] += 1
        elif actions == ["create"]:
            counts["add"] += 1
        elif actions == ["update"]:
            counts["change"] += 1
        elif actions == ["delete"]:
            counts["destroy"] += 1
        elif actions in (["create", "delete"], ["delete", "create"]):
            counts["add"] += 1
            counts["destroy"] += 1
        elif actions in (["read"], ["forget"], ["create", "forget"]):
            counts["other"] += 1
        else:
            raise ValueError("Unsupported resource action")
    for output in plan.get("output_changes", {}).values():
        if output["actions"] != ["no-op"]:
            counts["other"] += 1
    return counts
