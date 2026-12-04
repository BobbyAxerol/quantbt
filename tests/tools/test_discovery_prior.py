"""Previous request/body budgets are custody-backed, not caller hints."""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from tools.q121_runtime.discovery_prior import previous_usage
from tools.q121_runtime.discover164 import DiscoveryProbe


@pytest.fixture
def previous(tmp_path):
    root = tmp_path
    folder = root/".maturin/q121-16-4/attempt-001/discovery-01"
    folder.mkdir(parents=True)
    body = b"{}"
    row = dict(id="previous-object", request_ordinal=1, maximum_body_bytes=512,
        body_bytes=len(body), body_sha256=hashlib.sha256(body).hexdigest())
    (folder/"previous-object.body").write_bytes(body)
    (folder/"previous-object.json").write_text(json.dumps(row))
    receipt = dict(schema="quantbt.q121164.public_discovery.v1",
        status="DISCOVERY_COMPLETE_NOT_DATA_ADMITTED", source_unchanged=True,
        request_count=1, response_body_bytes_read=2, objects=[row],
        financial_executions=0, optimizer_attempts=0)
    path = folder/"receipt.json"
    path.write_text(json.dumps(receipt))
    plan = json.loads((Path(__file__).resolve().parents[2]/
        "docs/upgrades/q121-16-4/discovery_followup_plan.json").read_text())
    plan["previous_discovery"]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return root, path, plan, receipt


def replace_receipt(path, plan, receipt):
    path.write_text(json.dumps(receipt))
    plan["previous_discovery"]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()


def test_no_previous_usage_is_zero_and_has_no_file_access():
    assert previous_usage({}, Path("/nonexistent")) == (0, 0, {})


@pytest.mark.parametrize("value", [None, False, "", {}])
def test_declared_empty_previous_receipt_cannot_reset_usage(value):
    with pytest.raises(ValueError):
        previous_usage({"previous_discovery": value}, Path("/nonexistent"))


def test_previous_actual_bytes_and_receipt_are_pinned(previous):
    root, path, plan, _ = previous
    count, size, pins = previous_usage(plan, root)
    assert (count, size) == (1, 2)
    assert len(pins) == 3
    assert pins[str(path.relative_to(root))] == plan["previous_discovery"]["sha256"]


@pytest.mark.parametrize("field,value", [("status", "FAIL_RETAINED"),
    ("source_unchanged", False), ("request_count", True), ("request_count", 2),
    ("response_body_bytes_read", -1), ("response_body_bytes_read", 3),
    ("financial_executions", 1)])
def test_incomplete_or_inconsistent_usage_cannot_be_reset(previous, field, value):
    root, path, plan, receipt = previous
    receipt[field] = value
    replace_receipt(path, plan, receipt)
    with pytest.raises(ValueError):
        previous_usage(plan, root)


def test_changed_receipt_rejects_before_using_its_counts(previous):
    root, path, plan, receipt = previous
    receipt["response_body_bytes_read"] = 0
    path.write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="hash"):
        previous_usage(plan, root)


@pytest.mark.parametrize("member", ["previous-object.body", "previous-object.json"])
def test_changed_member_rejects(previous, member):
    root, path, plan, _ = previous
    (path.parent/member).write_text("{} changed")
    with pytest.raises((ValueError, json.JSONDecodeError)):
        previous_usage(plan, root)


def test_different_previous_path_does_not_expand_provenance(previous):
    root, _, plan, _ = previous
    plan["previous_discovery"]["receipt"] = "elsewhere/receipt.json"
    with pytest.raises(ValueError):
        previous_usage(plan, root)


@pytest.mark.parametrize("dimension", ["requests", "bytes"])
def test_planned_followup_must_fit_the_unspent_budget(previous, dimension):
    root, _, plan, _ = previous
    key = ("maximum_http_requests_including_failed_and_redirects" if dimension == "requests"
        else "maximum_response_body_bytes_read")
    plan["limits"][key] = (len(plan["planned_objects"]) if dimension == "requests"
        else sum(row["maximum_bytes"] for row in plan["planned_objects"]))
    with pytest.raises(ValueError, match="cumulative"):
        previous_usage(plan, root)


def test_probe_continues_at_request_eighteen_and_stops_at_thirty_two(previous):
    _, _, plan, _ = previous
    run = DiscoveryProbe(plan, prior_requests=17, prior_body_bytes=476247)
    assert (run.requests, run.body_bytes) == (17, 476247)
    run.requests = 32
    with pytest.raises(ValueError, match="request budget"):
        run.fetch(plan["planned_objects"][0])


@pytest.mark.parametrize("count,size", [(18, 476247), (17, 16777216), (True, 0), (0, -1)])
def test_probe_cannot_ignore_or_underflow_prior_budget(previous, count, size):
    _, _, plan, _ = previous
    with pytest.raises(ValueError):
        DiscoveryProbe(copy.deepcopy(plan), prior_requests=count, prior_body_bytes=size)
