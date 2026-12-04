"""Cold source-feasibility readback; does not grant financial data rights."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-4/attempt-001/discovery-02"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc(milliseconds):
    return datetime.fromtimestamp(milliseconds/1000, timezone.utc).isoformat()


def chart_summary(result, *, expiry_ms=None, start_ms, end_ms, step_ms):
    """Count literal observations; no interpolation or fillability inference."""
    fields = ("ticks", "open", "high", "low", "close", "volume", "cost")
    if result.get("status") != "ok" or any(not isinstance(result.get(k), list) for k in fields):
        raise ValueError("chart is not an explicit supported observation array")
    ticks = result["ticks"]
    if (not ticks or any(len(result[k]) != len(ticks) for k in fields)
            or any(type(t) is not int for t in ticks)
            or any(b <= a for a, b in zip(ticks, ticks[1:]))):
        raise ValueError("chart columns or unique chronological ticks are invalid")
    for i in range(len(ticks)):
        values = [Decimal(str(result[k][i])) for k in fields[1:]]
        if any(not v.is_finite() or v < 0 for v in values):
            raise ValueError("chart has invalid nonnegative observation")
        opening, high, low, close, *_ = values
        if not low <= min(opening, close) <= max(opening, close) <= high:
            raise ValueError("chart OHLC is incoherent")
    before = [i for i, t in enumerate(ticks) if expiry_ms is None or t < expiry_ms]
    return dict(rows=len(ticks), first_open_utc=utc(ticks[0]), last_open_utc=utc(ticks[-1]),
        outside_requested_range=sum(t < start_ms or t > end_ms for t in ticks),
        nonuniform_steps=sum(b-a != step_ms for a, b in zip(ticks, ticks[1:])),
        strictly_preexpiry_rows=len(before), at_expiry_rows=sum(t == expiry_ms for t in ticks),
        after_expiry_rows=sum(expiry_ms is not None and t > expiry_ms for t in ticks),
        positive_volume_preexpiry_rows=sum(result["volume"][i] > 0 for i in before),
        zero_close_preexpiry_rows=sum(result["close"][i] == 0 for i in before),
        fillability="NOT_INFERRED_FROM_OHLC_OR_ZERO_VOLUME_BARS")


def readback():
    from urllib.parse import parse_qs, urlsplit

    receipt = json.loads((LANE/"receipt.json").read_bytes())
    entry = json.loads((LANE/"entry.json").read_bytes())
    if (receipt["status"] != "DISCOVERY_COMPLETE_NOT_DATA_ADMITTED"
            or receipt["round_request_count"] != 15 or receipt["request_count"] != 32
            or receipt["financial_executions"] or receipt["optimizer_attempts"]):
        raise ValueError("exact completed followup receipt required")
    for name, value in entry["source_pins"].items():
        if digest(ROOT/name) != value:
            raise ValueError(f"changed prior input: {name}")
    objects = {}
    for ordinal, row in enumerate(receipt["objects"], 18):
        path = LANE/(row["id"]+".body")
        if (row["request_ordinal"] != ordinal or row["status"] != "REQUEST_VERIFIED_COMPLETE_BODY"
                or digest(path) != row["body_sha256"] or path.stat().st_size != row["body_bytes"]
                or json.loads((LANE/(row["id"]+".json")).read_bytes()) != row):
            raise ValueError("response custody mismatch")
        objects[row["id"]] = json.loads(path.read_bytes(), parse_float=Decimal)
    if sum(r["body_bytes"] for r in receipt["objects"]) != receipt["round_response_body_bytes_read"]:
        raise ValueError("round body accounting mismatch")
    products, charts = {}, {}
    rows = {r["id"]: r for r in receipt["objects"]}
    dates = {"mar": "2026-03-27", "jun": "2026-06-26", "sep": "2026-09-25"}
    for month in dates:
        for kind in ("future", "call"):
            name = f"{kind}-{month}"
            meta = objects[name+"-metadata"]["result"]
            if meta["quote_currency"] != "USDC" or meta["settlement_currency"] != "USDC" or meta["price_index"] != "eth_usdc":
                raise ValueError("product numeraire/index differs; no stablecoin substitution")
            products[name] = {k: meta[k] for k in ("instrument_name", "kind", "instrument_type",
                "price_index", "quote_currency", "settlement_currency", "creation_timestamp",
                "expiration_timestamp", "contract_size", "min_trade_amount", "tick_size", "tick_size_steps")}
            products[name]["expiry_utc"] = utc(meta["expiration_timestamp"])
            query = parse_qs(urlsplit(rows[name+"-chart"]["url"]).query)
            charts[name] = chart_summary(objects[name+"-chart"]["result"],
                expiry_ms=meta["expiration_timestamp"], start_ms=int(query["start_timestamp"][0]),
                end_ms=int(query["end_timestamp"][0]), step_ms=3600000)
    fixing = objects["usdc-delivery-history"]["result"]
    prices = {r["date"]: str(r["delivery_price"]) for r in fixing["data"]}
    return dict(schema="quantbt.q121164.discovery_readback.v1", status="FEASIBILITY_ONLY_NOT_DATA_ADMITTED",
        receipt_sha256=digest(LANE/"receipt.json"), prior_pins_verified=len(entry["source_pins"]),
        source_files={str(Path(__file__).relative_to(ROOT)): digest(Path(__file__))},
        products=products, charts=charts,
        fixing=dict(index="eth_usdc", actual_records=len(prices), advertised_records=fixing["records_total"],
            first_date=min(prices), last_date=max(prices),
            requested_cycle_prices={d: prices.get(d) for d in dates.values()},
            historical_available_at=None, payment_clock=None),
        request_budget=dict(used=receipt["request_count"], remaining=0,
            body_bytes_read=receipt["response_body_bytes_read"], new_http_requests=0),
        financial_executions=0, optimizer_attempts=0,
        limits=["NO_EXECUTION_FROM_BAR_AT_OR_AFTER_EXPIRY", "NO_BBO_OR_FILL_TRUTH_FROM_CHART",
            "NO_ETH_USD_FIXING_SUBSTITUTION", "NO_HISTORICAL_RULE_OR_PAYMENT_CLOCK_INVENTION",
            "NO_PREMIUM_CONVENTION_CERTIFICATE_FROM_LINEAR_FLAG", "CAMPAIGN_RECIPE_ADMISSION_REQUIRED"])


def main():
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121-16-4-readback", command=[__file__]):
        result = readback()
        with (LANE/"sample-readback.json").open("x") as stream:
            json.dump(result, stream, indent=2, sort_keys=True, default=str, allow_nan=False)
            stream.write("\n")
        print(json.dumps({k: result[k] for k in ("status", "receipt_sha256", "request_budget")}))


if __name__ == "__main__":
    main()
