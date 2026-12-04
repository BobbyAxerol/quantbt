"""SOURCE-ONLY: hand-recorded native facts; no engine or account execution."""
from copy import deepcopy
from dataclasses import replace
import json
import pickle
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.executed_outcomes import (
    OutcomeInvalid, OutcomeUnavailable, produce_completed_actions, produce_completed_outcomes,
)
from quantbt.core.intrabar_action_source import build_intrabar_action_source
from quantbt.core.intrabar_outcome_source import build_intrabar_outcome_source
from quantbt.metrics.reporting.closed_display import format_closed_outcomes_section
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics

from .test_intrabar_executed_outcomes import recorded


ACTION_KEY = "intrabar_action_source_v1"
PARENT_KEY = "executed_outcome_source_v1"
HEADER_KEY = "executed_action_membership_v1"
IDS_KEY = "executed_action_ids_u64"
PROFILE = "modeled_ohlc_full_eligible_single_campaign_v1"


def attach(result, payload, kernel, tape, campaigns, targets, ids, terminal=None):
    frame = kernel.fills_report
    frame["campaign_id"] = np.array(campaigns, dtype=np.uint64)
    frame["target_index"] = np.array(targets, dtype=np.int16)
    result.metadata["fills_report"] = frame
    # These native columns are part of fills_identity: seal V1 only after adding them.
    parent = build_intrabar_outcome_source(payload=payload, result=kernel, tape=tape,
        account=SimpleNamespace(base_currency="USDT"))
    result.metadata.update(executed_outcome_source_v1=parent, multi_tp_policy_id="intrabar_multi_tp_v1",
        multi_tp_execution_profile=PROFILE, multi_tp_target_count=1, multi_tp_terminal=terminal)
    payload["multi_tp_policy_id"] = "intrabar_multi_tp_v1"
    payload[HEADER_KEY] = dict(schema="quantbt.intrabar.action_membership.v1",
        policy="single_campaign_synchronous_v1", closure="native_flat_fill_no_async_obligations_v1",
        event_count=parent.event_count, retained_rows=parent.retained_rows,
        dropped_rows=parent.dropped_rows, invalid=parent.invalid)
    payload[IDS_KEY] = np.array(ids, dtype=np.uint64)
    result.metadata[ACTION_KEY] = build_intrabar_action_source(payload=payload, result=result, source=parent)
    return result, payload, kernel, tape


def action_recorded(case="flat", campaign=1):
    result, payload, kernel, tape = recorded(case)
    targets = {"flat": [-1, 0, -1], "partial": [-1, 0], "funding": [-1, 0],
               "liquidation": [-1, -1], "empty": []}[case]
    ids = {"flat": [campaign] * 3, "partial": [campaign] * 2,
           "funding": [campaign] * 3, "liquidation": [campaign, campaign, 0], "empty": []}[case]
    terminal = None
    if case in {"partial", "funding"}:
        terminal = dict(active=True, initial_lots=10, remaining_lots=8, runner_initial_lots=8,
            unfilled_target_lots=np.array([0], dtype=np.int64),
            active_target_lots=np.array([0], dtype=np.int64), target_prices=np.array([110.]))
    return attach(result, payload, kernel, tape, [campaign] * len(targets), targets, ids, terminal)


