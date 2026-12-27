"""Caller membership changes do not retire venue orders or release capital by themselves."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.order_execution import OrderExecutionCommand
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_ag_funding_cutoff import _run_fill_replay
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.test_mac_p09_native_reference import _limit, request
from tools.q121_runtime import carry167_packed_archive as packed


class _Member:
    def __init__(self, events, cancel):
        self.changes = iter(events)
        self.change = next(self.changes)
        self.cancel = cancel
        self.seen = []

    def on_order_event(self, ctx):
        t = int(ctx.received_at)
        if self.change and self.change[0] <= t:
            _, member, identifier = self.change
            self.seen.append((t, member, ctx.known_position_count(0, 0)))
            if member:
                first = identifier == 10
                ctx.submit(
                    _limit(
                        identifier,
                        side=1,
                        lots=5 if first else 1,
                        price=100 if first else 99,
                    )
                )
            elif self.cancel:
                ctx.submit(
                    OrderExecutionCommand(command_id=11, order_id=10, action="cancel")
                )
            self.change = next(self.changes, None)


def _simulate(exit_at, cancel, next_price):
    env = request()
    f = env.financial
    b = f.order_bundle
    first, second = b.opportunities
    b = replace(
        b,
        opportunities=(
            replace(first, lots=2),
            replace(
                second,
                side=1,
                economic_at=14,
                available_at=14,
                received_at=14,
                price_ticks=100,
            ),
            replace(
                first,
                event_id=3,
                source_id=103,
                liquidity_id=3,
                economic_at=19,
                available_at=19,
                received_at=19,
                price_ticks=next_price,
                lots=1,
            ),
        ),
        decision_times=(2, 10, 11, 12, 13, 14, 15, 20, 30),
    )
    actor = _Member(
        [(2, True, 10), (exit_at, False, 11), (exit_at + 1, True, 12)], cancel
    )
    out = QuantBTEndpoint.event_driven(
        input_mode="strategy",
        profile="audit",
        backend="rust",
        accounting_backend="native_currency_v1",
    ).simulate(
        financial_request=replace(env, financial=replace(f, order_bundle=b)),
        strategy=actor,
    )
    return out, actor


def _replay(trades):
    f = request().financial
    ops = tuple(
        FinancialOperation(
            80 + i,
            80 + i,
            "position_fill",
            (0, 0, q),
            at,
            at,
            price=str(px),
            fees=((0, 2, 901 + i),),
        )
        for i, (at, q, px) in enumerate(trades)
    )
    return _run_fill_replay(
        replace(f, operations=ops, order_bundle=None, risk_request=None)
    )


def _snapshot(native, rows):
    ops = rows("account.operations")
    trades = [
        (r["economic_at"], r["lots"], int(r["price"]))
        for r in ops
        if r["kind"] == "PositionFill"
    ]
    fees = [
        (ops[r["operation_row"]]["economic_at"], r["currency"], r["count"])
        for r in rows("account.fees")
    ]
    funding = [
        (r["economic_at"], r["currency"], r["count"])
        for r in ops
        if r.get("channel") == "Funding"
    ]
    return dict(
        trades=trades,
        fees=fees,
        funding=funding,
        wallet=native.balance_counts.tolist(),
        lots=native.position_lots.tolist(),
        nav=float(native.nav),
    )


def _reopen(out, path):
    wrapper = SimpleNamespace(native=out.native, metadata={}, observation_history=None)
    manifest = packed.write_output(
        path,
        wrapper,
        binding={"case": path.name},
        provenance={"kind": "actual_native", "fidelity": "audit"},
    )
    assert manifest["complete_output"]
    saved = packed.read_output(
        path, manifest_sha256=manifest["manifest_sha256"]
    ).result.native

    def rows(section):
        return [
            r for page in saved.financial_audit_page_v1[section] for r in page["rows"]
        ]

    return _snapshot(saved, rows)


@pytest.mark.parametrize("exit_at", [10, 12, 13])
@pytest.mark.parametrize("cancel", [True, False])
@pytest.mark.parametrize("next_price", [98, 99])
def test_reentry_before_cancel_ack(tmp_path, exit_at, cancel, next_price):
    live, actor = _simulate(exit_at, cancel, next_price)
    # A leaves and re-enters one tick later, before cancel becomes effective.
    # Cancel latency is two ticks. Cancel wins the tie at t14.
    assert actor.seen == [(2, True, 0), (exit_at, False, 2), (exit_at + 1, True, 2)]
    trades = [(7, 2, 100)]
    if not cancel or exit_at + 2 > 14:
        trades.append((14, 3, 100))
    trades.append((19, 1, next_price))
    ids = [10] * (len(trades) - 1) + [12]
    assert [r["order_id"] for r in reports(live) if r["report_kind"] == 3] == ids
    assert [r["economic_at"] for r in reports(live) if r["command_id"] == 11] == (
        [exit_at + 2] if cancel else []
    )
    # The fixing at t9 only covers the first two lots. Mark stays at 100.
    cash = 1000 - 2 * len(trades) - 2
    expected = dict(
        trades=trades,
        fees=[(at, 0, 2) for at, _, _ in trades],
        funding=[(11, 0, -2)],
        wallet=[cash, 0, 0, 0, 0, 0, 0],
        lots=[sum(q for _, q, _ in trades)],
        nav=cash + 100 - next_price,
    )
    for role, out in (("matching", live), ("replay", _replay(trades))):
        assert _snapshot(out.native, lambda key: _rows(out, key)) == expected
        saved = _reopen(out, tmp_path / role)
        assert saved == expected
        for key, field in (
            ("trades", 0),
            ("trades", 1),
            ("trades", 2),
            ("fees", 2),
            ("funding", 2),
        ):
            row = list(saved[key][0])
            row[field] += 1
            wrong = [tuple(row), *saved[key][1:]]
            with pytest.raises(AssertionError):
                assert dict(saved, **{key: wrong}) == expected
