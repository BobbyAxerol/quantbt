"""Build an OKX-observation IV surface for the declared Black-76 margin grid."""

from bisect import bisect_left
from dataclasses import dataclass, replace
from math import fsum, isfinite, log, sqrt

from ..contracts._shared import content_digest, require_digest
from ..core.financial_replay import FinancialPrice
from .margin_grid import OkxBlack76OptionV1

_YEAR_NS = 365 * 86_400 * 1_000_000_000


@dataclass(frozen=True, slots=True, kw_only=True)
class OkxOptionSummaryQuoteV1:
    """Normalized OKX option-summary observation in decimal IV units."""

    family: str
    strike: float
    expiry_ns: int
    forward: FinancialPrice
    mark_vol: FinancialPrice | None = None
    bid_vol: FinancialPrice | None = None
    ask_vol: FinancialPrice | None = None


def _eligible(price, as_of):
    return (price is not None and isfinite(price.value) and price.value > 0
            and price.economic_at <= price.available_at <= as_of
            and as_of - price.economic_at <= price.maximum_age_ns)


@dataclass(frozen=True, slots=True)
class _IVNode:
    x: float
    variance: float
    expires: int


def _interpolate(axis, target):
    index = bisect_left(axis, target)
    if index < len(axis) and axis[index] == target:
        return index, index, 0.
    if index == 0 or index == len(axis):
        raise ValueError("OKX IV request is outside qualified curve coverage")
    left, right = axis[index - 1:index + 1]
    return index - 1, index, (target - left) / (right - left)


@dataclass(frozen=True, slots=True)
class OkxIVSurfaceV1:
    """Total variance interpolated in log-forward-moneyness and tenor."""

    family: str
    as_of_ns: int
    source_sha256: str
    policy_sha256: str
    slices: tuple[tuple[int, tuple[_IVNode, ...]], ...]

    def option(self, option: OkxBlack76OptionV1, *, family: str) -> OkxBlack76OptionV1:
        if (family != self.family or not _eligible(option.forward, self.as_of_ns)
                or not isfinite(option.strike) or option.strike <= 0):
            raise ValueError("OKX IV sampling requires a qualified forward and strike")
        value, expires = self._sample(option.expiry_ns, option.strike, option.forward.value)
        return replace(option, volatility=FinancialPrice(
            value, self.as_of_ns, self.as_of_ns,
            revision=option.mark_revision, maximum_age_ns=expires - self.as_of_ns,
        ))

    def _sample(self, expiry_ns: int, strike: float, forward: float) -> tuple[float, int]:
        x = log(strike / forward)
        expiries = tuple(expiry for expiry, _ in self.slices)
        lo, hi, weight = _interpolate(expiries, expiry_ns)
        ends = []
        for index in (lo, hi):
            _, nodes = self.slices[index]
            left, right, t = _interpolate(tuple(node.x for node in nodes), x)
            a, b = nodes[left], nodes[right]
            ends.append((a.variance + t * (b.variance - a.variance), min(a.expires, b.expires)))
        first, last = ends
        if last[0] < first[0]:
            raise ValueError("OKX IV slices cross in total variance")
        total_variance = first[0] + weight * (last[0] - first[0])
        tenor = (expiry_ns - self.as_of_ns) / _YEAR_NS
        expires = min(first[1], last[1])
        return sqrt(total_variance / tenor), expires


def fit_okx_option_summary_iv(
    quotes: tuple[OkxOptionSummaryQuoteV1, ...], *, family: str, as_of_ns: int, source_sha256: str,
) -> OkxIVSurfaceV1:
    """Fit from available markVol or synchronous bidVol and askVol.

    Use only observed nodes in this family. Availability gates each quote.
    Among available quotes, prefer the latest IV observation and revision.
    The source digest identifies the snapshot or archived feed supplied by
    the caller.
    """
    return _fit_okx_iv_surface(quotes, family=family, market_at_ns=as_of_ns,
                               knowledge_cutoff_ns=as_of_ns, source_sha256=source_sha256)


