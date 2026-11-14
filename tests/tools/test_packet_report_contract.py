from dataclasses import replace

import pytest

from tools.q121_runtime.packet_public import codec, report_contract as r
from tools.q121_runtime.packet_public.n07_render import summary
from tools.q121_runtime.packet_public.requests import build, manifest


def test_approval_does_not_authorize_native_or_change_global_limits():
    row = r.approval()
    assert row["financial_json_cap_bytes"] == 1048576
    assert row["public_json_cap_bytes"] == 2097152
    assert row["native_authorized"] is False
    with pytest.raises(ValueError, match="cap"):
        codec.json_report_bytes({"x": "x"*262144})


def test_amendment_hash_is_not_a_caller_override(tmp_path):
    path = tmp_path/r.AMENDMENT
    path.parent.mkdir(parents=True)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="source changed"):
        r.approval(tmp_path)


@pytest.mark.parametrize("row", manifest(), ids=lambda row: "-".join(row[k] for k in ("case", "variant", "retention")))
def test_all_registered_authored_reports_fit_new_policy_without_truncation(row):
    case, variant, retention = (row[k] for k in ("case", "variant", "retention"))
    request = build(case, variant=variant, retention=retention)
    report, raw, _ = summary(case, variant=variant, retention=retention)
    assert r.encode(report, request=request, schema=r.SCHEMA) == raw


@pytest.mark.parametrize("public,cap", ((False, r.FINANCIAL_CAP), (True, r.PUBLIC_CAP)))
def test_report_boundary_and_overflow_are_exact(public, cap):
    request = build("G01")
    method = (lambda report: r.encode_public(report, request=request)) if public else (
        lambda report: r.encode(report, request=request, schema=r.SCHEMA))
    assert method({"x": ""}) == b'{\n  "x": ""\n}\n'
    overhead = len(method({"x": ""}))
    assert len(method({"x": "x"*(cap-overhead)})) == cap
    with pytest.raises(ValueError, match="exceeds"):
        method({"x": "x"*(cap-overhead+1)})


def test_unknown_policy_or_request_cannot_acquire_amended_cap():
    request = build("G01")
    with pytest.raises(ValueError, match="unknown"):
        r.encode({}, request=request, schema="arbitrary")
    changed = replace(request, financial=replace(request.financial, as_of=99))
    with pytest.raises(ValueError, match="fifteen"):
        r.encode({}, request=changed, schema=r.SCHEMA)
