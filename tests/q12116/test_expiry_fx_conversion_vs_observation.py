"""A recorded conversion fill and a nearby valuation fixing are different facts."""

from dataclasses import replace
from hashlib import sha256

import pytest

from . import test_physical_action_hedged_expiry as m


def inputs(horizon, cross, changed):
    req, plan = m._prefix(horizon, cross=cross)
    data = req.financial
    trades = tuple(
        replace(o, price="4") if o.operation_id == changed else o
        for o in data.operations
    )
    events = tuple(
        replace(e, reference="4") if e.event_id == changed else e
        for e in data.carry_bundle.events
    )
    if changed == 1007 and horizon >= 28:
        assert events[-1].event_id == 1006
        events += (
            replace(
                events[-1],
                event_id=1007,
                source_id=1007,
                economic_at=28,
                available_at=28,
                received_at=28,
                reference="9",
                revision=5,
            ),
        )
    return replace(
        req,
        financial=replace(
            data,
            operations=trades,
            carry_bundle=replace(data.carry_bundle, events=events),
        ),
    ), plan


def reconcile(result, changed):
    # Currency 1 starts at 100 worth 200 reporting units in each account.
    # Long receives 20 at expiry and pays 8 funding, short owes 5.
    proceeds = [112 * (4 if changed == 50 else 3), 95 * (4 if changed == 51 else 1)]
    cash = [1000 + q - 1 for q in proceeds]
    net = [q - 1200 for q in cash]
    rows = result.financial_audit_page("account.cash_postings", 0)["rows"]
    for account, units, when in [(0, 112, 23), (1, 95, 27)]:
        assert [
            (
                r["account"],
                r["economic_at"],
                r["currency"],
                r["before_count"],
                r["after_count"],
            )
            for r in rows
            if r["operation_id"] == 50 + account
        ] == [
            (account, when, 1, units, 0),
            (account, when, 0, 1000, cash[account] + 1),
            (account, when, 0, cash[account] + 1, cash[account]),
        ]
    wallet = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert [(r["account"], r["currency"], r["available"]) for r in wallet] == [
        (0, 0, cash[0]),
        (0, 1, 0),
        (1, 0, cash[1]),
        (1, 1, 0),
    ]
    page = result.closed_outcomes()["closed_action"]
    assert page["status"] == "available"
    actions = {row["action_id"]: row for row in page["source"]["actions"]}
    assert [
        (actions[k]["completion"]["terminal_at_ns"], actions[k]["reporting_net_count"])
        for k in ("alpha", "beta")
    ] == [(29, net[0]), (33, net[1])]
    metrics = {
        row["metric_id"].rsplit(".", 1)[-1]: row["value"] for row in page["metrics"]
    }
    assert (
        metrics["net_pnl"],
        metrics["allocated_fee"],
        metrics["allocated_funding_cost"],
    ) == (sum(net), 2, 18)
    return rows


@pytest.mark.parametrize(
    "changed,cross",
    [(50, False), (51, True), (1004, False), (1006, True), (1007, True)],
)
def test_expiry_conversion_and_fx_source_move_independently(changed, cross):
    final, plan = inputs(35, cross, changed)
    reconcile(m._run(final, plan).with_action_fx_basis(final), changed)


@pytest.mark.parametrize("changed,cross", [(50, False), (51, True)])
def test_expiry_reconnect_between_the_two_conversions(changed, cross):
    final, plan = inputs(35, cross, changed)
    expected = reconcile(m._run(final, plan).with_action_fx_basis(final), changed)
    # Checkpoint between executions. Only operation 51 belongs in the suffix.
    prefix, _ = inputs(25, cross, changed)
    with m.NativeFinancialStreamSessionV2(
        prefix, execution_source="recorded_reports", outcome_plan=plan
    ) as stream:
        m._advance(stream)
        packet = stream.checkpoint(
            caller_schema=m.CALLER_SCHEMA, caller_state=m.CALLER_BYTES
        )
    restored, caller = m.NativeFinancialStreamSessionV2.restore(
        prefix,
        packet,
        expected_sha256=sha256(packet).hexdigest(),
        caller_schema=m.CALLER_SCHEMA,
        execution_source="recorded_reports",
        outcome_plan=plan,
    )
    with restored:
        assert caller == m.CALLER_BYTES
        clock = m.FinancialInputClockV2(
            operation_id=51, source_id=51, source_sequence=0
        )
        restored.append(final, financial_clocks=(clock,), expected_generation=0)
        m._advance(restored)
        assert (
            restored.continuation_work()["physical_suffix"].original_nonzero_fills == 1
        )
        result = restored.result(finalize=True).with_action_fx_basis((prefix, final))
        assert reconcile(result, changed) == expected