def _fit_okx_iv_surface(
    quotes: tuple[OkxOptionSummaryQuoteV1, ...], *,
    family: str, market_at_ns: int, knowledge_cutoff_ns: int, source_sha256: str,
) -> OkxIVSurfaceV1:
    require_digest(source_sha256)
    if (type(quotes) is not tuple or type(market_at_ns) is not int or type(knowledge_cutoff_ns) is not int
            or market_at_ns > knowledge_cutoff_ns or not family):
        raise ValueError("OKX IV source, family and frontier must be explicit")
    selected = {}
    for row in quotes:
        if type(row) is not OkxOptionSummaryQuoteV1:
            raise TypeError("OKX IV requires normalized option-summary quotes")
        if (row.family != family or row.expiry_ns <= market_at_ns
                or not _eligible(row.forward, knowledge_cutoff_ns)):
            continue
        if not isfinite(row.strike) or row.strike <= 0:
            raise ValueError("invalid OKX IV strike")
        if _eligible(row.mark_vol, knowledge_cutoff_ns):
            evidence = (row.mark_vol,)
            vol = row.mark_vol.value
        elif _eligible(row.bid_vol, knowledge_cutoff_ns) and _eligible(row.ask_vol, knowledge_cutoff_ns):
            if row.bid_vol.economic_at != row.ask_vol.economic_at:
                continue
            if row.bid_vol.value > row.ask_vol.value:
                raise ValueError("crossed OKX IV quote")
            evidence = (row.bid_vol, row.ask_vol)
            vol = (row.bid_vol.value + row.ask_vol.value) * .5
        else:
            continue
        observations = (row.forward, *evidence)
        if any(obs.economic_at >= row.expiry_ns for obs in observations):
            continue
        key = (row.expiry_ns, row.strike)
        revisions = tuple(obs.revision for obs in evidence)
        vintage = (evidence[0].economic_at, max(revisions), min(revisions),
                   row.forward.economic_at, row.forward.revision)
        node = _IVNode(log(row.strike / row.forward.value),
                       vol * vol * (row.expiry_ns - market_at_ns) / _YEAR_NS,
                       min(obs.economic_at + obs.maximum_age_ns for obs in observations))
        if not isfinite(node.variance):
            raise ValueError("invalid OKX total variance")
        previous = selected.get(key)
        if previous is None or vintage > previous[0]:
            selected[key] = (vintage, node)
        elif vintage == previous[0] and previous[1] != node:
            selected[key] = (vintage, None)
    slices = {}
    for (expiry, _), (_, node) in selected.items():
        if node is None:
            raise ValueError("conflicting OKX IV revision")
        slices.setdefault(expiry, []).append(node)
    framed = tuple((expiry, tuple(sorted(nodes, key=lambda node: node.x)))
                   for expiry, nodes in sorted(slices.items()))
    if not framed or any(a.x == b.x for _, nodes in framed for a, b in zip(nodes, nodes[1:])):
        raise ValueError("OKX IV surface requires distinct qualified nodes")
    policy = content_digest(("okx_summary_total_variance_v2", family, market_at_ns, source_sha256, framed))
    return OkxIVSurfaceV1(family, market_at_ns, source_sha256, policy, framed)


@dataclass(frozen=True, slots=True)
class OkxIVResidualV1:
    expiry_ns: int
    strike: float
    forward: FinancialPrice
    published_mark_vol: FinancialPrice
    fitted_vol: float


@dataclass(frozen=True, slots=True)
class OkxIVComparisonV1:
    family: str
    as_of_ns: int
    fit_source_sha256: str
    reference_source_sha256: str
    fit_policy_sha256: str
    maximum_clock_skew_ns: int
    comparison_sha256: str
    residuals: tuple[OkxIVResidualV1, ...]
    mean_absolute_error: float
    maximum_absolute_error: float
    market_at_ns: int | None = None
    fit_partition_sha256: str | None = None
    reference_partition_sha256: str | None = None
    observation_clock_span_ns: tuple[int, int] | None = None

    def verify_provenance(self, *, expected_sha256: str | None = None) -> int:
        """Verify the complete receipt and return its bound market clock."""
        market_at_ns = getattr(self, "market_at_ns", None)
        clock_span = getattr(self, "observation_clock_span_ns", None)
        if (type(market_at_ns) is not int or getattr(self, "fit_partition_sha256", None) is None
                or getattr(self, "reference_partition_sha256", None) is None or clock_span is None):
            raise ValueError("OKX IV comparison receipt is missing provenance; replay the comparison")
        if (type(self.as_of_ns) is not int or type(clock_span) is not tuple or len(clock_span) != 2
                or any(type(clock) is not int for clock in clock_span)
                or not clock_span[0] <= market_at_ns <= clock_span[1] <= self.as_of_ns
                or type(self.maximum_clock_skew_ns) is not int
                or clock_span[1] - clock_span[0] > self.maximum_clock_skew_ns
                or type(self.residuals) is not tuple or not self.residuals):
            raise ValueError("OKX IV comparison receipt has invalid provenance")
        expected = self.comparison_sha256 if expected_sha256 is None else require_digest(expected_sha256)
        if self.comparison_sha256 != expected or _iv_comparison_digest(self) != expected:
            raise ValueError("OKX IV comparison receipt provenance mismatch")
        return market_at_ns


