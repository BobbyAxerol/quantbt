"""AG493. Funding for the original long after closing and reversing with two detachments."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from tests.q12116.test_physical_action_receipts import _actions, _metrics
from tests.q12116.test_predeclared_funding_handoff import (
    funding_suffix,
    funding_tape,
    reference,
    with_financial,
)
from tests.q12116.test_predeclared_report_lineage_handoff import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    _balances,
    _client_views,
    _first_owner,
    _restore,
    _rows,
    at_horizon,
    config,
)

SEED = 20261493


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


def _extra_leg(identifier: int, submit: int, side: int, price: int, fill_at: int, recv_at: int, reduce_only: bool):
    cmd = OrderExecutionCommand(
        action="place",
        command_id=identifier,
        order_id=identifier,
        task_id=identifier,
        revision_id=1,
        account=0,
        symbol=0,
        side=side,
        style="limit",
        price_ticks=price,
        tif="gtc",
        demand_unit="lots",
        demand_count=1,
        reduce_only=reduce_only,
        post_only=False,
    )
    sched = OrderExecutionScheduledCommand(
        command=cmd,
        event_id=identifier + 100,
        source_id=identifier + 100,
        source_sequence=0,
        economic_at=submit,
        available_at=submit,
        received_at=submit,
    )
    op = FinancialOperation(
        identifier + 200,
        identifier + 200,
        "position_fill",
        (0, 0, side),
        fill_at,
        fill_at,
        correlation_id=identifier,
        price=str(price),
        definition_revision=1,
        fees=((0, 1, 700 + identifier),),
    )
    rep = OrderExecutionRecordedReport(
        event_id=identifier + 300,
        source_id=identifier + 300,
        source_sequence=0,
        economic_at=fill_at,
        available_at=fill_at,
        received_at=recv_at,
        order_id=identifier,
        report_id=identifier + 400,
        order_revision_id=1,
        mode="incremental",
        quantity_lots=1,
        fill_id=identifier + 400,
        price_ticks=price,
        operation=op,
    )
    return sched, rep


def _close_reverse_whole(cross: bool, revised: str):
    _, whole, plan = funding_tape(23, cross, initial="0.01", revised=revised, predeclared=True)
    data = whole.financial
    book = data.order_bundle
    # Under FinancialActionPlanV6, position-opening fills belong in `operations`
    # while `scheduled_commands` carries only reduce-only placements, lot amends, or cancels.
    op_rev_open = FinancialOperation(
        35,
        35,
        "position_fill",
        (0, 0, -1),
        16,
        16,
        price="105",
        definition_revision=1,
        fees=((0, 1, 715),),
    )
    s16, r16 = _extra_leg(16, 19, 1, 102, 20, 22, True)
    new_book = replace(
        book,
        scheduled_commands=(*book.scheduled_commands, s16),
        recorded_reports=(*book.recorded_reports, r16),
    )
    return with_financial(
        whole,
        replace(data, operations=(*data.operations, op_rev_open), order_bundle=new_book),
    ), plan


def _filter_carry(req, max_at: int):
    data = req.financial
    evs = tuple(e for e in data.carry_bundle.events if e.available_at <= max_at)
    return replace(req, financial=replace(data, carry_bundle=replace(data.carry_bundle, events=evs)))


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled-cross"])
@pytest.mark.parametrize("revised,final_amt", [("0.02", -2), ("-0.01", 1)])
@pytest.mark.parametrize("predeclared", [False, True], ids=["learned", "predeclared"])
def test_ag493_h1a_close_reverse_after_fixing_two_detachments(
    request, cross: bool, revised: str, final_amt: int, predeclared: bool
):
    whole, plan = _close_reverse_whole(cross, revised)
    _, expected = reference(whole, plan, 23)

    # Detach 1 at cut1=23 (after close+reverse+close, before payment 1002 at t=24)
    src1 = at_horizon(whole, 23)
    if not predeclared:
        src1 = _filter_carry(src1, 23)
    prior1 = _first_owner(src1, plan).with_action_fx_basis((src1,))
    bal1 = _balances(prior1)
    assert bal1 == {(0, 0): (109, 0, 0, 0), (1, 0): (92, 0, 0, 0)}

    # Advance to cut2=25 (payment 1002 posted at t=24 -> cash 108, before revision 1003 at t=26)
    src2 = at_horizon(whole, 25)
    if not predeclared:
        src2 = _filter_carry(src2, 25)
    mid_req = funding_suffix(prior1, src2, 23, new_funding=not predeclared)
    with NativeFinancialStreamSessionV2(mid_req, **config(prior1, plan)) as owner:
        _client_views(owner)
        prior2 = owner.result(finalize=True).with_action_fx_basis((mid_req,))
    bal2 = _balances(prior2)
    assert bal2 == {(0, 0): (108, 0, 0, 0), (1, 0): (92, 0, 0, 0)}

    # Detach 2 at cut2=25 (revision 1003 arrives AFTER 2nd detachment!)
    root2 = funding_suffix(prior2, src2, 25)
    tail2 = funding_suffix(prior2, whole, 25, new_funding=not predeclared)
    opts2 = config(prior2, plan)
    with NativeFinancialStreamSessionV2(root2, **opts2) as owner:
        assert _client_views(owner) == {}
        assert _balances(owner.result()) == bal2
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root2, packet, opts2) as owner:
        owner.append(tail2, expected_generation=0)
        _client_views(owner)
        final = owner.result(finalize=True).with_action_fx_basis((root2, tail2))

    got_bal = _balances(final)
    exp_bal = {(0, 0): (109 + final_amt, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    assert got_bal == _balances(expected) == exp_bal
    ent, = _rows(final, "carry.entitlements")
    pay, = _rows(final, "carry.funding_payments")
    assert (int(ent["lots"]), bool(ent["paid"])) == (1, True)
    assert (int(pay["payment_id"]), int(pay["amount"]), int(pay["revision"])) == (1002, final_amt, 1)
    got_metrics = _metrics(final)
    assert got_metrics == _metrics(expected)
    assert [got_metrics[k] for k in ("closed_count", "net_pnl", "allocated_fee", "allocated_funding_cost")] == [
        2, 1 + final_amt, 7, -final_amt
    ]
    _record(
        {
            "round": "AG493",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "revised": revised, "predeclared": predeclared},
            "clock": {"fixing": 3, "reverse_open": 16, "reverse_close": 20, "cut1": 23, "payment": 24, "cut2": 25, "revision": 26},
            "currency": "reporting_int",
            "got": {
                "bal_cut1": {f"{k[0]}:{k[1]}": list(v) for k, v in bal1.items()},
                "bal_cut2": {f"{k[0]}:{k[1]}": list(v) for k, v in bal2.items()},
                "bal_final": {f"{k[0]}:{k[1]}": list(v) for k, v in got_bal.items()},
                "ent_lots": int(ent["lots"]),
                "payment": dict(payment_id=int(pay["payment_id"]), amount=int(pay["amount"]), rev=int(pay["revision"])),
                "metrics": {k: got_metrics[k] for k in ("closed_count", "net_pnl", "allocated_fee", "allocated_funding_cost")},
            },
            "exp": {"bal_final": {f"{k[0]}:{k[1]}": list(v) for k, v in exp_bal.items()}, "final_amt": final_amt, "ent_lots": 1},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag493_h1b_future_revision_invariance_and_mutation(request, cross: bool):
    w_a, plan = _close_reverse_whole(cross, "0.02")
    w_b, _ = _close_reverse_whole(cross, "0.05")
    p1_a = _first_owner(at_horizon(w_a, 23), plan).with_action_fx_basis((at_horizon(w_a, 23),))
    p1_b = _first_owner(at_horizon(w_b, 23), plan).with_action_fx_basis((at_horizon(w_b, 23),))
    assert _balances(p1_a) == _balances(p1_b)
    p2_a = _first_owner(at_horizon(w_a, 25), plan).with_action_fx_basis((at_horizon(w_a, 25),))
    p2_b = _first_owner(at_horizon(w_b, 25), plan).with_action_fx_basis((at_horizon(w_b, 25),))
    assert _balances(p2_a) == _balances(p2_b)
    got_bal = {f"{k[0]}:{k[1]}": list(v) for k, v in _balances(p2_a).items()}
    mutated = deepcopy(got_bal)
    mutated["0:0"][0] -= 1
    diff = _first_diff(mutated, got_bal)
    assert diff and "0:0[0]" in diff
    _record(
        {
            "round": "AG493",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"cross": cross, "future_revised": ["0.02", "0.05"]},
            "clock": {"cut1": 23, "cut2": 25, "revision": 26},
            "currency": "reporting_int",
            "got": {"bal_cut2": got_bal, "mutation_diff": diff},
            "exp": {"prefix_equal": True},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag493_h2_regression_baseline_cut24(request, cross: bool):
    source, whole, plan = funding_tape(24, cross, initial="0.01", revised="0.02")
    _, expected = reference(whole, plan, 24)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, tail = (funding_suffix(prior, r, 24) for r in (source, whole))
    opts = config(prior, plan)
    with NativeFinancialStreamSessionV2(root, **opts) as owner:
        _client_views(owner)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, opts) as owner:
        owner.append(tail, expected_generation=0)
        _client_views(owner)
        final = owner.result(finalize=True).with_action_fx_basis((root, tail))
    assert _balances(final) == _balances(expected) == {(0, 0): (106, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    _record(
        {
            "round": "AG493",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"cross": cross, "cut": 24},
            "clock": {"cut": 24, "revision": 26},
            "currency": "reporting_int",
            "got": {"bal": {f"{k[0]}:{k[1]}": list(v) for k, v in _balances(final).items()}},
            "exp": {"bal": {"0:0": [106, 0, 0, 0], "1:0": [92, 0, 0, 0]}},
        }
    )


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("replay_kind", ["payment_bill", "revision_bill"])
def test_ag493_h3_guard_replay_bill_after_second_detach(
    request, cross: bool, replay_kind: str
):
    whole, plan = _close_reverse_whole(cross, "0.02")
    src1 = at_horizon(whole, 23)
    prior1 = _first_owner(src1, plan).with_action_fx_basis((src1,))
    src2 = at_horizon(whole, 25)
    mid_req = funding_suffix(prior1, src2, 23)
    with NativeFinancialStreamSessionV2(mid_req, **config(prior1, plan)) as owner:
        _client_views(owner)
        prior2 = owner.result(finalize=True).with_action_fx_basis((mid_req,))
    root2 = funding_suffix(prior2, src2, 25)
    tail2 = funding_suffix(prior2, whole, 25)
    if replay_kind == "payment_bill":
        target = next(e for e in whole.financial.carry_bundle.events if e.event_id == 1002)
        dup = replace(target, event_id=4020, source_id=4021)
    else:
        target = next(e for e in whole.financial.carry_bundle.events if e.event_id == 1003)
        dup = replace(target, event_id=4010, source_id=4011)
    bad = replace(
        tail2,
        financial=replace(
            tail2.financial,
            carry_bundle=replace(tail2.financial.carry_bundle, events=(dup,)),
        ),
    )
    with NativeFinancialStreamSessionV2(root2, **config(prior2, plan)) as owner:
        _client_views(owner)
        st = owner.state()
        b_before = _balances(owner.result())
        with pytest.raises(ValueError) as exc:
            owner.append(bad, expected_generation=0)
        assert str(exc.value)
        assert owner.state() == st and _balances(owner.result()) == b_before
        owner.append(tail2, expected_generation=0)
        _client_views(owner)
        final = owner.result(finalize=True).with_action_fx_basis((root2, tail2))
    assert _balances(final) == {(0, 0): (107, 0, 0, 0), (1, 0): (92, 0, 0, 0)}
    _record(
        {
            "round": "AG493",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"cross": cross, "replay_kind": replay_kind},
            "clock": {"cut2": 25},
            "currency": "reporting_int",
            "got": {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)},
            "exp": {"error_type": "ValueError"},
        }
    )


def test_ag493_h3_guard_v6_rejects_non_reduce_only_placement(request):
    from quantbt.core.outcome_source import OutcomeInvalid

    _, whole, plan = funding_tape(23, True, initial="0.01", revised="0.02", predeclared=True)
    data = whole.financial
    book = data.order_bundle
    s15, r15 = _extra_leg(15, 15, -1, 105, 16, 18, False)
    bad = with_financial(
        whole,
        replace(
            data,
            order_bundle=replace(
                book,
                scheduled_commands=(*book.scheduled_commands, s15),
                recorded_reports=(*book.recorded_reports, r15),
            ),
        ),
    )
    with pytest.raises(OutcomeInvalid, match="V6 requires scheduled reduce-only placements") as exc:
        _first_owner(at_horizon(bad, 23), plan)
    _record(
        {
            "round": "AG493",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": "v6_non_reduce_only_placement"},
            "clock": {"cut": 23},
            "currency": "reporting_int",
            "got": {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)},
            "exp": {"match": "V6 requires scheduled reduce-only placements"},
        }
    )
