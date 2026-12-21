"""AG488. Requote priority and pending fee holds under shared liquidity."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_seeded_owner_priority import amend, contention
from tests.q12116.test_shared_owned_orders import fills, plan, wallets

SEED = 20261488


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


def _build_ack_case(
    *,
    ack_order: str,
    side: int,
    mode_amend: str,
    report_mode: str,
    until: int = 50,
    last_depth: int = 700,
    reverse_input: bool = False,
):
    if ack_order == "a_first":
        first_owner, second_owner = "a", "b"
        qty_first, qty_second = 500, 400
    else:
        first_owner, second_owner = "b", "a"
        qty_first, qty_second = 400, 500

    cmd1 = _command(10, 3, 0, side, qty_first, 100)
    cmd2 = _command(20, 3, 0, side, qty_second, 100)
    owners = [(10, first_owner), (20, second_owner)]
    cmds = [cmd1, cmd2]
    if reverse_input:
        cmds.reverse()
    if mode_amend == "rejected_plus1":
        cmds.append(amend(101, 10, 11, qty_first + 101))
        owners.append((101, first_owner))
    elif mode_amend == "valid_exact":
        cmds.append(amend(101, 10, 11, qty_first + 100))
        owners.append((101, first_owner))

    q1_depth = qty_second + 50
    quotes = (
        _quote(1, 15, side, q1_depth, 100),
        _quote(2, 25, side, last_depth, 100),
    )
    req = gross(
        tuple(c for c in cmds if c.available_at <= until),
        tuple(q for q in quotes if q.available_at <= until),
        horizon=until,
        fees=(),
    )
    f = req.financial
    book = replace(f.order_bundle, profile=replace(f.order_bundle.profile, report_mode=report_mode))
    return replace(req, financial=replace(f, order_bundle=book)), tuple(owners), (
        first_owner, second_owner, qty_first, qty_second, q1_depth
    )


def _oracle_ack(first_owner, second_owner, qty_first, qty_second, side, mode_amend, last_depth):
    q1 = qty_second + 50
    if mode_amend == "valid_exact":
        rem = {20: qty_second, 10: qty_first + 100}
        order = [20, 10]
        owner_map = {10: first_owner, 20: second_owner}
    else:
        rem = {10: qty_first, 20: qty_second}
        order = [10, 20]
        owner_map = {10: first_owner, 20: second_owner}
    expected = []
    for t, qty in ((15, q1), (25, last_depth)):
        for oid in order:
            done = min(qty, rem[oid])
            if done:
                expected.append([t, oid, owner_map[oid], side * done])
                rem[oid] -= done
                qty -= done
    return expected


@pytest.mark.parametrize("ack_order", ["a_first", "b_first"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("mode_amend", ["keep", "rejected_plus1", "valid_exact"])
@pytest.mark.parametrize("report_mode", ["incremental", "cumulative"])
def test_ag488_h1a_ack_order_rejected_vs_valid_exact_amend(
    request, ack_order: str, side: int, mode_amend: str, report_mode: str
):
    reverse_input = (ack_order == "b_first") ^ (side == -1)
    req, owners, meta = _build_ack_case(
        ack_order=ack_order,
        side=side,
        mode_amend=mode_amend,
        report_mode=report_mode,
        reverse_input=reverse_input,
    )
    first_owner, second_owner, qty_first, qty_second, _ = meta
    shared = plan(req, owners)
    out = shared.simulate()
    got_fills = [
        [int(r.report.economic_at), int(r.order_id), r.owner, int(r.signed_lots)]
        for r in fills(out)
    ]
    exp_fills = _oracle_ack(first_owner, second_owner, qty_first, qty_second, side, mode_amend, 700)
    assert got_fills == exp_fills

    # Verify ACK report order matches (10, 20) even when scheduled_commands reversed.
    acks = [(int(r.order_id), r.owner, int(r.report.economic_at)) for r in out.receipts if r.report.kind == "Accepted"]
    assert acks == [(10, first_owner, 5), (20, second_owner, 5)]

    amend_kinds = [r.report.kind for r in out.receipts if r.order_id == 10 and r.report.kind in ("Amended", "Rejected")]
    if mode_amend == "keep":
        assert amend_kinds == []
    elif mode_amend == "rejected_plus1":
        assert amend_kinds == ["Rejected"]
    else:
        assert amend_kinds == ["Amended"]

    got_wallets = {f"{a}:{c}": list(v) for (a, c), v in wallets(out).items()}
    assert got_wallets == {"0:1": [20000, 0]}

    # Client receipt frontier (feedback_latency_ns=3)
    for t in (14, 17, 18, 28):
        exp_lots = {
            f"0:0:net:{who}": sum(q for at, _, ow, q in exp_fills if t >= at + 3 and ow == who)
            for who in ("a", "b")
        }
        got_lots = {f"{k[0]}:{k[1]}:{k[2]}:{k[3]}": int(v) for k, v in out.received_lots(t).items()}
        assert got_lots == exp_lots

    # Cold restore at cut=12 (right after amend at t=11, before quote 1 at t=15)
    cut_req, _, _ = _build_ack_case(
        ack_order=ack_order, side=side, mode_amend=mode_amend, report_mode=report_mode, until=12, reverse_input=reverse_input
    )
    restored = restart(cut_req, req)
    cold = shared.reconcile(restored, expected_plan_identity=shared.identity)
    assert cold.receipts == out.receipts and wallets(cold) == wallets(out)

    _record(
        {
            "round": "AG488",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {
                "ack_order": ack_order,
                "side": side,
                "mode_amend": mode_amend,
                "report_mode": report_mode,
                "reverse_input": reverse_input,
            },
            "clock": {"t_eff": 5, "amend_at": 11, "cut": 12, "q1": 15, "q2": 25, "feedback_latency": 3},
            "currency": "cents",
            "got": {"acks": acks, "amend_kinds": amend_kinds, "fills": got_fills, "wallets": got_wallets},
            "exp": {"fills": exp_fills, "wallets": {"0:1": [20000, 0]}},
        }
    )


@pytest.mark.parametrize("fee_rate", ["0.01", "-0.01"])
@pytest.mark.parametrize("last_depth", [10, 700])
def test_ag488_h1b_fee_rebate_future_invariance_and_mutation(
    request, fee_rate: str, last_depth: int
):
    side = 1
    cmd1 = _command(10, 3, 0, side, 300, 100)
    cmd2 = _command(20, 3, 0, side, 300, 100)
    cmd3 = amend(101, 10, 11, 350)
    owners = ((10, "a"), (20, "b"), (101, "a"))
    fee = OrderExecutionFee(currency=1, minimum_count=0, basis="quote_notional", rate=fee_rate)
    q_a = (_quote(1, 15, side, 350, 100), _quote(2, 25, side, last_depth, 100))
    req = gross((cmd1, cmd2, cmd3), q_a, horizon=50, fees=(fee,))
    out = plan(req, owners).simulate()
    got_fills = [
        [int(r.report.economic_at), int(r.order_id), r.owner, int(r.signed_lots)]
        for r in fills(out)
    ]
    # cmd1 increased 300 -> 350, moves behind cmd2 (300). Quote 1 (350) fills b=300, a=50.
    rem_a = min(300, last_depth)
    exp_fills = [[15, 20, "b", 300], [15, 10, "a", 50], [25, 10, "a", rem_a]]
    assert got_fills == exp_fills
    fee_sign = 1 if fee_rate == "0.01" else -1
    total_lots = sum(abs(x[3]) for x in exp_fills)
    unfilled_a = 300 - rem_a
    fee_reserve = unfilled_a if fee_rate == "0.01" else 0
    exp_cash = 20000 - fee_sign * total_lots
    got_wallets = {f"{a}:{c}": list(v) for (a, c), v in wallets(out).items()}
    assert got_wallets == {"0:1": [exp_cash - fee_reserve, fee_reserve]}

    # Future invariance check vs depth=1
    req_alt = gross((cmd1, cmd2, cmd3), (_quote(1, 15, side, 350, 100), _quote(2, 25, side, 1, 100)), horizon=50, fees=(fee,))
    out_alt = plan(req_alt, owners).simulate()
    assert [r for r in out.receipts if r.report.economic_at < 25] == [
        r for r in out_alt.receipts if r.report.economic_at < 25
    ]

    mutated = deepcopy(got_fills)
    mutated[0][3] += 1
    diff = _first_diff(mutated, exp_fills)
    assert diff and "[0][3]" in diff
    _record(
        {
            "round": "AG488",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"fee_rate": fee_rate, "last_depth": last_depth},
            "clock": {"t_eff": 5, "amend_at": 11, "q1": 15, "q2": 25},
            "currency": "cents",
            "got": {"fills": got_fills, "wallets": got_wallets, "mutation_diff": diff},
            "exp": {"fills": exp_fills, "wallets": {"0:1": [exp_cash, 0]}},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
def test_ag488_h2_regression_contention_seed100(request, side: int):
    req, owners, expected = contention(100, side, "incremental")
    out = plan(req, owners).simulate()
    got_fills = [
        (int(r.report.economic_at), int(r.order_id), r.owner, int(r.signed_lots))
        for r in fills(out)
    ]
    assert got_fills == expected
    _record(
        {
            "round": "AG488",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"seed": 100, "side": side, "mode": "incremental"},
            "clock": {"horizon": 50},
            "currency": "cents",
            "got": {"fills": got_fills},
            "exp": {"fills": expected},
        }
    )


@pytest.mark.parametrize("guard", ["cross_owner_amend", "swapped_reconcile"])
def test_ag488_h3_guard_ownership_boundaries(request, guard: str):
    req, owners, _ = _build_ack_case(
        ack_order="a_first", side=1, mode_amend="valid_exact", report_mode="incremental"
    )
    if guard == "cross_owner_amend":
        bad_owners = ((10, "a"), (20, "b"), (101, "b"))
        with pytest.raises(ValueError, match="amend/cancel") as exc:
            plan(req, bad_owners)
        err_msg = str(exc.value)
        err_type = type(exc.value).__name__
    else:
        cut_req, _, _ = _build_ack_case(
            ack_order="a_first", side=1, mode_amend="valid_exact", report_mode="incremental", until=12
        )
        shared = plan(req, owners)
        restored = restart(cut_req, req)
        swapped = plan(req, ((10, "b"), (20, "a"), (101, "b")))
        with pytest.raises(ValueError, match="saved ownership") as exc:
            swapped.reconcile(restored, expected_plan_identity=shared.identity)
        err_msg = str(exc.value)
        err_type = type(exc.value).__name__
    _record(
        {
            "round": "AG488",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {"horizon": 50},
            "currency": "cents",
            "got": {"error_type": err_type, "error_msg": err_msg},
            "exp": {"error_type": "ValueError", "match": "amend/cancel" if guard == "cross_owner_amend" else "saved ownership"},
        }
    )
