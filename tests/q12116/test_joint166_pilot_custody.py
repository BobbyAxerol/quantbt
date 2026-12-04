"""Authored pilot custody/identity negatives, never an actual native invocation."""
from copy import deepcopy
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime import qualify as q
from tools.q121_runtime import joint166_pilot_prepare as prep
from tools.q121_runtime.joint166_pilot_worker import budget_parity
from tools.q121_runtime.joint166_pilot_worker import original_context, case_context


def test_storage_version_is_the_only_change_in_fixed_requests():
    from dataclasses import asdict, replace
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    left, right = prep.fixed_request("BUDGET_V1"), prep.fixed_request("BUDGET_V2")
    events = right.financial.carry_bundle.events
    original = tuple(replace(e, kind="ta_bar_configure_v1", payload=e.payload[:-1])
                     if e.kind == "ta_bar_configure_v2" else e for e in events)
    restored = FinancialExecutionRequestV1(financial=replace(right.financial,
        carry_bundle=replace(right.financial.carry_bundle, events=original)))
    assert asdict(left) == asdict(restored)
    assert left.financial.observation_plan.capture_events is True
    with pytest.raises(ValueError, match="fixed audit-budget"):
        prep.fixed_request("BASE_WEEK")


def results():
    array = np.frombuffer(np.array([20000.], dtype="float64").tobytes(), dtype="float64")
    left = NS(native=NS(nav=20000., balance_counts=array, bar_controller=dict(
        schema_version=1, audit=[dict(status="ENTRY", actual_fill_lots=100)], actual_position_lots=100)),
        observation_history=NS(header=dict(complete=True), buffers=dict(nav=array)))
    right = deepcopy(left)
    right.native.bar_controller.update(schema_version=2, audit_budget=dict(schema_version=2, maximum_rows=131072))
    return left, right


def test_budget_comparison_retains_all_economics_and_audit_rows():
    left, right = results()
    assert budget_parity(left, right)["excluded_controller_fields"] == ["schema_version", "audit_budget"]


@pytest.mark.parametrize("field", ("cash", "fill", "history", "extra", "capacity"))
def test_budget_comparison_does_not_hide_economic_or_roster_changes(field):
    left, right = results()
    if field == "cash": right.native.nav = 0.
    if field == "fill": right.native.bar_controller["audit"][0]["actual_fill_lots"] = 99
    if field == "history": right.observation_history.header["complete"] = False
    if field == "extra": right.native.unexpected = 1
    if field == "capacity": right.native.bar_controller["audit_budget"]["maximum_rows"] = 200000
    with pytest.raises(ValueError):
        budget_parity(left, right)


def authenticated_preparation(tmp_path):
    context = NS(lane=tmp_path)
    command, folder = tmp_path/"commands/prepare", tmp_path/"inputs"
    command.mkdir(parents=True)
    folder.mkdir()
    value = dict(schema="quantbt.joint166.pilot_inputs.v1", cases={name:{} for name in prep.CASES})
    raw = json.dumps(value, sort_keys=True)
    (folder/"prepared.json").write_text(raw)
    log = command/"command.log"
    log.write_text("source diagnostics\n"+raw+"\n")
    (command/"receipt.json").write_text(json.dumps(dict(status="PASS", log_sha256=q.digest(log))))
    return context, value


def test_preparation_manifest_is_bound_to_completed_command_log(tmp_path):
    context, value = authenticated_preparation(tmp_path)
    assert prep.prepared(context) == value


def test_three_retained_cases_keep_their_original_packet_roots(tmp_path, monkeypatch):
    from tools.q121_runtime import joint166_pilot_lane as lane
    original = tmp_path/"old"
    monkeypatch.setattr(lane, "PREVIOUS_RUNTIME", original)
    context = NS(root=tmp_path, lane=tmp_path/"new")
    assert original_context(context).lane == original
    for name in ("BUDGET_V1", "BUDGET_V2", "BASE_WEEK"):
        assert case_context(context, name).lane == original
    assert case_context(context, "BLEND_WEEK") is context


@pytest.mark.parametrize("part", ("manifest", "log", "receipt", "duplicate"))
def test_preparation_cannot_be_changed_or_replaced_after_qualification(tmp_path, part):
    context, value = authenticated_preparation(tmp_path)
    command = tmp_path/"commands/prepare"
    if part == "manifest":
        value["cases"].pop("BASE_WEEK")
        (tmp_path/"inputs/prepared.json").write_text(json.dumps(value))
    if part == "log":
        (command/"command.log").write_text("replaced")
    if part == "receipt":
        (command/"receipt.json").write_text(json.dumps(dict(status="FAIL_RETAINED", log_sha256="0"*64)))
    if part == "duplicate":
        log = command/"command.log"
        log.write_text(json.dumps(value)+"\n"+json.dumps(value)+"\n")
        (command/"receipt.json").write_text(json.dumps(dict(status="PASS", log_sha256=q.digest(log))))
    with pytest.raises(ValueError):
        prep.prepared(context)
