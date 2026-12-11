"""Compare held-out OKX BTC-USD option prices and deltas with public observations."""

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from math import isfinite

from ..contracts._shared import content_digest, require_digest, require_identifier
from ..core.financial_replay import FinancialPrice
from .greeks import linear_black76_greeks
from .venue_iv import _YEAR_NS, OkxIVComparisonV1


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxCoinOptionReferenceV1:
    instrument_id: str
    expiry_ns: int
    strike: float
    right: str
    forward: FinancialPrice
    mark_price_base: FinancialPrice
    bs_delta: FinancialPrice
    pa_delta: FinancialPrice


@dataclass(frozen=True, slots=True)
class OkxCoinOptionResidualV1:
    instrument_id: str
    expiry_ns: int
    strike: float
    market_clock_skew_ns: int
    fitted_price_base: float
    fitted_bs_delta: float
    fitted_pa_delta: float
    price_error_base: float
    bs_delta_error: float
    pa_delta_error: float
    published_pa_identity_error: float


@dataclass(frozen=True, slots=True)
class OkxCoinOptionComparisonV1:
    iv_comparison_sha256: str
    mark_source_sha256: str
    greeks_source_sha256: str
    knowledge_cutoff_ns: int
    maximum_clock_skew_ns: int
    discount: float
    price_tolerance_base: float
    delta_tolerance: float
    expected_nodes: int
    covered_nodes: int
    residuals: tuple[OkxCoinOptionResidualV1, ...]
    within_tolerances: bool
    comparison_sha256: str


def compare_okx_coin_option_marks(
    iv: OkxIVComparisonV1,
    references: tuple[OkxCoinOptionReferenceV1, ...],
    *,
    mark_source_sha256: str,
    greeks_source_sha256: str,
    knowledge_cutoff_ns: int,
    discount: float,
    price_tolerance_base: float,
    delta_tolerance: float,
    maximum_clock_skew_ns: int = 0,
    expected_iv_comparison_sha256: str | None = None,
) -> OkxCoinOptionComparisonV1:
    """Reprice only held-out coin options at the surface's market clock.

    Compare mark price in BTC per underlying and BS/PA delta in venue units.
    The PA delta identity is BS delta less the premium in BTC. The market
    clocks from both IV partitions and the reference clocks must agree
    within the declared skew. Pass an independently recorded IV
    comparison digest when verifying an archive.
    """
    mark_source_sha256 = require_digest(mark_source_sha256, "mark_source_sha256")
    greeks_source_sha256 = require_digest(greeks_source_sha256, "greeks_source_sha256")
    if (type(iv) is not OkxIVComparisonV1 or iv.family != "BTC-USD"
            or type(references) is not tuple or not references or type(knowledge_cutoff_ns) is not int
            or type(iv.as_of_ns) is not int or knowledge_cutoff_ns < iv.as_of_ns
            or type(maximum_clock_skew_ns) is not int
            or maximum_clock_skew_ns < 0 or not isfinite(discount) or discount <= 0
            or not all(isfinite(x) and x >= 0 for x in (price_tolerance_base, delta_tolerance))):
        raise ValueError("BTC-USD option comparison requires qualified references and explicit tolerances")
    market_at_ns = iv.verify_provenance(expected_sha256=expected_iv_comparison_sha256)
    clock_span = iv.observation_clock_span_ns
    assert clock_span is not None
    held_out = {(row.expiry_ns, row.strike): row for row in iv.residuals}
    covered = set()
    instrument_ids = set()
    option_keys = set()
    errors = []
    for reference in references:
        if type(reference) is not OkxCoinOptionReferenceV1 or reference.right not in ("call", "put"):
            raise ValueError("invalid BTC-USD option reference")
        identity = require_identifier(reference.instrument_id, "instrument_id")
        key = (reference.expiry_ns, reference.strike)
        option_key = (*key, reference.right)
        if (identity in instrument_ids or option_key in option_keys or key not in held_out
                or not _matches_okx_id(reference, iv.family)):
            raise ValueError("BTC-USD option reference must identify a unique held-out contract")
        covered.add(key)
        instrument_ids.add(identity)
        option_keys.add(option_key)
        row = held_out[key]
        observations = (row.forward, row.published_mark_vol, reference.forward, reference.mark_price_base,
                        reference.bs_delta, reference.pa_delta)
        for price in observations:
            if (type(price) is not FinancialPrice or not isfinite(price.value)
                    or type(price.economic_at) is not int or type(price.available_at) is not int
                    or type(price.maximum_age_ns) is not int
                    or not price.economic_at <= price.available_at <= knowledge_cutoff_ns
                    or knowledge_cutoff_ns - price.economic_at > price.maximum_age_ns):
                raise ValueError("BTC-USD valuation observations must be available and fresh at cutoff")
            if price.economic_at >= row.expiry_ns:
                raise ValueError("BTC-USD valuation observations must predate contract expiry")
        if reference.mark_price_base.value < 0:
            raise ValueError("BTC-USD premium cannot be negative")
        if reference.forward.value != row.forward.value:
            raise ValueError("BTC-USD option reference forward differs from the held-out IV node")
        clocks = (*clock_span, *(price.economic_at for price in observations))
        clock_skew = max(clocks) - min(clocks)
        if clock_skew > maximum_clock_skew_ns:
            raise ValueError("BTC-USD mark and delta observations exceed maximum clock skew")
        tau = (row.expiry_ns - market_at_ns) / _YEAR_NS
        forward = row.forward.value
        valuation = linear_black76_greeks(forward, row.strike, tau, row.fitted_vol,
                                          reference.right, discount=discount)
        premium = valuation.price / forward
        pa_delta = valuation.delta - premium
        errors.append(OkxCoinOptionResidualV1(
            identity, *key, clock_skew, premium, valuation.delta, pa_delta,
            premium - reference.mark_price_base.value,
            valuation.delta - reference.bs_delta.value,
            pa_delta - reference.pa_delta.value,
            reference.bs_delta.value - reference.mark_price_base.value - reference.pa_delta.value,
        ))
    residuals = tuple(sorted(errors, key=lambda row: row.instrument_id))
    expected_nodes, covered_nodes = len(held_out), len(covered)
    within = covered_nodes == expected_nodes and all(
        abs(row.price_error_base) <= price_tolerance_base
        and max(abs(row.bs_delta_error), abs(row.pa_delta_error)) <= delta_tolerance
        and abs(row.published_pa_identity_error) <= price_tolerance_base
        for row in residuals
    )
    policy = (iv.comparison_sha256, mark_source_sha256, greeks_source_sha256, knowledge_cutoff_ns,
              maximum_clock_skew_ns, discount, price_tolerance_base, delta_tolerance)
    ordered = tuple(sorted(references, key=lambda row: row.instrument_id))
    digest = content_digest((
        "okx_coin_option_marks_v3", policy, expected_nodes, covered_nodes, ordered, residuals, within,
    ))
    return OkxCoinOptionComparisonV1(*policy, expected_nodes, covered_nodes, residuals, within, digest)


def _matches_okx_id(reference: OkxCoinOptionReferenceV1, family: str) -> bool:
    try:
        actual_family, expiry, strike, right = reference.instrument_id.rsplit("-", 3)
        day = datetime.fromtimestamp(reference.expiry_ns // 10**9, UTC).strftime("%y%m%d")
        return (actual_family == family and expiry == day and Decimal(strike) == Decimal(str(reference.strike))
                and right == ("C" if reference.right == "call" else "P"))
    except (InvalidOperation, OSError, OverflowError, ValueError):
        return False
