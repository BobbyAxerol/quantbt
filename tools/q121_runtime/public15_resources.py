"""Apply the owner-approved retention amendment without changing frozen plans."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE_PLAN_SHA256 = "1efad678732ce1816881b06f77bef631d120574a80b1990b34f05cc3360676f0"
BASE_RETAINED = 64 * 1024**2
APPROVED_RETAINED = 96 * 1024**2


def resource_policy(root=ROOT):
    docs = Path(root) / "docs/upgrades/q121-15"
    plan_bytes = (docs / "test_execution_plan.json").read_bytes()
    if hashlib.sha256(plan_bytes).hexdigest() != BASE_PLAN_SHA256:
        raise ValueError("frozen Q12115 plan changed")
    limits = dict(json.loads(plan_bytes)["limits"])
    if limits["retained_bytes"] != BASE_RETAINED:
        raise ValueError("original retention budget changed")
    path = docs / "retention_amendment_v2.json"
    data = path.read_bytes()
    amendment = json.loads(data)
    expected = dict(schema="quantbt.q12115.retention_amendment.v1", status="OWNER_APPROVED",
        base_plan_sha256=BASE_PLAN_SHA256, changed_limit="retained_bytes",
        previous_bytes=BASE_RETAINED, approved_bytes=APPROVED_RETAINED,
        publication="NOT_AUTHORIZED")
    if any(amendment.get(key) != value for key, value in expected.items()):
        raise ValueError("unrecognized retention amendment")
    limits["retained_bytes"] = APPROVED_RETAINED
    return limits, dict(path=str(path.relative_to(root)), sha256=hashlib.sha256(data).hexdigest())
