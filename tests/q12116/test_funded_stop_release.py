"""Funding receipt timing cannot replay a debit or revive an expired stop."""

from dataclasses import replace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import (
    AlgorithmBracket,
    ExecutionAlgorithmBundle,
    ProfitTarget,
    balances,
    commands,
    observation,
    reports,
    scheduled,
    task,
    template,
)
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import (
    NativeFinancialStreamSessionV2,
    _advance,
    restart,
)
from tests.q12116.test_protection_book_recovery import trades
from tests.test_mac_p09_native_reference import request


def _case(expiry, cancel=None, cut=30):
    raw = request(cut, exit_price=94)
    f = raw.financial
    b = f.order_bundle
    spec = task(
        AlgorithmBracket(
            activation="incremental",
            oco="fill",
            source="last",
            stop_ticks=95,
            stop_limit_ticks=94,
            stop_expires_at=expiry,
            take_profits=(ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=3),),
        ),
        maximum_actions=6,
        place=template(demand_count=3),
        locus="native",
    )
    alg = ExecutionAlgorithmBundle(
        tasks=(spec,), observations=(observation(1, 10, 92),)
    )
    cmds = (
        (
            scheduled(
                OrderExecutionCommand(command_id=70, order_id=101, action="cancel"),
                cancel,
            ),
        )
        if cancel and cancel <= cut
        else ()
    )
    return FinancialExecutionRequestV1(
        financial=replace(
            f, order_bundle=replace(b, algorithm_bundle=alg, scheduled_commands=cmds)
        )
    )


def _operations(result):
    return result.financial_audit_page("account.operations", 0)["rows"]


def _links(result):
    # Session-local matching event IDs start at 2**57. Compare the
    # one-shot link graph by first occurrence, retaining root IDs, source
    # IDs, external causes, operation IDs, row order and all amounts.
    ids = {}
    rows = []
    for op in _operations(result):
        row = dict(op)
        for name in ("causation_id", "correlation_id"):
            n = row[name]
            if n is not None and 2**57 <= n < 2**58:
                row[name] = ("match", ids.setdefault(n, len(ids)))
        rows.append(row)
    return rows


def _verify(prefix, full):
    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        session.append(full, expected_generation=0)
        _advance(session)
        warm = session.result(finalize=True)
    cold = restart(prefix, full)
    assert _operations(warm) == _operations(cold)
    once = _simulate(full)
    assert _links(once) == _links(cold)
    for other in (warm, once):
        assert reports(cold) == reports(other)
        assert balances(cold) == balances(other)
        assert cold.nav == other.nav
        for page in (
            "account.cash_postings",
            "account.position_postings",
            "account.fees",
        ):
            assert (
                cold.financial_audit_page(page, 0)["rows"]
                == other.financial_audit_page(page, 0)["rows"]
            )
    return cold


@pytest.mark.parametrize("cut", [12, 13, 15, 16, 17])
@pytest.mark.parametrize(
    "expiry,cancel", [(21, None), (22, None), (23, None), (29, 19), (29, 20), (29, 21)]
)
def test_live_stop_during_funding_disconnect(cut, expiry, cancel):
    # Funding fixed at t9, stop armed t10, bill t11, receipt t16.
    result = _verify(_case(expiry, cancel, cut), _case(expiry, cancel))
    sold = expiry > 22
    assert trades(result) == [(7, 10, 3, 100)] + ([(22, 25, 3, 94)] if sold else [])
    ops = result.financial_audit_page("account.operations", 0)["rows"]
    assert [
        (r["economic_at"], r["currency"], r["count"])
        for r in ops
        if r.get("channel") == "Funding"
    ] == [(11, 0, -3)]
    cash = 1000 - 2 - 3 - (18 + 2 if sold else 0)
    assert balances(result)[0, 0][:2] == (cash, 0)
    assert result.nav == cash
    assert result.native.position_lots.tolist() == [0 if sold else 3]
    exits = [r for r in commands(result) if r["reduce_only"]]
    assert exits[0]["requested_at"] == 10
    assert all(r["expires_at"] == expiry for r in exits)
    if not sold:
        assert [r["reason"] for r in reports(result) if r["reason"]] == [
            "GTD_EXPIRED"
        ] + ["EXPIRED_ON_ARRIVAL"] * (len(exits) - 1)
        assert 1 <= len(exits) <= 5
    else:
        # Canceling a child does not cancel the parent mandate.
        reissued = cancel is not None and cancel + 2 <= 22
        assert [(r["order_id"], r["requested_at"]) for r in exits] == [(101, 10)] + (
            [(102, cancel + 2)] if reissued else []
        )
        assert [r["order_id"] for r in reports(result) if r["fill_delta_lots"]] == [
            100,
            102 if reissued else 101,
        ]