def extra_recorded(case):
    result, payload, kernel, tape = recorded("empty")
    if case == "short":
        integers = [[0, 1, 0, 0], [1, 2, 0, 1], [2, 2, 0, 2]]
        amounts = [[0., -10., 0., .4, 0., 0.], [-10., -8., 20., .072, 0., 0.],
                   [-8., 0., -80., .352, 0., 0.]]
        fills = [(1, -1, 10., 100., .4, "entry"), (2, 1, 2., 90., .072, "take_profit"),
                 (2, 1, 8., 110., .352, "stop_loss")]
        equity, position, fees, funding = [1000., 999.6, 939.176], [0., -10., 0.], [0., .4, .424], [0.] * 3
        gross, total_fee, total_funding = -60., .824, 0.
        campaigns, targets, ids = [1, 1, 1], [-1, 0, -1], [1, 1, 1]
    elif case == "signed_funding":
        integers = [[0, 1, 0, 0], [1, 1, 1, -1], [2, 2, 0, 1],
                    [3, 2, 1, -1], [4, 2, 0, 2], [5, 2, 1, -1]]
        amounts = [[0., 10., 0., .4, 0., 0.], [10., 10., 0., 0., 2., 0.],
                   [10., 8., 20., .088, 0., 0.], [8., 8., 0., 0., -3., 0.],
                   [8., 0., -80., .288, 0., 0.], [0., 0., 0., 0., 0., 0.]]
        fills = [(1, 1, 10., 100., .4, "entry"), (2, -1, 2., 110., .088, "take_profit"),
                 (2, -1, 8., 90., .288, "stop_loss")]
        equity, position, fees, funding = [1000., 997.6, 940.224], [0., 10., 0.], [0., .4, .376], [0., 2., -3.]
        gross, total_fee, total_funding = -60., .776, -1.
        campaigns, targets, ids = [1, 1, 1], [-1, 0, -1], [1, 1, 1, 1, 1, 0]
    else:
        assert case == "multiple"
        # A reversal here is two native fills through flat, never an inferred split.
        integers = [[0, 1, 0, 0], [1, 2, 0, 1], [2, 2, 0, 2], [3, 2, 0, 3]]
        amounts = [[0., 10., 0., .4, 0., 0.], [10., 0., 100., .44, 0., 0.],
                   [0., -5., 0., .22, 0., 0.], [-5., 0., 50., .2, 0., 0.]]
        fills = [(1, 1, 10., 100., .4, "entry"), (2, -1, 10., 110., .44, "reversal"),
                 (2, -1, 5., 110., .22, "entry"), (2, 1, 5., 100., .2, "take_profit")]
        equity, position, fees, funding = [1000., 999.6, 1148.74], [0., 10., 0.], [0., .4, .86], [0.] * 3
        gross, total_fee, total_funding = 150., 1.26, 0.
        campaigns, targets, ids = [1, 1, 2, 2], [-1, -1, -1, 0], [1, 1, 2, 2]
    frame = pd.DataFrame([dict(bar_index=bar, sequence=i, side=side, qty=qty, price=price, fee=fee, reason=reason)
        for i, (bar, side, qty, price, fee, reason) in enumerate(fills)])
    for name, values in (("equity", equity), ("position", position), ("fees", fees), ("funding", funding)):
        setattr(kernel, name, pd.Series(values, index=result.equity.index))
    kernel.position.name = "Position_ETH"
    kernel.fills_report = frame
    result.equity, result.positions, result.fees, result.funding = (
        kernel.equity, kernel.position.to_frame(), kernel.fees, kernel.funding)
    payload.update(executed_outcome_i64=np.array(integers, dtype=np.int64),
                   executed_outcome_f64=np.array(amounts, dtype=np.float64))
    payload["executed_outcome_facts_v1"].update(terminal_equity=equity[-1], total_realized=gross,
        total_fee=total_fee, total_funding=total_funding, fill_count=len(fills),
        event_count=len(integers), retained_rows=len(integers))
    return attach(result, payload, kernel, tape, campaigns, targets, ids)


def metric(group, name):
    return next(row for row in group["metrics"] if row["metric_id"] == "reporting.closed_action." + name)


def actions(result):
    return produce_completed_actions(result, produce_completed_outcomes(result))


def assert_action_invalid_only(result):
    group = completed_outcome_metrics(result)
    assert group["status"] == "available"
    assert group["closed_action"]["status"] == "invalid"
    assert group["closed_action"]["reason"] and group["closed_action"]["metrics"] == []
    json.dumps(group, allow_nan=False)


