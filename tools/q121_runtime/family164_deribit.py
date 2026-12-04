"""Cold source checks only: bars/rates/fixings are not execution witnesses."""
from datetime import date
from decimal import Decimal, DecimalException
from urllib.parse import parse_qs, urlsplit

from .discovery_readback import chart_summary

HOUR_MS = 3_600_000


def number(value, *, positive=False):
    if isinstance(value, bool):
        raise ValueError("boolean is not a source price or rate")
    try:
        result = Decimal(str(value))
    except DecimalException as exc:
        raise ValueError("invalid source decimal") from exc
    if not result.is_finite() or positive and result <= 0:
        raise ValueError("finite source value with the declared sign required")
    return result


def chart(spec, result, definition):
    """Retain exclusions; never infer a quote or refresh a zero-volume bar."""
    if result.get("status") == "no_data":
        if any(result.get(key, []) for key in ("ticks", "open", "high", "low", "close", "volume", "cost")):
            raise ValueError("no_data chart contains conflicting observations")
        return dict(status="SOURCE_NO_DATA", rows=0, actual_fills=None)
    query = parse_qs(urlsplit(spec["url"]).query)
    start, stop = (int(query[name][0]) for name in ("start_timestamp", "end_timestamp"))
    if query.get("resolution") != ["60"] or query["instrument_name"] != [definition["instrument_name"]]:
        raise ValueError("exact instrument/hourly source query required")
    expiry, created = (definition[key] for key in ("expiration_timestamp", "creation_timestamp"))
    value = chart_summary(result, expiry_ms=expiry, start_ms=start, end_ms=stop, step_ms=HOUR_MS)
    if value["outside_requested_range"] or any(t % HOUR_MS for t in result["ticks"]):
        raise ValueError("source chart lies outside registered hourly clock")
    valid, excluded = [], []
    for i, at in enumerate(result["ticks"]):
        reasons = []
        if at < created:
            reasons.append("BEFORE_ACTUAL_LISTING")
        if at >= expiry:
            reasons.append("AT_OR_AFTER_EXPIRY")
        if any(number(result[key][i]) <= 0 for key in ("open", "high", "low", "close")):
            reasons.append("NONPOSITIVE_SOURCE_PRICE")
        if number(result["volume"][i]) <= 0:
            reasons.append("NO_POSITIVE_TRADED_VOLUME_NOT_A_QUOTE")
        if reasons:
            excluded.append(dict(source_row=i, open_ms=at, reasons=reasons))
        else:
            valid.append(i)
    value.update(status="SOURCE_CHECKED_NOT_FINANCIAL_ADMITTED", eligible_observation_rows=len(valid),
        eligible_source_rows=valid, excluded_source_rows=excluded, actual_fills=None,
        available_clock="BAR_CLOSE_PLUS_DECLARED_MODELED_DELAY_NOT_OBSERVED",
        mark_role="TRADED_BAR_PRICE_NOT_VENUE_MARK", units="SOURCE_DEFINITION_REQUIRED")
    return value


def funding(spec, rows):
    query = parse_qs(urlsplit(spec["url"]).query)
    start, stop = (int(query[name][0]) for name in ("start_timestamp", "end_timestamp"))
    stamps = []
    for row in rows:
        stamp = row["timestamp"]
        if type(stamp) is not int or not start < stamp <= stop or stamp % HOUR_MS:
            raise ValueError("funding observation must close a registered source hour")
        for key in ("index_price", "prev_index_price"):
            number(row[key], positive=True)
        for key in ("interest_1h", "interest_8h"):
            number(row[key])
        stamps.append(stamp)
    if any(b <= a for a, b in zip(stamps, stamps[1:])):
        raise ValueError("unique chronological funding source required")
    return dict(status="SOURCE_RATES_NOT_CONTINUOUS_PAYMENT_TRUTH", rows=len(rows),
        expected_hours=(stop-start)//HOUR_MS, missing_hours=(stop-start)//HOUR_MS-len(rows),
        nonuniform_steps=sum(b-a != HOUR_MS for a, b in zip(stamps, stamps[1:])),
        first_end_ms=stamps[0] if stamps else None, last_end_ms=stamps[-1] if stamps else None,
        payment_clock="CONTINUOUS_ACCRUAL_AND_08_UTC_CASH_SETTLEMENT_NOT_RECONSTRUCTED_FROM_BARS",
        historical_available_at=None, actual_funding_payments=None)


def fixings(spec, result):
    query = parse_qs(urlsplit(spec["url"]).query)
    if query.get("index_name") != ["eth_usdc"]:
        raise ValueError("ETH/USD or other index cannot substitute for ETH/USDC fixing")
    output = {}
    for row in result["data"]:
        day, value = row["date"], number(row["delivery_price"], positive=True)
        date.fromisoformat(day)
        if day in output:
            raise ValueError("duplicate delivery date")
        output[day] = str(value)
    return output
