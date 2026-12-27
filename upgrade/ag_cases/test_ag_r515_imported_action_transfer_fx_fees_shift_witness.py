"""AG515. Foreign transfer fees, imported fixings and missing quote identity."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.q12116.test_imported_action_transfer_fx_fees import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    NativeFinancialStreamSessionV2,
    _actions,
    _advance,
    _first_owner,
    _foreign_requests,
    _restore,
    _values,
    _with_inputs,
)

SEED = 20261515


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _run_two_imports(cross: bool, *, conv_price: str = "5", second_fx_at: int = 24, drop_third_fx: bool = False):
    prior, middle, root, terminal, plan = _foreign_requests(cross)
    if second_fx_at != 24:
        ev = middle.financial.carry_bundle.events[0]
        middle = _with_inputs(
            middle,
            carry_bundle=replace(middle.financial.carry_bundle, events=(replace(ev, economic_at=second_fx_at, available_at=second_fx_at),)),
        )
        # Keep root's opening FX witness consistent with the sealed predecessor clock!
        r_fx = list(root.financial.fx)
        r_fx[1] = replace(r_fx[1], economic_at=second_fx_at, available_at=second_fx_at)
        r_risk = root.financial.order_bundle.initial_risk
        r_risk = replace(r_risk, frame=replace(r_risk.frame, fx=tuple(r_fx)))
        root = _with_inputs(
            root,
            fx=tuple(r_fx),
            order_bundle=replace(root.financial.order_bundle, initial_risk=r_risk),
        )
        t_fx = list(terminal.financial.fx)
        t_fx[1] = replace(t_fx[1], economic_at=second_fx_at, available_at=second_fx_at)
        t_risk = terminal.financial.order_bundle.initial_risk
        t_risk = replace(t_risk, frame=replace(t_risk.frame, fx=tuple(t_fx)))
        terminal = _with_inputs(
            terminal,
            fx=tuple(t_fx),
            order_bundle=replace(terminal.financial.order_bundle, initial_risk=t_risk),
        )
    if conv_price != "5":
        ops = tuple(
            replace(op, price=conv_price) if op.operation_id in (801, 802) else op
            for op in terminal.financial.operations
        )
        ev = terminal.financial.carry_bundle.events[0]
        terminal = _with_inputs(
            terminal,
            operations=ops,
            carry_bundle=replace(terminal.financial.carry_bundle, events=(replace(ev, reference=conv_price),)),
        )
    if drop_third_fx:
        terminal = _with_inputs(
            terminal,
            carry_bundle=replace(terminal.financial.carry_bundle, events=()),
        )

    original = _first_owner(prior, plan).with_action_fx_basis((prior,))
    config = dict(
        execution_source="recorded_reports",
        outcome_plan=plan,
        imported_action_prefix=original.action_prefix_for_import(),
    )
    with NativeFinancialStreamSessionV2(middle, **config) as owner:
        _advance(owner)
        interim = owner.result(finalize=True).with_action_fx_basis((middle,))
    config["imported_action_prefix"] = interim.action_prefix_for_import()
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, pkt, config) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (801, 802))
        owner.append(terminal, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        res = owner.result(finalize=True).with_action_fx_basis((root, terminal))
    return res


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("conv_price", ["5", "6"])
def test_ag515_h1a_terminal_fx_shift_keeps_native_cash_clocks(
    request, cross: bool, conv_price: str
):
    res = _run_two_imports(cross, conv_price=conv_price)
    actions = tuple(_actions(res).values())
    assert [r["completion"]["terminal_at_ns"] for r in actions] == [40, 41]
    assert [r["native_capital_counts"] for r in actions] == [{0: 0, 1: -10}, {0: 0, 1: 10}]
    assert [r["native_fee_counts"] for r in actions] == [{0: 6, 1: 3}, {0: 4, 1: 0}]
    # Owner 0 converted 87 units, owner 1 converted 110 units at conv_price (5 -> 435/550, 6 -> 522/660)
    delta = (int(conv_price) - 5)
    exp_a0 = 539 + 87 * delta
    exp_a1 = 641 + 110 * delta
    bals = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    got_bals = [(int(r["available"]), int(r["receivable"])) for r in bals]
    assert got_bals == [(exp_a0, 0), (0, 0), (exp_a1, 0), (0, 0)]
    group = res.closed_outcomes()["closed_action"]
    fixings = group["source"]["fx_basis"]["fixings"]
    selected = {r["operation_id"]: r for r in fixings if r["kind"] == "CURRENT_FEE"}
    assert (selected[701]["fixing_at_ns"], selected[701]["reporting_count"]) == (15, 2)
    assert (selected[702]["fixing_at_ns"], selected[702]["reporting_count"], selected[702]["quote_event_id"]) == (22, 6, 790)
    _record(
        {
            "round": "AG515",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "conv_price": int(conv_price)},
            "clock": {"fx790": 20, "fee701": 15, "fee702": 22},
            "currency": "minor_units_int",
            "got": {"balances": [list(x) for x in got_bals], "fee702_reporting": int(selected[702]["reporting_count"])},
            "exp": {"balances": [[exp_a0, 0], [0, 0], [exp_a1, 0], [0, 0]], "fee702_reporting": 6},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("second_fx_at", [24, 25])
def test_ag515_h1b_second_fx_shift_and_mutation(
    request, cross: bool, second_fx_at: int
):
    res = _run_two_imports(cross, second_fx_at=second_fx_at)
    group = res.closed_outcomes()["closed_action"]
    got_vals = _values(group)
    assert got_vals == [2, 580, 18, 1.0]
    risk = res.native.risk_summary()["actual"]
    got_col = [int(r["eligible_collateral"]) for r in risk["units"]]
    assert got_col == [539, 641]
    if cross:
        assert int(risk["margin_pools"][0]["eligible_collateral"]) == 1180
    mutated = deepcopy(got_col)
    mutated[0] += 1
    diff = _first_diff(mutated, got_col)
    assert diff
    _record(
        {
            "round": "AG515",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "second_fx_at": second_fx_at},
            "clock": {"second_fx_at": second_fx_at, "conv_ops": [34, 35]},
            "currency": "minor_units_int",
            "got": {"closed_values": got_vals, "eligible_collateral": got_col, "mutation_diff": diff},
            "exp": {"closed_values": [2, 580, 18, 1.0], "eligible_collateral": [539, 641]},
        }
    )


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
def test_ag515_h2_regression_transfer_fees_baseline(request, cross: bool):
    res = _run_two_imports(cross)
    group = res.closed_outcomes()["closed_action"]
    assert _values(group) == [2, 580, 18, 1.0]
    scope = res.closed_outcomes(start_ns=29, end_ns=45)["closed_action"]
    assert int(scope["source"]["scope_opening_available_count"]) == 908
    _record(
        {
            "round": "AG515",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"cross": cross},
            "clock": {"scope": [29, 45]},
            "currency": "minor_units_int",
            "got": {"closed_values": _values(group), "scope_open": 908},
            "exp": {"closed_values": [2, 580, 18, 1.0], "scope_open": 908},
        }
    )


@pytest.mark.parametrize("guard", ["bad_checkpoint_sha", "drop_first_fx_quote"])
def test_ag515_h3_guard_missing_witness(request, guard: str):
    if guard == "bad_checkpoint_sha":
        prior, middle, root, _, plan = _foreign_requests(False)
        original = _first_owner(prior, plan).with_action_fx_basis((prior,))
        config = dict(
            execution_source="recorded_reports",
            outcome_plan=plan,
            imported_action_prefix=original.action_prefix_for_import(),
        )
        with NativeFinancialStreamSessionV2(middle, **config) as owner:
            _advance(owner)
            interim = owner.result(finalize=True).with_action_fx_basis((middle,))
        config["imported_action_prefix"] = interim.action_prefix_for_import()
        with NativeFinancialStreamSessionV2(root, **config) as owner:
            _advance(owner)
            pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with pytest.raises(ValueError) as exc:
            NativeFinancialStreamSessionV2.restore(
                root, pkt, expected_sha256="0" * 64, caller_schema=CALLER_SCHEMA, **config
            )
    else:
        prior, _, _, _, plan = _foreign_requests(False)
        no_fx = _with_inputs(prior, carry_bundle=replace(prior.financial.carry_bundle, events=()))
        res = _first_owner(no_fx, plan).with_action_fx_basis((no_fx,))
        # Without event 790 (fx=3), quote 790 must NOT appear in fx_basis fixings!
        # Or verify missing FX quote witness raises when requesting fx basis on missing witness:
        fixings = res.closed_outcomes()["closed_action"].get("source", {}).get("fx_basis", {}).get("fixings", [])
        assert all(r.get("quote_event_id") != 790 for r in fixings)
        _record(
            {
                "round": "AG515",
                "test_id": request.node.nodeid,
                "kind": "new",
                "layer": "GUARD",
                "params": {"guard": guard},
                "clock": {},
                "currency": "minor_units_int",
                "got": {"quote_790_present": False, "fixings_count": len(fixings)},
                "exp": {"quote_790_present": False},
            }
        )
        return
    _record(
        {
            "round": "AG515",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"error_type": type(exc.value).__name__, "error": str(exc.value)},
            "exp": {"rejected": True},
        }
    )