@pytest.mark.parametrize("side,net,fee", [("long", -60.776, .776), ("short", -60.824, .824)])
def test_partial_tp_then_stop_is_one_net_losing_action(side, net, fee):
    result, *_ = action_recorded() if side == "long" else extra_recorded("short")
    parent = produce_completed_outcomes(result)
    produced = produce_completed_actions(result, parent)
    row, = produced.ledger.records
    roster, = produced.ledger.rosters
    assert row.side == side and row.gross_pnl == -60.
    assert row.net_pnl == pytest.approx(net) and row.allocated_fee == pytest.approx(fee)
    assert row.trade_id == parent.ledger.records[0].trade_id
    assert parent.ledger.records[0].action_id is None
    assert roster.outcome_ids == (row.trade_id,) and roster.shared_net_adjustment == 0.
    group = completed_outcome_metrics(result)["closed_action"]
    assert group["status"] == "available"
    for name, value in dict(closed_count=1, win_count=0, loss_count=1, win_rate=0., net_pnl=net).items():
        assert metric(group, name)["value"] == pytest.approx(value)


def test_signed_funding_before_and_after_partial_exit_is_allocated_once():
    result, payload, *_ = extra_recorded("signed_funding")
    assert payload[IDS_KEY].tolist() == [1, 1, 1, 1, 1, 0]
    row, = actions(result).ledger.records
    assert row.allocated_funding_cost == -1. and row.allocated_fee == pytest.approx(.776)
    assert row.net_pnl == pytest.approx(-59.776)
    group = completed_outcome_metrics(result)["closed_action"]
    assert metric(group, "net_pnl")["value"] == pytest.approx(-59.776)
    assert metric(group, "allocated_funding_cost")["value"] == -1.


def test_open_runner_is_not_a_closed_action_or_a_tp_win():
    result, *_ = action_recorded("funding")
    row, = actions(result).ledger.records
    assert row.closed_at_ns is None and row.net_pnl == pytest.approx(9.912)
    assert row.open_unrealized_pnl == 160.
    group = completed_outcome_metrics(result)["closed_action"]
    assert metric(group, "closed_count")["value"] == 0
    assert metric(group, "win_rate")["value"] is None
    assert metric(group, "open_at_observation_end_count")["value"] == 1
    assert metric(group, "open_realized_net_pnl")["value"] == pytest.approx(9.912)


def test_complete_empty_membership_has_undefined_win_rate_not_unavailable():
    result, *_ = action_recorded("empty")
    produced = actions(result)
    assert produced.ledger.records == produced.ledger.rosters == ()
    group = completed_outcome_metrics(result)["closed_action"]
    assert group["status"] == "available" and metric(group, "closed_count")["value"] == 0
    assert metric(group, "win_rate")["status"] == "undefined"
    assert metric(group, "win_rate")["value"] is None
    json.dumps(group, allow_nan=False)


def test_liquidation_actual_fill_closes_but_writeoff_is_not_action_money():
    result, payload, *_ = action_recorded("liquidation")
    assert payload[IDS_KEY].tolist() == [1, 1, 0]
    row, = actions(result).ledger.records
    assert row.close_reason == "liquidation" and row.net_pnl == -1140.
    assert row.allocated_fee == row.allocated_funding_cost == 0.
    report = completed_outcome_metrics(result)
    assert metric(report["closed_action"], "net_pnl")["value"] == -1140.
    assert metric(report["closed_action"], "win_count")["value"] == 0
    assert report["provenance"]["executed_account_reconciliation"]["non_trading_account_adjustment"] == 140.