def _iv_comparison_digest(receipt: OkxIVComparisonV1) -> str:
    return content_digest((
        "okx_held_out_mark_vol_v3", receipt.family, receipt.market_at_ns, receipt.as_of_ns,
        receipt.fit_source_sha256, receipt.reference_source_sha256, receipt.fit_policy_sha256,
        receipt.fit_partition_sha256, receipt.reference_partition_sha256,
        receipt.observation_clock_span_ns, receipt.maximum_clock_skew_ns, receipt.residuals,
        receipt.mean_absolute_error, receipt.maximum_absolute_error,
    ))


def compare_okx_option_summary_iv(
    training: tuple[OkxOptionSummaryQuoteV1, ...],
    held_out: tuple[OkxOptionSummaryQuoteV1, ...],
    *,
    family: str,
    as_of_ns: int,
    fit_source_sha256: str,
    reference_source_sha256: str,
    maximum_clock_skew_ns: int = 0,
) -> OkxIVComparisonV1:
    """Measure fitted IV against contemporaneous published OKX markVol.

    Call and put marks at the same strike and expiry represent one surface
    node. Keep that node entirely in one partition. The two partitions may
    come from the same raw snapshot. The latest training observation sets
    the market clock for the surface. The receipt binds the observed span
    of both partitions. The separate as-of cutoff controls which
    pre-expiry observations have arrived and remain current.
    """
    fit_source_sha256 = require_digest(fit_source_sha256, "fit_source_sha256")
    reference_source_sha256 = require_digest(reference_source_sha256, "reference_source_sha256")
    if (type(training) is not tuple or not training or type(held_out) is not tuple or not held_out
            or type(as_of_ns) is not int
            or type(maximum_clock_skew_ns) is not int or maximum_clock_skew_ns < 0):
        raise ValueError("OKX IV comparison requires nonempty immutable partitions and an explicit cutoff")
    clock_ranges = []
    partition_keys = []
    for partition in (training, held_out):
        keys = set()
        partition_clocks = []
        for row in partition:
            if (type(row) is not OkxOptionSummaryQuoteV1 or row.family != family
                    or type(row.expiry_ns) is not int or not isfinite(row.strike) or row.strike <= 0
                    or not _eligible(row.forward, as_of_ns) or not _eligible(row.mark_vol, as_of_ns)):
                raise ValueError("OKX IV comparison requires same-family fresh forwards and markVol at cutoff")
            if max(row.forward.economic_at, row.mark_vol.economic_at) >= row.expiry_ns:
                raise ValueError("OKX IV comparison observations must predate contract expiry")
            key = (row.expiry_ns, row.strike)
            if key in keys:
                raise ValueError("duplicate OKX IV comparison node")
            keys.add(key)
            partition_clocks.extend((row.forward.economic_at, row.mark_vol.economic_at))
        clock_ranges.append((min(partition_clocks), max(partition_clocks)))
        partition_keys.append(keys)
    if partition_keys[0] & partition_keys[1]:
        raise ValueError("held-out OKX IV node also appears in training")
    earliest = min(start for start, _ in clock_ranges)
    latest = max(end for _, end in clock_ranges)
    if latest - earliest > maximum_clock_skew_ns:
        raise ValueError("OKX IV comparison observations exceed maximum clock skew")

    _, market_at_ns = clock_ranges[0]
    if any(expiry <= market_at_ns for keys in partition_keys for expiry, _ in keys):
        raise ValueError("OKX IV comparison requires live maturities at the market observation")
    surface = _fit_okx_iv_surface(training, family=family, market_at_ns=market_at_ns,
                                 knowledge_cutoff_ns=as_of_ns, source_sha256=fit_source_sha256)
    reference_partition = tuple(sorted(held_out, key=lambda row: (row.expiry_ns, row.strike)))
    residuals = []
    for row in reference_partition:
        value, _ = surface._sample(row.expiry_ns, row.strike, row.forward.value)
        residuals.append(OkxIVResidualV1(row.expiry_ns, row.strike, row.forward, row.mark_vol, value))
    residuals = tuple(residuals)
    errors = tuple(abs(row.fitted_vol - row.published_mark_vol.value) for row in residuals)
    fit_partition = tuple(sorted(training, key=lambda row: (row.expiry_ns, row.strike)))
    receipt = OkxIVComparisonV1(
        family=family, as_of_ns=as_of_ns, fit_source_sha256=fit_source_sha256,
        reference_source_sha256=reference_source_sha256, fit_policy_sha256=surface.policy_sha256,
        maximum_clock_skew_ns=maximum_clock_skew_ns, comparison_sha256="", residuals=residuals,
        mean_absolute_error=fsum(errors) / len(errors), maximum_absolute_error=max(errors),
        market_at_ns=market_at_ns, fit_partition_sha256=content_digest(fit_partition),
        reference_partition_sha256=content_digest(reference_partition),
        observation_clock_span_ns=(earliest, latest),
    )
    return replace(receipt, comparison_sha256=_iv_comparison_digest(receipt))
