"""Bind retained qualified FX to explicit directions without pretending a peg."""
from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math

from .apf166_funding import FundingQuote, JointCase

PACK_SHA256 = "e329b3b1ad48879d4ce721db33578b9fac0ad8f8c0f6e116d8e1bbf4cdeaa3cc"
MAX_AGE = 7200 * 10**9


@dataclass(frozen=True)
class ReferencePoint:
    usd_per_usdt: Fraction
    usdt_per_usd: Fraction
    economic_at_ns: int
    available_at_ns: int
    pack_sha256: str
    source_text: str

    def native_risk_price(self):
        """Use the existing binary FinancialPrice boundary, not a conversion fill.

        Risk numeraire is USDT: USD collateral requires USDT/USD. Preserve
        original economic/availability/age, never refresh at call. Full source
        identity stays in the request manifest; revision121166 is the profile.
        """
        from quantbt.core.financial_replay import FinancialPrice
        value = float(self.usdt_per_usd)
        if not math.isfinite(value) or value <= 0:
            raise ValueError("unrepresentable inverse FX at native binary boundary")
        return FinancialPrice(value, self.economic_at_ns, self.available_at_ns,
                              revision=121166, maximum_age_ns=MAX_AGE)

    @property
    def native_binary_error(self):
        return Fraction.from_float(self.native_risk_price().value) - self.usdt_per_usd


@dataclass(frozen=True, init=False)
class QualifiedReference:
    """Immutable prefix lookup of the pinned F1 pack, not an executable quote.

    Reciprocal stays rational until the explicit native_risk_price() boundary,
    whose binary error is separately available. This does not lower a decimal
    carry-event tape or authenticate an executable conversion venue.
    """
    _points: tuple[ReferencePoint, ...]
    _available: tuple[int, ...]
    _economic: tuple[int, ...]

    def __init__(self, raw):
        if type(raw) is not bytes or len(raw) > 8 * 1024**2:
            raise ValueError("bounded raw F1 pack required")
        if hashlib.sha256(raw).hexdigest() != PACK_SHA256:
            raise ValueError("qualified F1 pack changed")
        pack = json.loads(raw)
        if (pack["schema"] != "quantbt.fx_reference_pack.v1" or pack["product"] != "USDT-USD"
                or pack["units"] != "USD/USDT"
                or pack["profile"] != "REAL_REFERENCE_PRICES_WITH_MODELED_AVAILABILITY"
                or pack["executable_conversion"] is not False):
            raise ValueError("FX direction/profile mismatch")
        points = []
        for row in pack["rates"]:
            quote = FundingQuote(row["usd_per_usdt"], row["economic_at_ns"],
                                 row["available_at_ns"], PACK_SHA256)
            if (quote.available_at_ns != quote.economic_at_ns + 10**6
                    or row["max_age_ns"] != MAX_AGE):
                raise ValueError("qualified FX clocks changed")
            value = Fraction(quote.usd_per_usdt)
            points.append(ReferencePoint(value, 1 / value, quote.economic_at_ns,
                                         quote.available_at_ns, PACK_SHA256, quote.usd_per_usdt))
        object.__setattr__(self, "_points", tuple(points))
        object.__setattr__(self, "_available", tuple(p.available_at_ns for p in points))
        object.__setattr__(self, "_economic", tuple(p.economic_at_ns for p in points))
        if not points or any(a >= b for a, b in zip(self._available, self._available[1:])):
            raise ValueError("FX availability must be strictly ordered")

    def at(self, *, economic_at_ns, received_at_ns):
        if (type(economic_at_ns) is not int or type(received_at_ns) is not int
                or received_at_ns < economic_at_ns):
            raise ValueError("explicit ordered valuation/received clocks required")
        # Value at an earlier economic boundary cannot use a later market fact
        # merely because the client receives it by the time the call runs.
        i = min(bisect_right(self._available, received_at_ns),
                bisect_right(self._economic, economic_at_ns)) - 1
        if i < 0 or economic_at_ns - self._points[i].economic_at_ns > MAX_AGE:
            raise ValueError("missing/stale FX; do not peg, backfill or refresh clock")
        return self._points[i]

    @property
    def points(self):
        """Immutable source observations, not a refreshed/executable FX tape."""
        return self._points

    def funding_case(self, name, opening_at_ns):
        point = self.at(economic_at_ns=opening_at_ns, received_at_ns=opening_at_ns)
        return JointCase(name, opening_at_ns, FundingQuote(point.source_text, point.economic_at_ns,
                                                         point.available_at_ns, point.pack_sha256))
