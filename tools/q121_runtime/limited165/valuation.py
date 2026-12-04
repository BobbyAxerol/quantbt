"""Opt-in terminal valuation witness, independent of the native NAV answer."""
from dataclasses import dataclass
from fractions import Fraction

from ..pilot164.oracle import _get, _near, _rows
from .packets import ColdPacket, _need


@dataclass(frozen=True)
class SpotValuationContext:
    units: object
    opening_fx: tuple
    events: tuple


def context_from_request(envelope, units):
    financial = envelope.financial
    _need(financial.reporting_currency == units.quote_currency
          and financial.accounts == (units.account_id,)
          and financial.as_of == units.horizon_ns,
          "valuation: account/currency/horizon contract")
    return SpotValuationContext(units, tuple(financial.fx),
                                tuple(financial.carry_bundle.events))


def _rates(native, context):
    """Join every declared FX observation to a committed audit trace row."""
    u, events = context.units, context.events
    _need(len(context.opening_fx) == 2 and {u.base_currency, u.quote_currency} == {0, 1},
          "valuation: two-currency FX domain")
    rates = []
    for price in context.opening_fx:
        if price is None:
            rates.append(None)
        else:
            _need(0 <= price.economic_at <= price.available_at <= u.horizon_ns
                  and price.maximum_age_ns >= 0 and Fraction(str(price.value)) > 0,
                  "valuation: opening FX clocks/value")
            rates.append((Fraction(str(price.value)), price.economic_at, price.maximum_age_ns))
    trace = _rows(native, "carry_trace", 9)
    by_id = {}
    for row in trace:
        _need(row[0] not in by_id, "valuation: duplicate committed event")
        by_id[row[0]] = row
    seen, last = set(), -1
    for event in events:
        _need(event.kind in ("fx", "fx_invalidate") and len(event.payload) == 2
              and event.payload[0] == u.base_currency and not event.fees,
              "valuation: unsupported FX currency/event")
        _need(event.event_id not in seen and event.available_at >= last
              and 0 <= event.economic_at <= event.available_at <= event.received_at <= u.horizon_ns,
              "valuation: future/retrograde FX clocks")
        seen.add(event.event_id)
        last = event.available_at
        _need(by_id.get(event.event_id) == (event.event_id, event.economic_at,
              event.available_at, -1, u.base_currency, 0, 0, 0, 1),
              "valuation: FX not independently committed")
        if event.kind == "fx_invalidate":
            _need(event.payload[1] in (1, 2, 3, 4), "valuation: invalid FX reason")
            rates[u.base_currency] = None
        else:
            value = Fraction(event.reference)
            _need(value > 0 and event.payload[1] >= 0, "valuation: invalid FX rate/age")
            rates[u.base_currency] = (value, event.economic_at, event.payload[1])
    _need(_get(native, "carry_observations") == len(events)
          and _get(native, "carry_rejected") == _get(native, "carry_shortfalls") == 0,
          "valuation: FX observation counters")
    quote = rates[u.quote_currency]
    _need(quote is not None and quote[0] == 1
          and 0 <= u.horizon_ns - quote[1] <= quote[2],
          "valuation: missing/stale numeraire FX")
    return rates[u.base_currency]


def terminal_witness(packet, context):
    _need(isinstance(packet, ColdPacket) and type(context) is SpotValuationContext,
          "valuation: hash-checked packet and explicit context required")
    n, u = packet.result.native, context.units
    _need(packet.manifest["complete_output"] is True
          and packet.result.exception is None and not packet.result.capture_errors
          and n is not None and _get(n, "schema_version") == 1,
          "valuation: failed/incomplete output custody")
    _need(_get(n, "status") in ("COMPLETE", "UNPRICEABLE")
          and _get(n, "carry_pending_events") == 0 and not _get(n, "carry_outstanding")
          and _get(n, "lifecycle_status") == "NO_OUTSTANDING_OBLIGATIONS",
          "valuation: incomplete/censored financial work")
    keys, rows = _rows(n, "balance_keys", 2, "uint32"), _rows(n, "balance_counts", 7)
    _need(len(keys) == len(rows) and len(set(keys)) == len(keys)
          and set(keys) <= {(u.account_id, u.base_currency), (u.account_id, u.quote_currency)}
          and (u.account_id, u.quote_currency) in keys
          and all(row[0] >= 0 and not any(row[1:]) for row in rows),
          "valuation: terminal spot balance domain")
    balances = dict(zip(keys, rows, strict=True))
    base_count = balances.get((u.account_id, u.base_currency), (0,) * 7)[0]
    quote_count = balances[u.account_id, u.quote_currency][0]
    rate = _rates(n, context)
    known = base_count == 0 or rate is not None and 0 <= u.horizon_ns - rate[1] <= rate[2]
    _need(_rows(n, "account_ids", dtype="uint32") == [(u.account_id,)]
          and _rows(n, "account_nav_valid", dtype="bool") == [(bool(known),)],
          "valuation: NAV account/mask")
    values = _rows(n, "account_nav", dtype="float64")
    _need(len(values) == 1, "valuation: NAV row count")
    if known:
        _need(_get(n, "status") == "COMPLETE" and not _get(n, "valuation_issues"),
              "valuation: unexpected unpriceable status/issues")
        expected = Fraction(quote_count) * Fraction(u.quote_quantum)
        if base_count:
            expected += Fraction(base_count) * Fraction(u.base_quantum) * rate[0]
        _need(_get(n, "nav") is not None, "valuation: valid FX requires numeric NAV")
        _near(_get(n, "nav"), expected, "independent terminal NAV")
        _near(values[0][0], expected, "independent account NAV")
        result = dict(status="PASS", nav=float(expected), source="COMMITTED_FX_OR_ZERO_BASE")
    else:
        reason = "MissingFx" if rate is None else "StaleFx"
        _need(_get(n, "status") == "UNPRICEABLE" and _get(n, "nav") is None
              and values == [(0.0,)] and _get(n, "valuation_issues") == [
                  f"{reason}(CurrencyId({u.base_currency}))"],
              "valuation: expected unavailable NAV/status/issues")
        result = dict(status="PASS_EXPECTED_UNAVAILABLE", nav=None,
                      reason="BASE_HELD_WITHOUT_VALID_TERMINAL_FX", fx_reason=reason)
    return dict(result, execution_completion="VERIFIED_NO_OUTSTANDING_WORK",
                base_counts=base_count, quote_counts=quote_count,
                committed_fx_observations=len(context.events))


def require_completion(packet, *, valuation_context=None):
    if valuation_context is None:
        _need(packet.result.native is not None and _get(packet.result.native, "status") == "COMPLETE",
              "incomplete native status")
        return None
    return terminal_witness(packet, valuation_context)
