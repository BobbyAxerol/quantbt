"""Fixed-capital model-risk units, separate from realized account attribution."""
import math
from numbers import Integral, Real

from .errors import EvidenceError


def capital_risk(return_risk, *, capital, currency, reporting_currency, interval_ns):
    """Scale the frozen return-risk model without refitting or changing weights."""
    if interval_ns is not None and (not isinstance(interval_ns, Integral) or isinstance(interval_ns, bool) or interval_ns <= 0):
        raise EvidenceError("positive integer model-risk interval required")
    if not isinstance(currency, str) or not currency or not isinstance(reporting_currency, str) or not reporting_currency:
        raise EvidenceError("explicit model-risk and return currencies required")
    result = dict(schema="quantbt.apf_fixed_capital_risk.v1", currency=currency,
        return_currency=reporting_currency, interval_ns=None if interval_ns is None else int(interval_ns), capital=None,
        capital_basis="FIXED_OPENING_MODEL_CAPITAL_NOT_CURRENT_NAV",
        model="FROZEN_TRAIN_SIMPLE_RETURN_COVARIANCE_AND_WEIGHTS",
        component_order="allocator.fit.run_keys", annualized=False,
        units=dict(variance=currency+"^2", variance_components=currency+"^2",
                   volatility=currency, volatility_components=currency),
        variance=None, variance_components=None, volatility=None, volatility_components=None,
        scope="MODEL_RISK_NOT_REALIZED_PNL_EXECUTION_COLLATERAL_OR_CONFIDENCE_INTERVAL")
    if capital is None:
        return dict(result, status="UNAVAILABLE", reason="EXPLICIT_CAPITAL_MANDATE_REQUIRED")
    if not isinstance(capital, Real) or isinstance(capital, bool):
        raise EvidenceError("positive finite fixed model capital required")
    try:
        capital = float(capital)
    except (OverflowError, ValueError) as error:
        raise EvidenceError("positive finite fixed model capital required") from error
    if not math.isfinite(capital) or capital <= 0:
        raise EvidenceError("positive finite fixed model capital required")
    result["capital"] = capital
    if currency != reporting_currency:
        return dict(result, status="UNAVAILABLE", reason="QUALIFIED_RISK_NUMERAIRE_RETURN_PANEL_REQUIRED")
    if interval_ns is None:
        return dict(result, status="UNAVAILABLE", reason="EXPLICIT_MODEL_RISK_INTERVAL_REQUIRED")
    base = return_risk
    variance = base["variance"] * capital * capital
    components = [v * capital * capital for v in base["variance_components"]]
    volatility = None if base["volatility"] is None else base["volatility"] * capital
    vol_components = None if base["volatility_components"] is None else [v * capital for v in base["volatility_components"]]
    pairs = [(base["variance"], variance), *zip(base["variance_components"], components)]
    if volatility is not None:
        pairs += [(base["volatility"], volatility), *zip(base["volatility_components"], vol_components)]
    if any(not math.isfinite(value) for _, value in pairs):
        return dict(result, status="INVALID_NUMERIC_OVERFLOW", reason="MODEL_RISK_CANNOT_BE_REPRESENTED_FINITE")
    if any(original != 0 and value == 0 for original, value in pairs):
        return dict(result, status="INVALID_NUMERIC_UNDERFLOW", reason="NONZERO_MODEL_RISK_ROUNDED_TO_ZERO")
    return dict(result, status=base["status"], reason=None if base["status"] == "VALID" else "NONPOSITIVE_MODEL_VARIANCE_VOLATILITY_UNDEFINED",
        variance=variance, variance_components=components, volatility=volatility, volatility_components=vol_components,
        negative_components="RETAINED_HEDGE_CONTRIBUTIONS_NOT_CLIPPED",
        drawdown_attribution="NONADDITIVE_NO_EULER_CLAIM")
