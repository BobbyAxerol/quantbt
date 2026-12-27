"""Internal principal transfers must not conceal terminal owner returns."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio._capital import CapitalIntent
from quantbt.core.carry import CarryBundle
from tests.test_mac_p11_joint import (
    DYNAMIC_CLOCKS,
    FundingAlpha,
    RecallPolicy,
    _inputs,
    _qualified_request,
    dynamic_request,
)


class LateRecall(RecallPolicy):
    def on_capital_frontier(self, context):
        if context.received_at == 15:
            return None
        if context.received_at == 17 and "late" not in self.issued:
            self.issued.append("late")
            return (CapitalIntent("late", "reallocate", "a", 31, allow_partial=True, target_alpha="b"),)
        return super().on_capital_frontier(context)


@pytest.mark.parametrize("at", [15, 17])
@pytest.mark.parametrize("debit", [76, 77, 78, 79, 107, 108, 109])
def test_owner_units_at_funding_redemption_boundary(at, debit):
    # A holds four contracts at 100. Funding posts at 11, receipt is at 16.
    base = dynamic_request().financial
    fixing, payment = base.carry_bundle.events
    payment = replace(payment, rate=str(Decimal(debit) / 400))
    request = _qualified_request(replace(base, carry_bundle=CarryBundle((fixing, payment))))
    spec, registry, market = _inputs(
        request, DYNAMIC_CLOCKS, lambda _: FundingAlpha(0), lambda _: FundingAlpha(1),
        lambda _: LateRecall() if at == 17 else RecallPolicy(),
    )
    result = QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec).backtest()
    assert [row.received_at for row in result.claim_boundaries] == [2, at]
    assert dict(result.capital.claims) == {"a": 80, "b": 30}
    assert result.capital.treasury == 890
    assert result.alpha("a").funding_count == -debit
    assert result.alpha("a").fee_count == 4
    assert result.alpha("b").fee_count == 2
    assert result.native_result.nav == 1000 - debit - 6
    assert result.signed_attribution_residual == 0
    assert result.alpha_returns["b"].total_return == pytest.approx(-2 / 30)
    # The return boundary uses posted PnL, even if the receipt is still pending.
    pre = 110 - 2 - debit
    post = pre - 30
    owner = result.alpha_returns["a"]
    if post > 0:
        assert owner.status == "VALID"
        expected = Fraction(pre, 110) * Fraction(post - 2, post) - 1
        assert owner.total_return == pytest.approx(float(expected), abs=1e-12)
    elif pre <= 0:
        assert owner.status == "NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT"
    elif post == 0:
        assert owner.status == "FULL_REDEMPTION_SCOPE_END_REQUIRED"
    else:
        assert owner.status == "INVALID_REDEMPTION_CAPITAL"


@pytest.mark.parametrize("debit", [-4, 4, 77])
@pytest.mark.parametrize(
    "available,lag,late_source",
    [(t, lag, False) for t in (14, 15, 16, 20, 29, 30) for lag in (0, 2, 4)]
    + [(t, 3, True) for t in (14, 15, 16, 30)],
)
def test_transfer_clock(available, lag, late_source, debit):
    # Entitlement on four contracts, transfer of 30 at t15, exit at t29.
    # A delayed bill can arrive after the paying position has closed.
    base = dynamic_request().financial
    fixing, payment = base.carry_bundle.events
    payment = replace(
        payment,
        economic_at=11 if late_source else available,
        available_at=available,
        received_at=available + lag,
        rate=str(Decimal(debit) / 400),
    )
    request = _qualified_request(replace(base, carry_bundle=CarryBundle((fixing, payment))))
    spec, registry, market = _inputs(
        request, DYNAMIC_CLOCKS, lambda _: FundingAlpha(0), lambda _: FundingAlpha(1),
        lambda _: RecallPolicy(),
    )
    endpoint = QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)
    result = endpoint.backtest()
    assert result.native_result.nav == 994 - debit
    assert result.alpha("a").funding_count == -debit
    assert result.alpha("b").funding_count == 0
    assert result.signed_attribution_residual == 0
    assert [b.received_at for b in result.claim_boundaries] == [2, 15]
    assert dict(result.capital.claims) == {"a": 80, "b": 30}
    # Only a bill posted by the capital decision enters the first segment.
    # Entry and exit each cost A two units. B pays two more.
    pre = 108 - (debit if available <= 15 else 0)
    expected = Fraction(pre, 110) * Fraction(76 - debit, pre - 30) - 1
    assert result.alpha_returns["a"].total_return == pytest.approx(float(expected), abs=1e-12, rel=0)
    assert result.alpha_returns["b"].total_return == pytest.approx(-2 / 30, abs=1e-12, rel=0)

    if not late_source:
        return
    runner = endpoint.begin()
    try:
        for cut in (13, 15, 25):
            while (frontier := runner.advance()) is not None and frontier.received_at < cut:
                pass
            assert frontier is not None and frontier.received_at == cut
            packet = runner.checkpoint()
            runner.close()
            runner = endpoint.begin(checkpoint=packet)
        while runner.advance() is not None:
            pass
        restored = runner.finish()
    finally:
        runner.close()
    assert restored.alpha_returns == result.alpha_returns
    assert restored.capital_decisions == result.capital_decisions
    assert restored.claim_boundaries == result.claim_boundaries
    assert restored.native_result.nav == result.native_result.nav
    for section in ("carry.funding_payments", "account.fees", "account.position_postings"):
        assert restored.native_result.financial_audit_page(section, 0)["rows"] == (
            result.native_result.financial_audit_page(section, 0)["rows"]
        )
