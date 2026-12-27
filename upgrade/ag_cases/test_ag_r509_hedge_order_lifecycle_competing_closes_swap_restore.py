"""AG509. Same-clock hedge closes with reversed cancel and amend order."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand
from tests.q12116.test_hedge_order_lifecycle import (
    LONG_CLOSE,
    LONG_ENTRY,
    SHORT_CLOSE,
    SHORT_ENTRY,
    _advance,
    _cash,
    _command,
    _order_state,
    _quote,
    _risk,
    fills,
    hedge_case,
    hedge_positions,
    reports,
    run_hedge,
)

SEED = 20261509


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


@pytest.mark.parametrize("swap_order", ["amend_first", "cancel_first"])
@pytest.mark.parametrize("amend_lots", [4, 5])
@pytest.mark.parametrize("feedback", [0, 3])
def test_ag509_h1a_competing_closes_swap_amend_cancel_and_opposite_leg(
    request, swap_order: str, amend_lots: int, feedback: int
):
    peer_long = 105
    new_short = 106
    t_amend, t_cancel = (16, 20) if swap_order == "amend_first" else (20, 16)
    amendment = OrderExecutionCommand(
        action="amend", command_id=203, order_id=LONG_CLOSE,
        revision_id=2, demand_unit="lots", demand_count=amend_lots,
    )
    cancel_cmd = OrderExecutionCommand(action="cancel", command_id=204, order_id=LONG_CLOSE)
    cmds = (
        _command(LONG_CLOSE, 12, 0, -1, 6, 104, reduce_only=True),
        _command(peer_long, 13, 0, -1, 4, 104, reduce_only=True),
        _command(new_short, 14, 0, -1, 2, 104),
        OrderExecutionScheduledCommand(
            command=amendment, event_id=10_203, source_id=20_203,
            source_sequence=0, economic_at=t_amend, available_at=t_amend, received_at=t_amend,
        ),
        OrderExecutionScheduledCommand(
            command=cancel_cmd, event_id=10_204, source_id=20_204,
            source_sequence=0, economic_at=t_cancel, available_at=t_cancel, received_at=t_cancel,
        ),
    )
    quotes = (
        _quote(3, 15, -1, 2, 104),
        _quote(4, 19, -1, 5, 104),
        _quote(5, 25, 1, 2, 106),
    )
    res = run_hedge(
        hedge_case(
            commands=cmds,
            quotes=quotes,
            sides=((LONG_CLOSE, "long"), (peer_long, "long"), (new_short, "short")),
            feedback=feedback,
        )
    )
    got_fills = [
        [int(f["order_id"]), int(f["economic_at"]), int(f["received_at"]), int(f["fill_delta_lots"])]
        for f in fills(res)
    ]
    # At t=15 quote(2@104): LONG_CLOSE fills 2@104 (leaves 4 working).
    # If cancel_first (cancel at 16, effect 18): LONG_CLOSE is canceled BEFORE t=19!
    #   Then at t=19 quote(5@104): peer_long fills 4@104 and new_short fills 1@104!
    # If amend_first (amend at 16, cancel at 20 effect 22): LONG_CLOSE stays live with amend_lots!
    #   At t=19 quote(5@104): LONG_CLOSE fills min(amend_lots-2, 5), peer_long fills remainder.
    if swap_order == "cancel_first":
        exp_after15 = [[peer_long, 19, 19 + feedback, 4], [new_short, 19, 19 + feedback, 1]]
        exp_long = 4
        exp_short = -7
    else:
        lc_rem = amend_lots - 2
        exp_after15 = [[LONG_CLOSE, 19, 19 + feedback, lc_rem], [peer_long, 19, 19 + feedback, 5 - lc_rem]]
        exp_long = 10 - (2 + lc_rem + (5 - lc_rem))
        exp_short = -6
    exp_fills = [
        [LONG_ENTRY, 5, 5 + feedback, 10],
        [SHORT_ENTRY, 10, 10 + feedback, 6],
        [LONG_CLOSE, 15, 15 + feedback, 2],
        *exp_after15,
    ]
    assert got_fills == exp_fills
    got_pos = {s: v[0] for s, v in hedge_positions(res).items()}
    assert got_pos == {"long": exp_long, "short": exp_short}
    got_cash = list(_cash(res))
    got_risk = list(_risk(res))
    # Independent fee + fee-reserve oracle: minimum_count=100 per fill and per
    # working order with remaining unfilled leaves (amend_first: peer_long + new_short = 200;
    # cancel_first: new_short = 100).
    exp_fees = 100 * len(exp_fills)
    exp_reserved = 200 if swap_order == "amend_first" else 100
    exp_realized_long = (10 - exp_long) * (104 - 100) * 100
    exp_total_cash = 100_000 + exp_realized_long - exp_fees
    assert got_cash == [exp_total_cash - exp_reserved, exp_reserved]
    _record(
        {
            "round": "AG509",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"swap_order": swap_order, "amend_lots": amend_lots, "feedback": feedback},
            "clock": {"partial": 15, "amend": t_amend, "cancel": t_cancel, "quote4": 19},
            "currency": "minor_units_int",
            "got": {"fills": got_fills, "pos": got_pos, "cash": got_cash, "risk": got_risk},
            "exp": {
                "fills": exp_fills,
                "pos": {"long": exp_long, "short": exp_short},
                "cash": [exp_total_cash - exp_reserved, exp_reserved],
                "fees": exp_fees,
            },
        }
    )


@pytest.mark.parametrize("feedback", [0, 3])
@pytest.mark.parametrize("include_q4", [True, False])
def test_ag509_h1b_restore_and_post_cutoff_quote_divergence(
    request, feedback: int, include_q4: bool
):
    arguments = dict(
        commands=(_command(LONG_CLOSE, 13, 0, -1, 4, 104, reduce_only=True),),
        sides=((LONG_CLOSE, "long"),),
        feedback=feedback,
    )
    q3 = _quote(3, 15, -1, 2, 104)
    q4 = _quote(4, 20, -1, 2, 104)
    prefix = hedge_case(horizon=16, quotes=(q3,), **arguments)
    full_hit = hedge_case(quotes=(q3, q4), **arguments)
    full_miss = hedge_case(quotes=(q3,), **arguments)
    assert full_hit.financial.order_bundle.opportunities != full_miss.financial.order_bundle.opportunities

    chosen = full_hit if include_q4 else full_miss
    schema = "quantbt.test.ag509.restore.v1"

    def resume(owner):
        owner.append(chosen, expected_generation=0)
        _advance(owner)
        return owner.result(finalize=True)

    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        interim = session.result()
        assert hedge_positions(interim) == {"long": (8, 100.0, 800), "short": (-6, 110.0, 0)}
        pkt = session.checkpoint(caller_schema=schema, caller_state=b"ag509")
        warm = resume(session)
    cold, st = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema
    )
    with cold:
        assert st == b"ag509"
        cold_res = resume(cold)
    got_pos = {s: list(v) for s, v in hedge_positions(cold_res).items()}
    assert got_pos == {s: list(v) for s, v in hedge_positions(warm).items()}
    if include_q4:
        assert got_pos["long"] == [6, 100.0, 1600]
    else:
        assert got_pos["long"] == [8, 100.0, 800]
    mutated = deepcopy(got_pos)
    mutated["long"][0] += 1
    diff = _first_diff(mutated, got_pos)
    assert diff
    _record(
        {
            "round": "AG509",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"feedback": feedback, "include_q4": include_q4},
            "clock": {"cut": 16, "q4_at": 20},
            "currency": "minor_units_int",
            "got": {"positions": got_pos, "cash": list(_cash(cold_res)), "post_cut_inputs_differ": True, "mutation_diff": diff},
            "exp": {"long_lots": 6 if include_q4 else 8},
        }
    )


@pytest.mark.parametrize("mode", ["both_legs", "competing_over_position"])
def test_ag509_h2_regression_hedge_baseline(request, mode: str):
    if mode == "both_legs":
        res = run_hedge(hedge_case())
        assert hedge_positions(res) == {"long": (10, 100.0, 0), "short": (-6, 110.0, 0)}
        assert _cash(res) == (99_800, 0)
        assert _risk(res) == pytest.approx((1_078.0, 1_680.0, 84.0, 16.8))
        got = {"cash": list(_cash(res)), "risk": list(_risk(res))}
        exp = {"cash": [99_800, 0]}
    else:
        other = 105
        res = run_hedge(
            hedge_case(
                commands=(
                    _command(LONG_CLOSE, 13, 0, -1, 7, 104, reduce_only=True),
                    _command(other, 14, 0, -1, 7, 104, reduce_only=True),
                ),
                quotes=(_quote(3, 15, -1, 20, 104),),
                sides=((LONG_CLOSE, "long"), (other, "long")),
            )
        )
        rej, = [r for r in reports(res) if r["order_id"] == other and r["report_kind"] == 2]
        assert rej["reason"] == "pending reduce-only completion requires path-dependent sizing"
        got = {"cash": list(_cash(res)), "reject_reason": rej["reason"]}
        exp = {"cash": [102_500, 0]}
    _record(
        {
            "round": "AG509",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"mode": mode},
            "clock": {},
            "currency": "minor_units_int",
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("guard", ["wrong_direction", "same_side_exceeds_position"])
def test_ag509_h3_guard_hedge_rejects(request, guard: str):
    if guard == "wrong_direction":
        with pytest.raises(ValueError, match=r"(?i)hedge.*(direction|side)|side.*(direction|reduce)") as exc:
            run_hedge(
                hedge_case(
                    commands=(_command(LONG_CLOSE, 13, 0, 1, 2, 104, reduce_only=True),),
                    sides=((LONG_CLOSE, "long"),),
                )
            )
        got = {"error": str(exc.value)}
        exp = {"error_type": "ValueError"}
    else:
        other = 105
        res = run_hedge(
            hedge_case(
                commands=(
                    _command(LONG_CLOSE, 13, 0, -1, 6, 104, reduce_only=True),
                    _command(other, 14, 0, -1, 5, 104, reduce_only=True),
                ),
                quotes=(_quote(3, 15, -1, 20, 104),),
                sides=((LONG_CLOSE, "long"), (other, "long")),
            )
        )
        rej, = [r for r in reports(res) if r["order_id"] == other and r["report_kind"] == 2]
        assert rej["reason"] == "pending reduce-only completion requires path-dependent sizing"
        got = {"order_id": other, "reason": rej["reason"]}
        exp = {"reason": "pending reduce-only completion requires path-dependent sizing"}
    _record(
        {
            "round": "AG509",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": got,
            "exp": exp,
        }
    )