def test_multiple_campaigns_and_flat_reversal_keep_distinct_rosters():
    result, *_ = extra_recorded("multiple")
    produced = actions(result)
    assert [row.side for row in produced.ledger.records] == ["long", "short"]
    assert [row.net_pnl for row in produced.ledger.records] == pytest.approx([99.16, 49.58])
    assert len({row.action_id for row in produced.ledger.records}) == len(produced.ledger.rosters) == 2
    assert metric(completed_outcome_metrics(result)["closed_action"], "net_pnl")["value"] == pytest.approx(148.74)


@pytest.mark.parametrize("campaign", [2**53 + 1, 2**63 + 17, 2**64 - 1])
def test_full_uint64_identity_is_exact_and_need_not_start_at_one(campaign):
    result, payload, *_ = action_recorded(campaign=campaign)
    source = result.metadata[ACTION_KEY]
    assert source.action_ids().dtype == np.dtype("uint64")
    assert source.action_ids().tobytes() == payload[IDS_KEY].tobytes()
    assert source.action_ids().tolist() == [campaign] * 3
    assert actions(result).ledger.rosters[0].action_id == source.result_identity + ":" + str(campaign)


@pytest.mark.parametrize("case,ids", [("flat", [0, 0, 0]), ("flat", [1, 2, 1]),
    ("flat", [1, 1, 0]), ("funding", [1, 1, 2]), ("liquidation", [1, 1, 1]),
    ("signed_funding", [1, 1, 1, 1, 1, 1])])
def test_zero_foreign_missing_and_writeoff_membership_invalidates_only_actions(case, ids):
    result, *_ = extra_recorded(case) if case == "signed_funding" else action_recorded(case)
    result.metadata[ACTION_KEY] = replace(result.metadata[ACTION_KEY], action_data=np.array(ids, dtype="<u8").tobytes())
    assert_action_invalid_only(result)


def test_duplicate_campaign_cannot_reopen_after_flat_even_with_matching_fill_ids():
    result, payload, kernel, tape = extra_recorded("multiple")
    result, *_ = attach(result, payload, kernel, tape, [1] * 4, [-1, -1, -1, 0], [1] * 4)
    assert_action_invalid_only(result)


@pytest.mark.parametrize("fault", ["missing", "float", "signed", "object", "list", "matrix", "short", "unaligned"])
def test_membership_vector_requires_exact_aligned_uint64_per_journal_fact(fault):
    result, payload, *_ = action_recorded()
    array = payload[IDS_KEY]
    if fault == "missing":
        del payload[IDS_KEY]
    else:
        payload[IDS_KEY] = {"float": array.astype(float), "signed": array.astype(np.int64),
            "object": array.astype(object), "list": array.tolist(), "matrix": array.reshape(3, 1),
            "short": array[:2], "unaligned": np.ndarray((3,), dtype=np.uint64, buffer=bytearray(25), offset=1)}[fault]
    with pytest.raises(OutcomeInvalid):
        build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY])


@pytest.mark.parametrize("field,value", [("schema", "other"), ("policy", "other"), ("closure", "other"),
    ("extra", 1), ("event_count", 4), ("retained_rows", 2), ("dropped_rows", 1),
    ("invalid", 1), ("event_count", 3.), ("event_count", True)])
def test_exact_seven_field_header_rejects_extra_wrong_and_coerced_values(field, value):
    result, payload, *_ = action_recorded()
    payload[HEADER_KEY][field] = value
    with pytest.raises(OutcomeInvalid):
        build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY])


@pytest.mark.parametrize("field", ["schema", "policy", "closure", "event_count", "retained_rows", "dropped_rows", "invalid"])
def test_header_cannot_omit_any_field(field):
    result, payload, *_ = action_recorded()
    del payload[HEADER_KEY][field]
    with pytest.raises(OutcomeInvalid):
        build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY])


@pytest.mark.parametrize("key,value", [("output_profile", "scalar"), ("multi_tp_policy_id", "generic")])
def test_action_builder_rejects_non_audit_or_other_policy(key, value):
    result, payload, *_ = action_recorded()
    payload[key] = value
    with pytest.raises(OutcomeInvalid):
        build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY])


