"""Build an OKX-observation IV surface for the declared Black-76 margin grid."""

from bisect import bisect_left
from dataclasses import dataclass, replace
from math import isfinite, log, sqrt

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
        x = log(option.strike / option.forward.value)
        expiries = tuple(expiry for expiry, _ in self.slices)
        lo, hi, weight = _interpolate(expiries, option.expiry_ns)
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
        tenor = (option.expiry_ns - self.as_of_ns) / _YEAR_NS
        expires = min(first[1], last[1])
        return replace(option, volatility=FinancialPrice(
            sqrt(total_variance / tenor), self.as_of_ns, self.as_of_ns,
            revision=option.mark_revision, maximum_age_ns=expires - self.as_of_ns,
        ))


def fit_okx_option_summary_iv(
    quotes: tuple[OkxOptionSummaryQuoteV1, ...], *, family: str, as_of_ns: int, source_sha256: str,
) -> OkxIVSurfaceV1:
    """Fit from available markVol or synchronous bidVol and askVol.

    Use only observed nodes in this family. Absent or delayed observations
    cannot move an earlier surface. The source digest identifies the snapshot
    or archived feed supplied by the caller.
    """
    require_digest(source_sha256)
    if type(quotes) is not tuple or type(as_of_ns) is not int or not family:
        raise ValueError("OKX IV source, family and frontier must be explicit")
    selected = {}
    for row in quotes:
        if type(row) is not OkxOptionSummaryQuoteV1:
            raise TypeError("OKX IV requires normalized option-summary quotes")
        if row.family != family or row.expiry_ns <= as_of_ns or not _eligible(row.forward, as_of_ns):
            continue
        if not isfinite(row.strike) or row.strike <= 0:
            raise ValueError("invalid OKX IV strike")
        if _eligible(row.mark_vol, as_of_ns):
            evidence = (row.mark_vol,)
            vol = row.mark_vol.value
        elif _eligible(row.bid_vol, as_of_ns) and _eligible(row.ask_vol, as_of_ns):
            if row.bid_vol.economic_at != row.ask_vol.economic_at:
                continue
            if row.bid_vol.value > row.ask_vol.value:
                raise ValueError("crossed OKX IV quote")
            evidence = (row.bid_vol, row.ask_vol)
            vol = (row.bid_vol.value + row.ask_vol.value) * .5
        else:
            continue
        observations = (row.forward, *evidence)
        key = (row.expiry_ns, row.strike)
        identity = (max(obs.available_at for obs in observations),
                    max(obs.economic_at for obs in observations),
                    max(obs.revision for obs in observations))
        node = _IVNode(log(row.strike / row.forward.value),
                       vol * vol * (row.expiry_ns - as_of_ns) / _YEAR_NS,
                       min(obs.economic_at + obs.maximum_age_ns for obs in observations))
        if not isfinite(node.variance):
            raise ValueError("invalid OKX total variance")
        previous = selected.get(key)
        if previous is not None and previous[0] == identity and previous[1] != node:
            raise ValueError("conflicting OKX IV revision")
        if previous is None or identity > previous[0]:
            selected[key] = (identity, node)
    slices = {}
    for (expiry, _), (_, node) in selected.items():
        slices.setdefault(expiry, []).append(node)
    framed = tuple((expiry, tuple(sorted(nodes, key=lambda node: node.x)))
                   for expiry, nodes in sorted(slices.items()))
    if not framed or any(a.x == b.x for _, nodes in framed for a, b in zip(nodes, nodes[1:])):
        raise ValueError("OKX IV surface requires distinct qualified nodes")
    policy = content_digest(("okx_summary_total_variance_v1", family, as_of_ns, source_sha256, framed))
    return OkxIVSurfaceV1(family, as_of_ns, source_sha256, policy, framed)
