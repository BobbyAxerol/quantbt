"""Two physical accounts, one FX clock and a mark-only joint shock."""

import json
from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.core.financial_hedge import BAR_JOINT_CAPABILITY
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import MarginParameters, RiskScenario
from tests.q12116.test_hedge_bar1m_pool_roster import (
    FEEDBACK_POLICIES,
    PoolActor,
    _rows,
    endpoint,
    fills,
    pool_case,
    prepare_bar1m_close,
)
from tests.risk_q12107.test_joint_portfolio_margin import pooled

from .test_hedge_bar1m_pool_roster import C3, END, LATER, MINUTE, _clock, facts, reports


def case(shock=90, target=0, future="65"):
    root, market = pool_case(target=target, future_mark=future)
    raw = root.financial
    book = raw.order_bundle

    def stress(r):
        px = replace(r.frame.marks[0], value=float(shock))
        s = RiskScenario(
            1, replace(r.frame, marks=(px,)), tuple(1.0 for x in r.frame.fx)
        )
        return replace(
            r,
            profiles=tuple(
                replace(
                    pooled(replace(p, margin=MarginParameters(0.12, 0.1))), pool_id=71
                )
                for p in r.profiles
            ),
            scenarios=(s,),
        )

    return FinancialExecutionRequestV1(
        financial=replace(
            raw,
            order_bundle=replace(book, initial_risk=stress(book.initial_risk)),
            risk_request=stress(raw.risk_request),
        )
    ), market


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("future", ["65", "100"])
def test_stress_uses_cursor_fx_before_partial_ioc_and_after_restore(feedback, future):
    r, m = case(40, future=future)
    prepared = prepare_bar1m_close(r, m, feedback_policy=feedback)
    assert BAR_JOINT_CAPABILITY in prepared.request.handshake.required_capabilities
    assert (
        dict(prepared.provenance)["native_joint_hedge_margin"] == BAR_JOINT_CAPABILITY
    )
    actor = PoolActor()
    out = endpoint().simulate(
        financial_request=r, market_inputs=m, strategy=actor, feedback_policy=feedback
    )
    (pool,) = out.native.risk_summary()["actual"]["margin_pools"]
    close = [s for s in fills(out) if s["order_id"] == LATER]
    assert not any("unsupported" in (s["reason"] or "") for s in reports(out))
    # 85 and 24 start. Flat fee of two per physical fill in quote.
    # Actual long and short fills at 100/110, second trader long at 100.
    lots = 10
    quote = 85 - 2 * 2 + 24 - 2
    if future == "65":
        (trade,) = close
        assert (trade["fill_delta_lots"], trade["fill_price_ticks"]) == (2, 83)
        assert _clock(trade) == (C3 + MINUTE, C3 + MINUTE, C3 + MINUTE + 20)
        lots -= 2
        quote += 2 * (83 - 100) - 2
    else:
        assert not close
    assert (
        sum(row["available"] for row in _rows(out, "account.terminal_balances"))
        == quote
    )

    def nav(mark):
        return 2 * (quote + (lots + 1) * (mark - 100) + 6 * (110 - mark))

    assert pool["nav"] == nav(int(future))
    assert pool["scenarios"][0]["nav"] == nav(40)
    assert pool["maintenance_margin"] == pytest.approx(
        0.1 * (nav(int(future)) - nav(40))
    )
    prefix = PoolActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as runner:
        runner.drain(prefix)
        packet = runner.checkpoint(
            caller_schema="joint", caller_state=json.dumps(prefix.views).encode()
        )
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema="joint"
    )
    with cold:
        observed = PoolActor(json.loads(state))
        cold.append(END, expected_generation=0)
        cold.drain(observed)
        recovered = cold.result(finalize=True)
    assert facts(recovered) == facts(out)
    assert recovered.native.risk_summary() == out.native.risk_summary()
    assert observed.views == actor.views


def test_pool_and_fx_are_not_user_relabelable():
    r, m = case(40)
    with pytest.raises(ValueError, match="pool"):
        prepare_bar1m_close(
            r,
            replace(m, cross_margin_pool_id=700),
            feedback_policy=FEEDBACK_POLICIES[0],
        )
    risk = r.financial.risk_request
    (s,) = risk.scenarios
    claim = replace(
        s, frame=replace(s.frame, fx=(s.frame.fx[0], replace(s.frame.fx[1], value=7.0)))
    )
    with pytest.raises(ValueError, match="committed FX"):
        FinancialExecutionRequestV1(
            financial=replace(
                r.financial, risk_request=replace(risk, scenarios=(claim,))
            )
        )


def test_stressed_admission_changes_the_actual_order_set():
    def ids(shock):
        r, m = case(shock)
        out = endpoint().simulate(
            financial_request=r,
            market_inputs=m,
            strategy=PoolActor(),
            feedback_policy=FEEDBACK_POLICIES[0],
        )
        return [
            (f["order_id"], f["fill_delta_lots"])
            for f in fills(out)
            if _clock(f)[0] == C3
        ]

    assert ids(40) == [(29, 1), (100, 10), (31, 6)]
    assert ids(1) == [(29, 1), (31, 6)]


def test_haircut_rejection_precedes_protection_cancellation():
    r, _ = case(40)
    b = r.financial.order_bundle
    risk = b.initial_risk
    a, z = risk.profiles
    c, *rest = a.collateral
    haircut = replace(c, tiers=(replace(c.tiers[0], factor=0.5),))
    profiles = (replace(a, collateral=(haircut, *rest)), z)
    with pytest.raises(ValueError, match="linear unit collateral"):
        FinancialExecutionRequestV1(
            financial=replace(
                r.financial,
                order_bundle=replace(b, initial_risk=replace(risk, profiles=profiles)),
                risk_request=replace(r.financial.risk_request, profiles=profiles),
            )
        )