@pytest.mark.parametrize("field", ["parent_result_identity", "request_fingerprint", "terminal_fingerprint"])
def test_foreign_parent_request_and_terminal_are_not_reused(field):
    result, *_ = action_recorded()
    result.metadata[ACTION_KEY] = replace(result.metadata[ACTION_KEY], **{field: "foreign"})
    assert_action_invalid_only(result)


@pytest.mark.parametrize("key,value", [("multi_tp_policy_id", "generic"), ("multi_tp_execution_profile", "async"),
    ("multi_tp_target_count", 2), (ACTION_KEY, {}), ("multi_tp_terminal", {"active": False})])
def test_changed_policy_profile_target_width_or_untyped_source_is_action_only_invalid(key, value):
    result, *_ = action_recorded()
    result.metadata[key] = value
    assert_action_invalid_only(result)


@pytest.mark.parametrize("fault", ["missing_campaign", "missing_target", "campaign_dtype", "target_dtype", "target_negative", "target_high", "entry_target"])
def test_native_fill_target_and_campaign_columns_are_required_before_sealing(fault):
    result, payload, kernel, tape = action_recorded()
    frame = kernel.fills_report
    if fault.startswith("missing_"):
        del frame["campaign_id" if fault == "missing_campaign" else "target_index"]
    elif fault.endswith("dtype"):
        column = "campaign_id" if fault == "campaign_dtype" else "target_index"
        frame[column] = frame[column].astype(np.float64)
    else:
        frame.loc[0 if fault == "entry_target" else 1, "target_index"] = {
            "entry_target": 0, "target_negative": -2, "target_high": 1}[fault]
    parent = build_intrabar_outcome_source(payload=payload, result=kernel, tape=tape,
        account=SimpleNamespace(base_currency="USDT"))
    result.metadata[PARENT_KEY] = parent
    result.metadata[ACTION_KEY] = build_intrabar_action_source(payload=payload, result=result, source=parent)
    assert_action_invalid_only(result)


@pytest.mark.parametrize("fault,status", [("invalid", "invalid"), ("truncated", "unavailable")])
def test_invalid_or_truncated_sidecar_never_becomes_complete_empty(fault, status):
    result, *_ = action_recorded()
    source = result.metadata[ACTION_KEY]
    changes = dict(invalid=True) if fault == "invalid" else dict(retained_rows=0, dropped_rows=3, action_data=b"")
    result.metadata[ACTION_KEY] = replace(source, **changes)
    group = completed_outcome_metrics(result)
    assert group["status"] == "available" and group["closed_action"]["status"] == status
    assert group["closed_action"]["metrics"] == [] and group["closed_action"]["reason"]


def test_active_residual_requires_native_terminal_witness_and_finite_arrays():
    result, payload, *_ = action_recorded("partial")
    result.metadata["multi_tp_terminal"] = None
    result.metadata[ACTION_KEY] = build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY])
    assert_action_invalid_only(result)
    result, payload, *_ = action_recorded("partial")
    result.metadata["multi_tp_terminal"]["target_prices"][0] = np.nan
    with pytest.raises(OutcomeInvalid):
        build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY])


@pytest.mark.parametrize("field,value", [("initial_lots", 0), ("remaining_lots", 11),
    ("runner_initial_lots", 11), ("unfilled_target_lots", np.array([11], dtype=np.int64)),
    ("active_target_lots", np.array([1], dtype=np.int64)),
    ("active_target_lots", np.array([9], dtype=np.int64)),
    ("unfilled_target_lots", np.array([0.], dtype=np.float64)),
    ("target_prices", np.array([110.], dtype=np.float32)),
    ("target_prices", np.array([[110.]], dtype=np.float64))])
def test_terminal_lots_commitments_and_array_units_are_native_not_coerced(field, value):
    result, payload, *_ = action_recorded("partial")
    result.metadata["multi_tp_terminal"][field] = value
    with pytest.raises(OutcomeInvalid):
        build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY])


