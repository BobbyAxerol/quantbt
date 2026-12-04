"""Cold provenance must fail closed even with Python assertion removal."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from tools.q121_runtime import fx166_admission as admission
from tools.q121_runtime import fx166_history as history
from tools.q121_runtime import fx166_probe as probe


def fixture():
    planned = json.loads(history.PLAN.read_bytes())["objects"][0]
    body = b"synthetic-body-not-source"
    response = dict(status="COMPLETE", http_status=200, url=planned["url"], ordinal=1,
        body_bytes=len(body), body_sha256=hashlib.sha256(body).hexdigest(), headers={},
        automatic_redirects=0, retries=0)
    intent = dict(url=planned["url"], ordinal=1, reserved_body_bytes=planned["maximum_body_bytes"])
    return planned, response, intent, body


def test_provenance_accepts_only_exact_bound_response():
    row, response, intent, body = fixture()
    admission.verify_response(row, 1, response, intent, body)


@pytest.mark.parametrize("field,value", [("url", "https://evil.test"), ("ordinal", 2),
    ("body_sha256", "wrong"), ("body_bytes", 1), ("http_status", 403), ("retries", 1)])
def test_tampered_response_rejects(field, value):
    row, response, intent, body = fixture()
    response[field] = value
    with pytest.raises(ValueError):
        admission.verify_response(row, 1, response, intent, body)


@pytest.mark.parametrize("field", ["plan_sha256", "source_sha256", "worker_sha256"])
def test_registration_pin_change_rejects(field):
    raw = history.PLAN.read_bytes()
    entry = dict(stage="F1", plan_sha256=hashlib.sha256(raw).hexdigest(),
        source_sha256=hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest(),
        worker_sha256=hashlib.sha256(Path(history.__file__).read_bytes()).hexdigest())
    admission.verify_registration(entry, raw)
    entry[field] = "changed"
    with pytest.raises(ValueError):
        admission.verify_registration(entry, raw)


def test_no_assert_statement_owns_admission_guard():
    tree = ast.parse(Path(admission.__file__).read_text())
    assert not any(isinstance(node, ast.Assert) for node in ast.walk(tree))


def test_complete_capture_result():
    admission.verify_result(dict(status="REFERENCE_CAPTURE_COMPLETE_WITH_GAPS", error=None, requests_spent=61))


@pytest.mark.parametrize("change", [dict(status="FAIL_RETAINED_NO_RETRY"),
    dict(error={"type": "ValueError"}), dict(requests_spent=60)])
def test_failed_capture_cannot_be_promoted(change):
    result = dict(status="REFERENCE_CAPTURE_COMPLETE_WITH_GAPS", error=None, requests_spent=61)
    result.update(change)
    with pytest.raises(ValueError):
        admission.verify_result(result)
