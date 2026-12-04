"""Cold semantic readback of the completed, bounded source collection."""
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import resource
import time
from urllib.parse import parse_qs, urlsplit

from . import family164_deribit as source
from .collection164_chain import usage
from .collection164_http import save
from .discovery_prior import previous_usage
from .discovery_readback import readback as discovery_readback
from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-4/attempt-001"
REGISTRY = ROOT/"docs/upgrades/q121-16-4/collection_readback_admission.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(plan):
    rows, count, size, pins = usage(ROOT, plan["previous_receipts"])
    old_plan = json.loads((ROOT/"docs/upgrades/q121-16-4/discovery_followup_plan.json").read_bytes())
    _, _, earlier = previous_usage(old_plan, ROOT)
    pins.update(earlier)
    discovery = discovery_readback()
    objects = {}
    for folder, name in (("discovery-01", "receipt.json"), ("discovery-02", "receipt.json")):
        receipt = LANE/folder/name
        pins[str(receipt.relative_to(ROOT))] = digest(receipt)
        values = json.loads(receipt.read_bytes())["objects"]
        for row in values:
            for suffix in (".body", ".json"):
                p = receipt.parent/(row["id"]+suffix)
                pins[str(p.relative_to(ROOT))] = digest(p)
            if digest(receipt.parent/(row["id"]+".body")) != row["body_sha256"]:
                raise ValueError("old discovery source body differs")
            objects[row["id"]] = (row, receipt.parent/(row["id"]+".body"))
    for ref in plan["previous_receipts"]:
        receipt = ROOT/ref["path"]
        for row in json.loads(receipt.read_bytes())["objects"]:
            if row["id"] in objects:
                raise ValueError("collection/discovery identity collision")
            objects[row["id"]] = (row, receipt.parent/(row["id"]+".body"))
    definitions, payloads, charts, funding, fixes, articles = {}, {}, {}, {}, {}, {}
    excluded = {}
    for name, (row, path) in objects.items():
        route = urlsplit(row["url"]).path
        if route.endswith((".zip", ".CHECKSUM")):
            continue
        body = json.loads(path.read_bytes(), parse_float=Decimal)
        payloads[name] = body
        if route.endswith("/get_instrument") and "result" in body:
            meta = body["result"]
            definitions[meta["instrument_name"]] = meta
    for name, body in payloads.items():
        row = objects[name][0];route = urlsplit(row["url"]).path
        if route.endswith("/get_tradingview_chart_data"):
            query = parse_qs(urlsplit(row["url"]).query)
            instrument = query["instrument_name"][0]
            if query.get("resolution") != ["60"]:
                excluded[name] = "DAILY_SOURCE_NOT_HOURLY_EXECUTION_OR_HEDGE_INPUT"
                continue
            if instrument not in definitions:
                charts[name] = dict(status="MISSING_EXACT_PRODUCT_DEFINITION", actual_fills=None)
            else:
                charts[name] = dict(instrument=instrument, **source.chart(row, body["result"], definitions[instrument]))
        elif route.endswith("/get_funding_rate_history"):
            funding[name] = source.funding(row, body["result"])
        elif route.endswith("/get_delivery_prices"):
            if parse_qs(urlsplit(row["url"]).query).get("index_name") != ["eth_usdc"]:
                excluded[name] = "WRONG_INDEX_CANNOT_SUBSTITUTE_FOR_ETH_USDC"
                continue
            for day, value in source.fixings(row, body["result"]).items():
                if day in fixes and Decimal(fixes[day]) != Decimal(value):
                    raise ValueError("conflicting official fixing revisions")
                fixes[day] = value
        elif "article" in body:
            a = body["article"]
            articles[name] = dict(title=a["title"], url=a["html_url"], created_at=a["created_at"],
                updated_at=a["updated_at"], raw_body_sha256=row["body_sha256"],
                role="RETRIEVED_RULE_NOT_HISTORICALLY_AVAILABLE_RULE_VINTAGE")
    fields = ("instrument_name", "kind", "instrument_type", "price_index", "base_currency", "quote_currency",
        "settlement_currency", "creation_timestamp", "expiration_timestamp", "contract_size", "min_trade_amount", "tick_size", "tick_size_steps", "strike")
    result = dict(schema="quantbt.q121164.source_manifest.v1", status="SOURCE_READBACK_NOT_FINANCIAL_ADMISSION",
        collection_requests=count, collection_body_bytes=size, all_requests_with_discovery=count+32,
        all_body_bytes_with_discovery=size+558326, remaining_collection_requests=192-count,
        prior_source_pins_verified=len(pins), definitions={k:json.loads(json.dumps({f:v[f]
            for f in fields if f in v}, default=str)) for k,v in definitions.items()}, charts=charts, funding=funding,
        excluded_source_objects=excluded,
        official_eth_usdc_fixings=fixes, official_articles=articles,
        original_discovery_status=discovery["status"], actual_fills=None, actual_closed_campaigns=None,
        contract_limits=["POST_EARLY_APRIL_2026_LINEAR_OPTION_PHYSICAL_FUTURE_THEN_CASH_NOT_SUPPORTED_AS_DIRECT_CASH",
            "JANUARY_CALL2500_NO_DATA_CANNOT_CERTIFY_THREE_PRE_APRIL_OPTION_CYCLES",
            "DERIBIT_CONTINUOUS_FUNDING_AND_DAILY_CASH_NOT_RECONSTRUCTED_FROM_HOURLY_RATE_FIELDS",
            "BAR_PRICES_NOT_BBO_OR_VENUE_MARKS", "RECEIPT_ISSUER_HISTORY_STILL_MISSING",
            "MODELED_RULE_FEE_CREDIT_AND_PUBLICATION_TERMS_NEED_RECIPE_ADMISSION"],
        network_requests=0, financial_executions=0, optimizer_attempts=0)
    return result, pins


def main():
    plan = json.loads(REGISTRY.read_bytes());output = LANE/"collection-readback-01"
    fs = os.statvfs(ROOT)
    if fs.f_bavail*fs.f_frsize < 5*1024**3+16*1024**2 or fs.f_favail < 10000:
        raise ValueError("cold readback resource admission failed")
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121-16-4-source-readback", command=[__file__]):
        output.mkdir()
        names = (Path(__file__), REGISTRY, ROOT/"tools/q121_runtime/family164_deribit.py")
        entry = {str(p.relative_to(ROOT)):digest(p) for p in names}
        save(output/"entry.json", dict(source_pins=entry, admission=plan))
        start = time.monotonic();error = None;pins = {};result = None
        try:
            result, pins = inspect(plan)
            save(output/"sources.json", result)
        except Exception as exc:
            error = dict(type=type(exc).__name__, message=str(exc))
        same = all(digest(ROOT/p) == value for p,value in {**entry, **pins}.items())
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        elapsed = time.monotonic()-start
        status = "PASS_SOURCE_SCOPE_ONLY" if error is None and same and peak <= plan["maximum_rss_bytes"] and elapsed <= plan["maximum_seconds"] else "FAIL_RETAINED"
        save(output/"receipt.json", dict(status=status, error=error, source_unchanged=same,
            seconds=elapsed, peak_rss_bytes=peak, protected_pins=pins,
            manifest_sha256=digest(output/"sources.json") if result else None,
            network_requests=0, financial_executions=0, optimizer_attempts=0))
        print(json.dumps(dict(status=status, error=error, protected_files=len(pins), seconds=elapsed,
            peak_rss_bytes=peak, financial_executions=0, network_requests=0)))
        return 0 if status == "PASS_SOURCE_SCOPE_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