@pytest.mark.parametrize("field,value", [("net_pnl", 999.), ("net_pnl", None),
    ("gross_pnl", None), ("allocated_fee", None), ("allocated_funding_cost", None),
    ("currency", "USD"), ("symbol", "BTC"), ("side", "short"), ("opened_at_ns", 0)])
def test_supplied_episode_cannot_override_native_net_units_side_or_modeled_clock(field, value):
    result, *_ = action_recorded()
    parent = produce_completed_outcomes(result)
    row, = parent.ledger.records
    tampered = replace(parent, ledger=replace(parent.ledger, records=(replace(row, **{field: value}),)))
    with pytest.raises(OutcomeInvalid):
        produce_completed_actions(result, tampered)
    assert parent.ledger.records == (row,) and row.net_pnl == pytest.approx(-60.776)


@pytest.mark.parametrize("field,value", [("currency", "USD"), ("baseline_time_ns", 0),
    ("scope_end_ns", 2_000_000_000_000_000_000), ("ledger_scope", "in_scope_attribution"),
    ("slippage_basis", "recorded_separate_cost")])
def test_supplied_parent_contract_cannot_cross_native_scope_currency_or_slippage(field, value):
    result, *_ = action_recorded()
    parent = produce_completed_outcomes(result)
    tampered = replace(parent, contract=replace(parent.contract, **{field: value}))
    with pytest.raises(OutcomeInvalid):
        produce_completed_actions(result, tampered)


def test_owner_currency_and_full_scope_are_not_inferred_from_action_metadata():
    result, *_ = action_recorded()
    parent = produce_completed_outcomes(result)
    with pytest.raises(OutcomeUnavailable):
        produce_completed_actions(result, replace(parent, source=object()))
    with pytest.raises(OutcomeInvalid):
        produce_completed_actions(result, replace(parent, contract=replace(parent.contract, scope="scoped")))
    result.metadata["native_account_currency"] = "USD"
    with pytest.raises(OutcomeInvalid):
        produce_completed_outcomes(result)


@pytest.mark.parametrize("operation", [deepcopy, lambda value: pickle.loads(pickle.dumps(value))])
def test_action_source_copy_pickle_is_readonly_and_detached_from_payload(operation):
    result, payload, *_ = action_recorded(campaign=2**64 - 1)
    identity = result.metadata[ACTION_KEY].result_identity
    payload[IDS_KEY][:] = 0
    result = operation(result)
    source = result.metadata[ACTION_KEY]
    assert source.result_identity == identity and source.action_ids().tolist() == [2**64 - 1] * 3
    with pytest.raises(ValueError):
        source.action_ids().setflags(write=True)
    with pytest.raises(ValueError):
        source.action_ids()[0] = 0
    assert completed_outcome_metrics(result)["closed_action"]["status"] == "available"


def test_old_header_absent_remains_unavailable_and_does_not_change_legacy_text():
    result, payload, *_ = action_recorded()
    del payload[HEADER_KEY], payload[IDS_KEY], result.metadata[ACTION_KEY]
    assert build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY]) is None
    group = completed_outcome_metrics(result)
    assert group["closed_action"]["status"] == "unavailable" and group["closed_action"]["reason"]
    text = format_closed_outcomes_section(group)
    legacy = dict(group)
    del legacy["closed_action"]
    assert text == format_closed_outcomes_section(legacy)
    assert "Closed Position Episodes (Net)" in text and "Closed Campaign Actions" not in text
    payload[IDS_KEY] = np.array([1, 1, 1], dtype=np.uint64)
    with pytest.raises(OutcomeInvalid):
        build_intrabar_action_source(payload=payload, result=result, source=result.metadata[PARENT_KEY])


