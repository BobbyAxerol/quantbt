"""AG306 independent audit: Chase cancel authority with unbound cancel arriving
AFTER child amend ACK, partial fill on child #100, and BBO reversal across
generation/fees/remaining reserve, plus manual reused-ID collision guard.

Hypotheses:
  - H1a [ENGINE] (new, 16 cases): s in (1, -1), mode in (incremental, cumulative),
    locus in (native, client), bbo_reverse in (False, True).
    Unbound cancel cmd=30 submitted at t=1 with delay=10 arrives at t=11 (after
    amend ACK at t=9 and partial fill at t=10). Child #100 must NOT be touched;
    optional BBO reversal at t=11 leaves reserve intact until generation release.
    Cold restore at cut=11 verifies identical tape, fees, wallet, NAV, counts.
  - H1b [GUARD] (new, 2 cases): s in (1, -1). Manual place reusing order_id=100
    after child #100 terminates is rejected cleanly without mutating fills/cash.
  - H2 [ENGINE] (regression, 4 cases): competing cancel releases exactly once.
  - H3 [GUARD] (new, 2 cases): external cancel claiming algorithm command range
    raises ValueError.

Seed: 20261306.
Route: native Q121 AlgorithmChase (WT=True helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports, run
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_algorithm_feedback_budget import counts, replay, restart
from tests.q12116.test_chase_cancel_authority import check_ledger, race, schedule
from tests.q12116.test_chase_reopen_priority import opening, session, snap, trade
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261306


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("tape", "fees", "wallet_quote", "wallet_base", "nav", "reject_reason", "release"):
        if got[k] != exp[k]:
            return k
    return None


def _replay_end(raw, cut: int, end: int):
    full = _audited(raw, end)
    batch = _simulate(full)
    with NativeFinancialStreamSessionV2(full) as stream:
        _advance(stream)
        warm = stream.result(finalize=True)
    cold = restart(_audited(raw, cut), full)
    assert reports(cold) == reports(warm) == reports(batch)
    assert orders(cold) == orders(warm)
    return warm, cold, batch


def _race_bbo(s: int, *, mode: str, locus: str, bbo_reverse: bool, extra_reuse: bool = False):
    delay = 10
    release = 12 if locus == "native" else 12 + delay
    fill3_at = 20 if locus == "native" else 25
    events = [
        *opening(s),
        snap(3, 5, s, [(0, 1), (-1, 1)]),
        trade(4, 10, s, 0, 2, epoch=1),
    ]
    if bbo_reverse:
        events.append(snap(5, 11, s, [(-1, 1), (-2, 1)], epoch=1))
        events.append(trade(6, fill3_at, s, 0, 6, epoch=1))
    else:
        events.append(trade(5, fill3_at, s, 0, 6, epoch=1))
    arrivals = (release - 1, release, release + 1)
    cmds = [place(30, 1, action="cancel", order_id=100)]
    for i, t in enumerate(arrivals):
        cmds.append(place(40 + i, t, lots=3, price=100, side=s, post_only=True))
    if extra_reuse:
        cmds.append(place(100, release + 1, lots=1, price=100, side=s, post_only=True))
    raw = session(s, tuple(events), cmds, latency=2, cancel_latency=delay, ack=None, mode=mode)
    b = raw.order_bundle
    alg = b.algorithm_bundle
    spec = replace(alg.tasks[0], locus=locus)
    money = ((0, 0, (504, 0, 0, 0, 0, 0, 0)), (0, 1, (5, 0, 0, 0, 0, 0, 0)))
    return (
        replace(
            raw,
            opening_balances=money,
            order_bundle=replace(b, algorithm_bundle=replace(alg, tasks=(spec,))),
        ),
        release,
        fill3_at,
    )


def _check_bbo_ledger(out, s: int, release: int, fill3_at: int, cut: int, *, bbo_reverse: bool = False):
    tape = [(100, 100 - s, 1)]
    if cut >= 10:
        tape.append((100, 100, 1))
    n = len(tape)
    # After BBO reverses away from 100 at t=11 without restoring level 100,
    # order 41 stays resting at 100 rather than filling against a missing level.
    if cut >= fill3_at and not bbo_reverse:
        tape.append((41, 100, 3))
    assert fills(out) == tape
    assert list(out.native.order_execution.report_fee_counts) == [1] * len(tape)
    quote = 504 - s * sum(px * q for _, px, q in tape) - len(tape)
    base = 5 + s * sum(q for _, _, q in tape)
    leaves = 5 - n if cut < release else 3 if (cut < fill3_at or bbo_reverse) else 0
    limit = 100 - s if cut < 9 else 100
    held_quote = (limit + 1) * leaves if s == 1 else 0
    held_base = leaves if s == -1 else 0
    wallet = balances(out)
    assert wallet[0, 0][:2] == (quote - held_quote, held_quote)
    assert wallet[0, 1][:2] == (base - held_base, held_base)
    assert out.nav == quote + 100 * base
    return {
        "tape": [list(x) for x in tape],
        "fees": [1] * len(tape),
        "wallet_quote": list(wallet[0, 0][:2]),
        "wallet_base": list(wallet[0, 1][:2]),
        "nav": int(out.nav),
    }


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("mode", ["incremental", "cumulative"])
@pytest.mark.parametrize("locus", ["native", "client"])
@pytest.mark.parametrize("bbo_reverse", [False, True])
def test_ag306_h1a_unbound_cancel_after_ack_partial_and_bbo_reversal(
    request, s: int, mode: str, locus: str, bbo_reverse: bool
):
    raw, release, fill3_at = _race_bbo(s, mode=mode, locus=locus, bbo_reverse=bbo_reverse)
    cut = 11
    end_cut = fill3_at + 2
    # Check live prefix at cut=11 (right when old cancel rejects and BBO may reverse)
    with NativeFinancialStreamSessionV2(_audited(raw, cut)) as stream:
        _advance(stream)
        prefix = stream.result(finalize=False)
        _check_bbo_ledger(prefix, s, release, fill3_at, cut)
        child = next(row for row in orders(prefix) if row["order_id"] == 100)
        assert child["working"] == 3

    exp_tape = [[100, 100 - s, 1], [100, 100, 1]]
    if not bbo_reverse:
        exp_tape.append([41, 100, 3])
    exp_quote = 504 - s * sum(px * q for _, px, q in exp_tape) - len(exp_tape)
    exp_base = 5 + s * sum(q for _, _, q in exp_tape)
    rem_lots = 3 if bbo_reverse else 0
    held_q = 101 * rem_lots if s == 1 else 0
    held_b = rem_lots if s == -1 else 0
    exp = {
        "tape": exp_tape,
        "fees": [1] * len(exp_tape),
        "wallet_quote": [exp_quote - held_q, held_q],
        "wallet_base": [exp_base - held_b, held_b],
        "nav": exp_quote + 100 * exp_base,
        "reject_reason": "UNKNOWN_ORDER",
        "release": release,
    }
    got = None
    for out in _replay_end(raw, cut, end_cut):
        snap_led = _check_bbo_ledger(out, s, release, fill3_at, end_cut, bbo_reverse=bbo_reverse)
        assert counts(out, "actual") == counts(out, "known") == (2, 0, 0, 0, 3)
        history = reports(out)
        (reject,) = [r for r in history if r["command_id"] == 30]
        assert (
            reject["reason"],
            reject["task_id"],
            reject["revision_id"],
            reject["accepted_count"],
            reject["available_at"],
        ) == ("UNKNOWN_ORDER", None, 0, 0, 11)
        assert [
            (r["command_id"], r["available_at"])
            for r in history
            if r["report_kind"] == 7
        ] == [(1002, release)]
        assert [
            (r["command_id"], r["available_at"], r["reason"])
            for r in history
            if r["order_id"] in (40, 41, 42) and r["report_kind"] != 3
        ] == [
            (40, release - 1, "INSUFFICIENT_NATIVE_CURRENCY"),
            (41, release, None),
            (42, release + 1, "INSUFFICIENT_NATIVE_CURRENCY"),
        ]
        got = {**snap_led, "reject_reason": reject["reason"], "release": release}
        assert _first_diff(got, exp) is None

    # Single-field mutation check
    bad = deepcopy(got)
    bad["release"] = release + 1
    assert _first_diff(bad, exp) == "release"

    _record(
        {
            "round": "AG306",
            "test_id": request.node.nodeid,
            "hypothesis": "H1a",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"s": s, "mode": mode, "locus": locus, "bbo_reverse": bbo_reverse},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("s", [1, -1])
def test_ag306_h1b_manual_place_reusing_terminal_child_order_id_rejected(request, s: int):
    with pytest.raises(ValueError, match="overlaps algorithm child range"):
        raw, _, _ = _race_bbo(
            s,
            mode="incremental",
            locus="native",
            bbo_reverse=False,
            extra_reuse=True,
        )
        run(raw)
    _record(
        {
            "round": "AG306",
            "test_id": request.node.nodeid,
            "hypothesis": "H1b",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"s": s},
            "expected": "ValueError",
        }
    )


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize("at", [9, 13])
def test_ag306_h2_reg_competing_cancel_releases_once(request, s: int, at: int):
    release, winner = schedule(at, None)
    raw = race(s, at, ack=None, qty=2, mode="incremental", arrivals=(release - 1, release, release + 1))
    for out in replay(raw, release):
        check_ledger(out, s, 2, release, 21)
        history = reports(out)
        assert [
            (r["command_id"], r["available_at"], r["terminal_unfilled_count"])
            for r in history
            if r["report_kind"] == 7
        ] == [(winner, release, 3)]
    _record(
        {
            "round": "AG306",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"s": s, "at": at, "winner": winner, "release": release},
        }
    )


@pytest.mark.parametrize("owner", [1000, 1002])
def test_ag306_h3_external_cancel_cannot_claim_algorithm_command(request, owner: int):
    with pytest.raises(ValueError, match="overlaps algorithm command range"):
        run(race(1, 11, owner=owner))
    _record(
        {
            "round": "AG306",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"owner": owner},
            "expected": "ValueError",
        }
    )
