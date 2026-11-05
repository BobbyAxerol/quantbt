"""Mini-bundle projection into the established prepared-market ownership/cache."""

from dataclasses import replace

from ._shared import ContractError, content_digest
from .bundle import QualifiedMiniBundle


def prepare_bundle_market(bundle, *, symbols, calendar_policy, missing_policy,
                          primary_symbol, cutoff_timestamp, cache):
    from ..core.market_calendar_v2 import prepare_market_handle_v2

    if not isinstance(bundle, QualifiedMiniBundle):
        raise TypeError("data must be an OHLCV frame, symbol mapping, V2 handle or QualifiedMiniBundle")
    if (calendar_policy.value != "exact" or missing_policy.value != "no_observation"
            or cutoff_timestamp is not None or primary_symbol is not None):
        raise ContractError("BUNDLE_PROJECTION_POLICY", "prepare_market",
                            "mini projection requires exact/no-observation; declare the half-open interval/cutoff in the bundle request")
    witness = bundle.verify_content()
    ids = tuple(sorted(witness.instrument_ids))
    if symbols is not None and tuple(sorted(map(str, symbols))) != ids:
        raise ContractError("MARKET_IDENTITY_MISMATCH", "symbols", "mini frames use declared stable IDs, not symbol inference")
    witness = replace(witness, instrument_ids=ids)
    fingerprint = content_digest({"schema": "quantbt.bundle_market.v1", "data": witness.fingerprint})
    if cache is not None:
        cached = cache.get(fingerprint)
        if cached is not None:
            return cached
    # No frame/array allocation on a cache hit; actual byte validation still runs.
    frames = bundle.market_frames()
    handle = prepare_market_handle_v2(frames, calendar_policy="exact", missing_policy="no_observation")
    handle = replace(handle, calendar=replace(handle.calendar, fingerprint=fingerprint),
                     fingerprint=fingerprint, capability_witness=witness)
    return cache.put(handle) if cache is not None else handle