def test_action_report_has_explicit_contract_units_support_and_separate_text():
    result, *_ = action_recorded()
    group = completed_outcome_metrics(result)
    action = group["closed_action"]
    assert action["source"] == result.metadata[ACTION_KEY].to_metadata()
    assert action["contract"]["unit"] == "closed_action"
    assert action["contract"]["grouping"] == "authoritative_action_id"
    assert metric(action, "net_pnl")["unit"] == "USDT"
    assert metric(action, "closed_count")["unit"] == "count"
    assert metric(action, "win_rate")["sample_count"] == 1
    text = format_closed_outcomes_section(group)
    assert "Closed Position Episodes (Net)" in text and "Closed Campaign Actions (Net)" in text
    action_text = text.split("Closed Campaign Actions (Net)", 1)[1]
    assert "Available" in action_text and "-60.7760 USDT" in action_text
    assert "0.00%" in action_text and "n=1" in action_text
    json.dumps(group, allow_nan=False)


@pytest.mark.parametrize("fault", ["owner", "currency", "request", "terminal", "source", "path", "fill", "scope"])
def test_direct_action_api_rebinds_current_result_not_stale_produced_episodes(fault):
    result, *_ = action_recorded()
    produced = produce_completed_outcomes(result)
    if fault == "owner": result.metadata["rust_intrabar_authority"] = False
    elif fault == "currency": result.metadata["native_account_currency"] = "USD"
    elif fault == "request": result.metadata["native_execution_request_fingerprint"] = "foreign"
    elif fault == "terminal": result.metadata["native_execution_terminal_fingerprint"] = "foreign"
    elif fault == "source": result.metadata[PARENT_KEY] = replace(produced.source, request_fingerprint="foreign")
    elif fault == "path": result.equity.iloc[-1] += 1.
    elif fault == "fill": result.metadata["fills_report"].loc[0, "fee"] += 1.
    else: result.equity = result.equity.iloc[1:]
    with pytest.raises((OutcomeInvalid, OutcomeUnavailable)):
        produce_completed_actions(result, produced)


@pytest.mark.parametrize("fault", ["dtype", "header", "missing"])
def test_adapter_attachment_preserves_bad_optional_sidecar_and_valid_account(fault):
    from quantbt.core.intrabar_action_source import attach_intrabar_action_source, InvalidIntrabarActionSourceV1
    result, payload, *_ = action_recorded()
    parent = result.metadata[PARENT_KEY]
    del result.metadata[ACTION_KEY]
    if fault == "dtype": payload[IDS_KEY] = payload[IDS_KEY].astype(float)
    elif fault == "header": payload[HEADER_KEY]["unexpected"] = ["preserve", 3]
    else: del payload[HEADER_KEY]
    received = {key: payload[key] for key in (HEADER_KEY, IDS_KEY) if key in payload}
    attach_intrabar_action_source(payload=payload, result=result, source=parent)
    failure = result.metadata["intrabar_action_invalid_v1"]
    assert type(failure) is InvalidIntrabarActionSourceV1
    saved = pickle.loads(failure.raw_sidecar_pickle)
    assert saved.keys() == received.keys()
    if HEADER_KEY in saved: assert saved[HEADER_KEY] == received[HEADER_KEY]
    assert np.array_equal(saved[IDS_KEY], received[IDS_KEY]) and saved[IDS_KEY].dtype == received[IDS_KEY].dtype
    for operation in (deepcopy, lambda v: pickle.loads(pickle.dumps(v))):
        assert operation(failure) == failure
    group = completed_outcome_metrics(result)
    assert group["status"] == "available" and group["closed_action"]["status"] == "invalid"
    assert group["closed_action"]["metrics"] == []
    assert group["closed_action"]["source_failure"] == failure.to_metadata()
    json.dumps(group, allow_nan=False)
    with pytest.raises(OutcomeInvalid, match="already attached"):
        attach_intrabar_action_source(payload=payload, result=result, source=parent)
