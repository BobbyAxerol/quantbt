"""Cold validation and capability derivation for explicit FX invalidation."""
from __future__ import annotations

from .carry import CarryBundle
from .financial_replay import FinancialCurrency, FinancialReplayRequest

__all__ = ["CAPABILITY", "validate_fx_invalidation"]

CAPABILITY = "financial_fx_invalidation_v1"


def validate_fx_invalidation(request: FinancialReplayRequest) -> bool:
    """Reject malformed invalidations without copying inputs or loading native.

    Return whether the request needs CAPABILITY. Other carry actions retain
    their existing economic validation and capability requirements.
    """
    # Reuse the strict immutable record walk without a transport import cycle.
    from .financial_transport import (
        _component_contracts, _error, _root, _tuple, _validate_tree,
    )

    bundle = getattr(request, "carry_bundle", None)
    if bundle is None:
        return False
    prefix = "financial.carry_bundle"
    if type(bundle.events) not in (tuple, list):
        raise _error(prefix + ".events", "reiterable carry tape required for cold capability discovery")
    invalidations = []
    for index, event in enumerate(bundle.events):
        path = f"{prefix}.events[{index}]"
        if type(getattr(event, "kind", None)) is not str:
            raise _error(path, "expected an exact string carry kind")
        if event.kind == "fx_invalidate":
            invalidations.append((path, event))
    if not invalidations:
        return False

    # Only feature-bearing requests gain the strict immutable ingress contract.
    _root(request, FinancialReplayRequest, "financial")
    _root(bundle, CarryBundle, prefix)
    _tuple(bundle.events, prefix + ".events")
    contracts = _component_contracts()
    _validate_tree(bundle, CarryBundle, prefix, contracts, set(), set())
    _validate_tree(request.currencies, tuple[FinancialCurrency, ...],
                   "financial.currencies", contracts, set(), set())
    if (type(request.reporting_currency) is not int
            or not 0 <= request.reporting_currency < len(request.currencies)):
        raise _error("financial.reporting_currency", "expected a declared currency index")
    for path, event in invalidations:
        if len(event.payload) != 2:
            raise _error(path + ".payload", "expected (asset, reason_code)")
        asset, reason = event.payload
        if not 0 <= asset < len(request.currencies) or asset == request.reporting_currency:
            raise _error(path + ".payload[0]", "expected a declared nonreporting currency")
        if reason not in (1, 2, 3, 4, 5):
            raise _error(path + ".payload[1]", "unknown FX invalidation reason code; expected 1..5")
        for name, expected in (("rate", "0"), ("reference", "0"), ("law", "per_period")):
            if getattr(event, name) != expected:
                raise _error(path + "." + name, f"expected literal {expected!r}")
        if event.fees:
            raise _error(path + ".fees", "FX invalidation fees must be empty")
    return True
