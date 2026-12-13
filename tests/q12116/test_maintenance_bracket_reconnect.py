"""A forced IOC supersedes an already triggered resting profit order."""

from dataclasses import replace

import pytest

from . import test_oma_bar1m_active_maintenance as risk


@pytest.mark.parametrize("feedback", risk.FEEDBACK_POLICIES)
@pytest.mark.parametrize(
    "depth,capital", ((1, 300), (2, 300), (8, 300), (9, 300), (10, 350))
)
@pytest.mark.parametrize("cut", (risk.C3 - 1, risk.C3, risk.RECEIPT - 1, risk.RECEIPT))
@pytest.mark.parametrize("high", ("124", "130"))
def test_recovery_across_cancel_and_partial_or_full_ioc(
    feedback, depth, capital, cut, high
):
    request = risk.active_request()
    request = replace(
        request,
        financial=replace(
            request.financial, opening_balances=((0, 1, (capital, *risk.ZERO[1:])),)
        ),
    )
    # Mark 65, FX 2, entry and exit each cost 2. The IOC at 66
    # must fund realized loss and may not increase the MM shortfall.
    cash_after = capital - 4 - 34 * depth
    before = 13 - 2 * (capital - 2 - 350)
    after = 1.3 * (10 - depth) - 2 * (cash_after - 35 * (10 - depth))
    rejection = None
    if after > before:
        rejection = "order risk worsens maintenance deficit"
    elif cash_after < 0:
        rejection = "INSUFFICIENT_NATIVE_CURRENCY"
    closed = 0 if rejection else depth
    inputs = risk.maintenance_inputs(depth=depth, future_high=high)
    prepared = risk.prepare_bar1m_close(request, inputs, feedback_policy=feedback)
    actor = risk.RiskActor()
    with risk.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(actor)
        assert len(risk.fills(warm.result())) == (
            1 + bool(closed) if cut >= risk.C3 else 0
        )
        assert bool(actor.fill_views) == (cut >= risk.RECEIPT)
        checkpoint = warm.checkpoint(
            caller_schema=risk.CALLER, caller_state=actor.caller()
        )
        warm.append(risk.END, expected_generation=0)
        warm.drain(actor)
        result = warm.result(finalize=True)
        expected = risk.facts(result)
        assert [
            (f["order_id"], f["fill_delta_lots"], f["fill_price_ticks"])
            for f in risk.fills(result)
        ] == (
            [(risk.ENTRY, 10, 100)] + ([(risk.REDUCTION, closed, 66)] if closed else [])
        )
        (cancel,) = [
            r
            for r in risk.reports(result)
            if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"
        ]
        assert cancel["terminal_unfilled_count"] == 4
        entry = risk.fills(result)[0]
        if rejection:
            (liquidation,) = [
                r
                for r in risk.reports(result)
                if r["order_id"] == risk.REDUCTION and r["reason"] == rejection
            ]
        else:
            liquidation = risk.fills(result)[1]
        assert entry["report_id"] < cancel["report_id"] < liquidation["report_id"]
        assert all(
            risk._clock(x) == (risk.C3, risk.C3, risk.RECEIPT)
            for x in (entry, cancel, liquidation)
        )
        (cash,) = [
            r
            for r in risk._rows(result, "account.terminal_balances")
            if r["currency"] == 1
        ]
        assert (cash["available"], cash["reserved"]) == (
            cash_after if closed else capital - 2,
            0,
        )
        assert (
            sum(p["lots"] for p in risk._rows(result, "account.terminal_positions"))
            == 10 - closed
        )
        assert [f["count"] for f in risk._rows(result, "account.fees")] == (
            [2, 2] if closed else [2]
        )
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
        assert risk.facts(cold.result(finalize=True)) == expected
        assert restored.caller() == actor.caller()
