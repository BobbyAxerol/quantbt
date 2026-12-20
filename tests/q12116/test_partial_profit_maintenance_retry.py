"""A partial take profit changes both the deficit and the next IOC's authority."""

from dataclasses import replace

import pytest

from . import test_oma_bar1m_active_maintenance as risk


def _setup(depth, offset, mark):
    req = risk.active_request()
    f = req.financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (task,) = alg.tasks
    (tp,) = task.policy.take_profits
    tp = replace(tp, limit=risk.LevelSpecV1("distance_ticks", 8))
    task = replace(task, policy=replace(task.policy, take_profits=(tp,)))
    b = replace(b, algorithm_bundle=replace(alg, tasks=(task,)))
    req = replace(req, financial=replace(f, order_bundle=b))
    source = risk.repeated_inputs(minute_offset=offset, depth=2)
    active = source.active_maintenance
    one, two = active.executable_quotes
    one = replace(one, event=replace(one.event, lots=depth))
    active = replace(
        active,
        executable_quotes=(one, two),
        point_risk=risk.risk_points(first_mark="61", future_mark=str(mark)),
    )
    bars = [r.to_dict() for r in source.execution_minutes.rows]
    bars[0]["payload"]["volume"] = "12"
    bars[1]["payload"]["high"] = "110"
    return req, replace(
        source,
        active_maintenance=active,
        execution_minutes=risk.derivative_bundle("tp-retry", (bars,)),
    )


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize("depth", [1, 2])
@pytest.mark.parametrize("offset", [0, 1])
@pytest.mark.parametrize("mark", [61, 62])
@pytest.mark.parametrize("cut", [risk.C3 - 1, risk.C3, risk.RECEIPT - 1, risk.RECEIPT])
def test_recheck_after_tp_and_first_liquidation(feedback, depth, offset, mark, cut):
    request, inputs = _setup(depth, offset, mark)
    prepared = risk.prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        assert bool(actor.fill_views) == (cut >= risk.RECEIPT)
        checkpoint = warm.checkpoint(
            caller_schema=risk.CALLER, caller_state=actor.caller()
        )
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        # Cash in native quote, margin in report cents at FX 2.
        # 10 @100, TP 2 @108, fee 2 per fill leaves cash 312.
        cash = 312 - 34 * depth - 2
        lots = 8 - depth
        reference = mark if offset else 61
        retry = 200 * (cash + lots * (reference - 100)) < 2 * lots * reference
        expected = [
            (risk.ENTRY, 10, 100, risk.C3),
            (101, 2, 108, risk.C3),
            (risk.REDUCTION, depth, 66, risk.C3),
        ]
        if retry:
            expected.append((risk.RETRY, 2, 67, risk.C3 + offset * risk.MINUTE))
            cash -= 68
            lots -= 2
        got = [
            (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"], risk._clock(r))
            for r in risk.fills(result)
        ]
        assert got == [(oid, n, p, (t, t, t + 20)) for oid, n, p, t in expected]
        (cancel,) = [
            r
            for r in risk.reports(result)
            if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"
        ]
        assert cancel["terminal_unfilled_count"] == 2
        assert (
            risk.fills(result)[1]["report_id"]
            < cancel["report_id"]
            < risk.fills(result)[2]["report_id"]
        )
        assert [r["count"] for r in risk._rows(result, "account.fees")] == [2] * len(
            expected
        )
        (wallet,) = [
            r
            for r in risk._rows(result, "account.terminal_balances")
            if r["currency"] == 1
        ]
        assert (wallet["available"], wallet["reserved"]) == (cash, 0)
        (position,) = risk._rows(result, "account.terminal_positions")
        assert (position["lots"], position["realized_native_count"]) == (
            lots,
            16 - 34 * depth - 66 * retry,
        )
        nav = 2 * (cash + lots * (mark - 100))
        mm = 2 * lots * mark / 100
        assert risk.actual_health(result) == pytest.approx((nav, mm, max(0, mm - nav)))
        assert actor.fill_views[-1][:3] == [expected[-1][3] + 20, lots, cash]
        facts = risk.facts(result)
    packet = risk.Bar1MCloseCheckpointV1.from_manifest(
        checkpoint.manifest(), checkpoint.packet
    )
    cold, caller = risk.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=risk.CALLER
    )
    with cold:
        restored = risk.RiskActor.restore(caller)
        cold.append(risk.END, expected_generation=0)
        cold.drain(restored)
        assert risk.facts(cold.result(finalize=True)) == facts
        assert restored.caller() == actor.caller()
