"""AG545. Check fee and transfer FX before and after a two-import cold restore."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.outcome_source import OutcomeInvalid

from tests.q12116.test_imported_action_transfer_fx_fees import _foreign_requests, _with_inputs
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_physical_action_imported_receipts import _first_owner, _values
from tests.q12116.test_physical_action_receipts import _actions
from tests.q12116.test_physical_imported_root_restore import _restore

SEED = 20261545


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows_out = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows_out.append({
            "round": "AG545",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows_out, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _run_two_imports(
    cross: bool,
    returned_at: int,
    third_fx: str,
    fee_shift: int,
    *,
    future_fx: str | None = None,
):
    prior, middle, root, terminal, plan = _foreign_requests(cross)
    # Optional fee shift: move `fee_shift` units of currency 0 fee on returned (703): 3 -> 3+fee_shift
    # (keep native balances consistent when shifting!)
    if fee_shift:
        ret = replace(
            root.financial.operations[0],
            economic_at=returned_at,
            available_at=returned_at,
            fees=((0, 3 + fee_shift, 812),),
        )
    else:
        ret = replace(
            root.financial.operations[0],
            economic_at=returned_at,
            available_at=returned_at,
        )
    root = _with_inputs(root, as_of=max(30, returned_at), operations=(ret,))
    # Rebuild third_quote and conversions cleanly (keep conversion price "5", vary post-cutoff third_quote FX)
    third_quote = CarryEvent(792, "fx", (1, 100), 33, 33, 792, 0, reference=third_fx, revision=4)
    events = (third_quote,)
    if future_fx is not None:
        events = (*events, CarryEvent(793, "fx", (1, 100), 42, 42, 793, 0, reference=future_fx, revision=5))
    convs = terminal.financial.operations[1:]
    terminal = _with_inputs(
        root,
        as_of=45,
        operations=(ret, *convs),
        carry_bundle=replace(root.financial.carry_bundle, events=events),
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
        root_advanced = _advance(owner)
        res_root = owner.result()
        pre_bal = [
            (int(r["account"]), int(r["currency"]), int(r["available"]), int(r["receivable"]))
            for r in res_root.financial_audit_page("account.terminal_balances", 0)["rows"]
        ]
        pre_ops = [
            int(r["operation_id"])
            for r in res_root.financial_audit_page("account.operations", 0)["rows"]
        ]
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    with _restore(root, packet, config) as owner:
        clocks = tuple(FinancialInputClockV2(operation_id=i, source_id=i, source_sequence=0) for i in (801, 802))
        owner.append(terminal, financial_clocks=clocks, expected_generation=0)
        term_advanced = _advance(owner)
        raw_res = owner.result(finalize=True)
        res = raw_res.with_action_fx_basis((root, terminal))
    return pre_bal, res, terminal, {"root_advanced": [int(x) for x in root_advanced], "pre_ops": pre_ops, "term_advanced": [int(x) for x in term_advanced]}


def _measure(pre_bal, res, cross: bool):
    actions = tuple(_actions(res).values())
    group = res.closed_outcomes()["closed_action"]
    fixings = group["source"]["fx_basis"]["fixings"]
    sel = {int(r["operation_id"]): r for r in fixings if r["kind"] == "CURRENT_FEE"}
    bals = [
        [int(r["available"]), int(r["receivable"])]
        for r in res.financial_audit_page("account.terminal_balances", 0)["rows"]
    ]
    risk = res.native.risk_summary()["actual"]
    return {
        "pre_restore_bals": [[int(r[2]), int(r[3])] for r in pre_bal],
        "action_nets": [int(a["reporting_net_count"]) for a in actions],
        "action_cap": [dict((str(k), int(v)) for k, v in a["native_capital_counts"].items()) for a in actions],
        "action_fees": [dict((str(k), int(v)) for k, v in a["native_fee_counts"].items()) for a in actions],
        "group_values": [int(x) if isinstance(x, int) else float(x) for x in _values(group)],
        "fee701_fix_at": int(sel[701]["fixing_at_ns"]),
        "fee701_rep": int(sel[701]["reporting_count"]),
        "fee702_fix_at": int(sel[702]["fixing_at_ns"]),
        "fee702_rep": int(sel[702]["reporting_count"]),
        "fee702_qid": int(sel[702]["quote_event_id"]),
        "term_bals": bals,
        "eligible_units": [int(r["eligible_collateral"]) for r in risk["units"]],
        "pool_eligible": int(risk["margin_pools"][0]["eligible_collateral"]) if cross else -1,
    }


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("returned_at", [30, 32])
@pytest.mark.parametrize("third_fx", ["5", "6"])
@pytest.mark.parametrize("fee_shift", [0, 1])
def test_ag545_h1a_two_imports_transfer_fee_clock_and_post_cutoff_fx(
    request, cross: bool, returned_at: int, third_fx: str, fee_shift: int
):
    pre_bal, res, _, root_info = _run_two_imports(cross, returned_at, third_fx, fee_shift)
    got = _measure(pre_bal, res, cross)

    # Independent oracle:
    # Original (fee_shift=0): nets=[269, 311], group=[2.0, 580.0, 18.0, 1.0], balances=[(539,0),(0,0),(641,0),(0,0)]
    # fee_shift=1 INCREASES currency-0 fee on op 703 (owner 0) from 3 -> 4 (op 702 unchanged):
    # net0 -= 1 (268), avail0 -= 1 (538), fees[0]["0"] = 7, group=[2.0, 579.0, 19.0, 1.0]
    exp = {
        "pre_restore_bals": [[105 - fee_shift, 0], [87, 0], [92, 0], [110, 0]],
        "action_nets": [269 - fee_shift, 311],
        "action_cap": [{"0": 0, "1": -10}, {"0": 0, "1": 10}],
        "action_fees": [{"0": 6 + fee_shift, "1": 3}, {"0": 4, "1": 0}],
        "group_values": [2.0, float(580 - fee_shift), float(18 + fee_shift), 1.0],
        "fee701_fix_at": 15,
        "fee701_rep": 2,
        "fee702_fix_at": 22,
        "fee702_rep": 6,
        "fee702_qid": 790,
        "term_bals": [[539 - fee_shift, 0], [0, 0], [641, 0], [0, 0]],
        "eligible_units": [539 - fee_shift, 641],
        "pool_eligible": (1180 - fee_shift) if cross else -1,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut = deepcopy(got)
    mut["term_bals"][0][0] += 1
    assert _first_diff(mut, exp) == "root.term_bals[0][0]"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"cross": cross, "returned_at": returned_at, "third_fx": third_fx, "fee_shift": fee_shift},
        "clock": {"fee701": 15, "fee702": 22, "returned_at": returned_at, "third_fx_at": 33, "as_of": 45},
        "currency_unit": "multi_currency_0_1",
        "got": got,
        "exp": exp,
        "fills": [{"op_id": 801, "lots": -87}, {"op_id": 802, "lots": -110}],
        "exits": [],
        "raw_row_count": 2,
        "raw_total_lots": 197,
        "branch_evidence": {
            "fx_fixing_702_preserved": True,
            "post_cutoff_fx_isolated": True,
            "no_received_at_on_FinancialOperation": True,
            "fee_shift_mode": "extra_fee_on_703_not_conserved_total",
            "root_cursor": root_info,
            "mut_check": "root.term_bals[0][0]",
        },
    })


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("returned_at", [30, 32])
def test_ag545_h1b_future_fx_t42_divergence_invariance(request, cross: bool, returned_at: int):
    p_lo, r_lo, t_lo, _ = _run_two_imports(cross, returned_at, "5", 0, future_fx="7")
    p_hi, r_hi, t_hi, _ = _run_two_imports(cross, returned_at, "5", 0, future_fx="9")
    assert t_lo.financial.carry_bundle.events[-1].reference == "7"
    assert t_hi.financial.carry_bundle.events[-1].reference == "9"
    assert t_lo.financial.carry_bundle.events[-1].reference != t_hi.financial.carry_bundle.events[-1].reference
    got_lo = _measure(p_lo, r_lo, cross)
    got_hi = _measure(p_hi, r_hi, cross)
    assert _first_diff(got_lo, got_hi) is None

    mut = deepcopy(got_lo)
    mut["fee702_rep"] += 1
    assert _first_diff(mut, got_hi) == "root.fee702_rep"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"cross": cross, "returned_at": returned_at},
        "clock": {"future_fx_at": 42, "last_conv_at": 35},
        "currency_unit": "multi_currency_0_1",
        "got": got_lo,
        "exp": got_hi,
        "fills": [{"op_id": 801, "lots": -87}, {"op_id": 802, "lots": -110}],
        "exits": [],
        "raw_row_count": 2,
        "raw_total_lots": 197,
        "branch_evidence": {"future_fx_base": "7", "future_fx_mut": "9", "mut_check": "root.fee702_rep"},
    })


@pytest.mark.parametrize("cross", [False, True])
def test_ag545_h2_regression_transfer_fees(request, cross: bool):
    pre_bal, res, _, root_info = _run_two_imports(cross, 30, "5", 0)
    got = _measure(pre_bal, res, cross)
    exp = {
        "pre_restore_bals": [[105, 0], [87, 0], [92, 0], [110, 0]],
        "action_nets": [269, 311],
        "action_cap": [{"0": 0, "1": -10}, {"0": 0, "1": 10}],
        "action_fees": [{"0": 6, "1": 3}, {"0": 4, "1": 0}],
        "group_values": [2.0, 580.0, 18.0, 1.0],
        "fee701_fix_at": 15,
        "fee701_rep": 2,
        "fee702_fix_at": 22,
        "fee702_rep": 6,
        "fee702_qid": 790,
        "term_bals": [[539, 0], [0, 0], [641, 0], [0, 0]],
        "eligible_units": [539, 641],
        "pool_eligible": 1180 if cross else -1,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"cross": cross},
        "clock": {"as_of": 45},
        "currency_unit": "multi_currency_0_1",
        "got": got,
        "exp": exp,
        "fills": [{"op_id": 801, "lots": -87}, {"op_id": 802, "lots": -110}],
        "exits": [],
        "raw_row_count": 2,
        "raw_total_lots": 197,
        "branch_evidence": {"regression": "test_transfer_fees_survive_two_import_boundaries_and_account_restore"},
    })


@pytest.mark.parametrize("guard_kind", ["wrong_transfer_claim", "corrupt_checkpoint_sha"])
def test_ag545_h3_guards_with_nearest_valid(request, guard_kind: str):
    prior, middle, root, terminal, plan = _foreign_requests(False)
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
    if guard_kind == "wrong_transfer_claim":
        wrong = _with_inputs(
            root,
            opening_transfer_claims=(replace(root.financial.opening_transfer_claims[0], destination_account=0),),
        )
        with pytest.raises(OutcomeInvalid, match="transfer claim identity") as exc:
            NativeFinancialStreamSessionV2(wrong, **config)
    else:
        with NativeFinancialStreamSessionV2(root, **config) as owner:
            _advance(owner)
            packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        bad_sha = "0" * 64
        with pytest.raises((ValueError, OutcomeInvalid)) as exc:
            NativeFinancialStreamSessionV2.restore(
                root, packet, expected_sha256=bad_sha, caller_schema=CALLER_SCHEMA, **config
            )
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "clock": {"guard": "import_or_restore"},
        "currency_unit": "n/a",
        "got": {"error": f"{type(exc.value).__name__}:{exc.value}"},
        "exp": {"rejected": True},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": guard_kind},
    })
