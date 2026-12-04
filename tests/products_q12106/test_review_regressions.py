"""Independent-review counterexamples; must reject before unqualified economics."""
from dataclasses import replace
import pytest

from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, run_financial_replay
from quantbt.core.product_lifecycle import ProductRiskRequest, ProductRiskScenario
from .test_public_product_runtime import event, fixing, profile, request


def test_linear_future_cannot_implicitly_become_cross_currency_quanto():
    rows = [event(0, "definition", profile=profile(quote_currency=0, settlement_currency=1)),
        fixing(), event(2, "variation", (0, 0, 1001, 1), 10)]
    req = request(rows, currencies=(FinancialCurrency(".01"), FinancialCurrency(".01")),
        fx=(FinancialPrice(1, 0, 0, maximum_age_ns=100), FinancialPrice(100, 0, 0, maximum_age_ns=100)),
        instruments=(FinancialInstrument(1, "1"),))
    with pytest.raises(ValueError, match="unit binding"):
        run_financial_replay(req)


def test_delayed_termination_must_not_settle_post_boundary_inventory():
    rows = [event(0, "definition", profile=profile(allow_early_termination=True)),
        fixing(1, 10, available=12),
        replace(event(2, "terminate", (0, 0, 1001, 1), 10), available_at=12)]
    fill = FinancialOperation(1, 1, "position_fill", (0, 0, 1), 11, 11, price="120")
    with pytest.raises(ValueError, match="position vintage"):
        run_financial_replay(request(rows, operations=(fill,), as_of=12))


@pytest.mark.parametrize("missing", ["mark", "fx"])
def test_short_scenario_shape_is_value_error_not_native_panic(missing):
    fx = (FinancialPrice(1, 0, 0, maximum_age_ns=100),)
    scenario = ProductRiskScenario(1, 21, () if missing=="fx" else fx,
        () if missing=="mark" else (FinancialPrice(110, 0, 0, maximum_age_ns=100),))
    rows = [event(0, "definition", profile=profile()),
        event(1, "risk", time=21, risk=ProductRiskRequest(scenarios=(scenario,)))]
    with pytest.raises(ValueError, match="scenario dimensions") as caught:
        run_financial_replay(request(rows, as_of=21))
    assert not hasattr(caught.value, "quantbt_financial_partial")
