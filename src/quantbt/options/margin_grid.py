"""Build price-observation-bound Black-76 frames for native OKX margin."""

from dataclasses import dataclass, replace
from math import exp, isfinite
from typing import Literal

from ..core.financial_replay import FinancialPrice
from ..core.risk import OkxStressFrameV1, RiskFrame, RiskScenario
from .greeks import linear_black76_greeks
from .pricing import black76_price, inverse_black76_price_base

_YEAR_NS = 365 * 86_400 * 1_000_000_000


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxBlack76OptionV1:
    instrument: int
    strike: float
    expiry_ns: int
    right: str
    forward: FinancialPrice
    volatility: FinancialPrice
    annual_rate: FinancialPrice
    mark_revision: int
    premium_unit: Literal["quote", "base"] = "quote"


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxBlack76ShockV1:
    scenario_id: int
    instrument: int
    forward_multiplier: float = 1.
    volatility_shift: float = 0.
    annual_rate_shift: float = 0.
    theta_step_ns: int = 0


def _model_inputs(option, now):
    observations = (option.forward, option.volatility, option.annual_rate)
    if any(not isfinite(row.value) or not row.economic_at <= row.available_at <= now
           or now - row.economic_at > row.maximum_age_ns for row in observations):
        raise ValueError("each Black-76 input requires an available, fresh observation")
    if option.expiry_ns <= now:
        raise ValueError("build options stress before expiry")
    expiry_remaining = (option.expiry_ns - now) / _YEAR_NS
    expires = min(row.economic_at + row.maximum_age_ns for row in observations)
    return expiry_remaining, FinancialPrice(0., now, now,
                                        revision=option.mark_revision, maximum_age_ns=expires - now)


def okx_black76_stress_frame(
    anchor: RiskFrame,
    scenarios: tuple[RiskScenario, ...],
    options: tuple[OkxBlack76OptionV1, ...],
    shocks: tuple[OkxBlack76ShockV1, ...],
) -> OkxStressFrameV1:
    """Replace only the declared option marks in one causal stress frame.

    Each scenario retains the caller's other derivative marks and FX. The
    returned anchor prices must correspond to native committed observations
    before the margin model will use this grid. Base-settled premiums
    leave spot-offset delta unavailable until the caller qualifies it.
    """
    marks = list(anchor.marks)
    deltas = [None] * len(marks)
    scenario_marks = {row.scenario_id: list(row.frame.marks) for row in scenarios}
    if (len(scenario_marks) != len(scenarios)
            or any(row.frame.as_of != anchor.as_of or row.frame.risk_currency != anchor.risk_currency
                   or len(row.frame.marks) != len(marks) for row in scenarios)):
        raise ValueError("OKX Black-76 scenarios must share the anchor frontier and dimensions")
    shocks_by_key = {(row.scenario_id, row.instrument): row for row in shocks}
    if len(shocks_by_key) != len(shocks):
        raise ValueError("duplicate option shock identity")
    instruments = set()
    for option in options:
        i = option.instrument
        if not 0 <= i < len(marks) or i in instruments:
            raise ValueError("each option requires a distinct native instrument")
        instruments.add(i)
        remaining, template = _model_inputs(option, anchor.as_of)
        forward, volatility, rate = (option.forward.value, option.volatility.value, option.annual_rate.value)
        discount = exp(-rate * remaining)
        if option.premium_unit == "quote":
            price_option = black76_price
            model = linear_black76_greeks(forward, option.strike, remaining, volatility, option.right,
                                         discount=discount)
            marks[i] = replace(template, value=model.price)
            deltas[i] = model.delta
        elif option.premium_unit == "base":
            price_option = inverse_black76_price_base
            premium = price_option(forward, option.strike, remaining, volatility, option.right,
                                   discount=discount)
            marks[i] = replace(template, value=premium)
        else:
            raise ValueError("option premiums require a declared quote or base unit")
        for scenario_id, prices in scenario_marks.items():
            try:
                shock = shocks_by_key.pop((scenario_id, i))
            except KeyError as exc:
                raise ValueError("each option must declare a shock for every scenario") from exc
            if shock.theta_step_ns < 0 or shock.forward_multiplier <= 0.:
                raise ValueError("invalid option shock")
            stressed_tau = max(0., remaining - shock.theta_step_ns / _YEAR_NS)
            shocked_price = price_option(forward * shock.forward_multiplier, option.strike, stressed_tau,
                volatility + shock.volatility_shift, option.right,
                discount=exp(-(rate + shock.annual_rate_shift) * stressed_tau))
            prices[i] = replace(template, value=shocked_price)
    if not instruments or shocks_by_key:
        raise ValueError("OKX Black-76 shock refers to an undeclared option or scenario")
    return OkxStressFrameV1(anchor=replace(anchor, marks=tuple(marks)), deltas=tuple(deltas),
        scenarios=tuple(replace(row, frame=replace(row.frame, marks=tuple(scenario_marks[row.scenario_id])))
                        for row in scenarios))
