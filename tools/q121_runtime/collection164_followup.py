"""Finite public-source continuation; source availability is not fill truth."""
from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import urlencode


def ms(value):
    return int(datetime.fromisoformat(value).replace(tzinfo=timezone.utc).timestamp())*1000


def obj(identifier, host, path, query, cap=262144, purpose="EXACT_SOURCE_PREREQUISITE", parent=None):
    row = dict(id=identifier, url=f"https://{host}{path}?{urlencode(query)}", maximum_bytes=cap, purpose=purpose)
    if parent is not None:
        row["derived_from"] = parent
    return row


def deribit(identifier, endpoint, query, cap=262144, parent=None):
    return obj(identifier, "www.deribit.com", "/api/v2/public/"+endpoint, query, cap, parent=parent)


def rpc(session, spec):
    record, body = session.fetch(spec)
    if record["status"] != "COMPLETE":
        return None, dict(id=spec["id"], status=record["status"])
    import json
    value = json.loads(body, parse_float=Decimal)
    if value.get("testnet") is True or "error" in value or "result" not in value:
        return None, dict(id=spec["id"], status="SOURCE_RPC_REJECTED", error=value.get("error"))
    return value["result"], dict(id=spec["id"], status="SOURCE_BODY_AVAILABLE_NOT_DATA_ADMITTED")


def collect_deribit(session):
    result = []
    for offset in (100, 200):
        data, row = rpc(session, deribit(f"fixing-page-{offset}", "get_delivery_prices",
            dict(index_name="eth_usdc", offset=offset, count=100), 65536))
        if data is not None:
            rows = data["data"]
            row.update(records=len(rows), prices={r["date"]: str(r["delivery_price"]) for r in rows},
                historical_publication="NOT_SUPPLIED", payment_clock="NOT_SUPPLIED")
        result.append(row)
    windows = {"mar": ("2026-03-20T08:00:00", "2026-03-28T08:00:00"),
        "jun": ("2026-06-19T08:00:00", "2026-06-27T08:00:00"),
        "sep": ("2026-09-18T08:00:00", "2026-09-26T08:00:00")}
    for key, (start, stop) in windows.items():
        query = dict(instrument_name="ETH_USDC-PERPETUAL", start_timestamp=ms(start), end_timestamp=ms(stop))
        for kind, route in (("chart", "get_tradingview_chart_data"), ("funding", "get_funding_rate_history")):
            values = dict(query, resolution="60") if kind == "chart" else query
            data, row = rpc(session, deribit(f"hedge-{key}-{kind}", route, values, 524288))
            if data is not None:
                row.update(records=len(data.get("ticks", [])) if isinstance(data, dict) else len(data),
                    source_fields=sorted(data) if isinstance(data, dict) else sorted(data[0]) if data else [],
                    funding_payment_law="NOT_ADMITTED_FROM_FIELD_NAME")
            result.append(row)
    data, row = rpc(session, deribit("far-sep-during-jun", "get_tradingview_chart_data",
        dict(instrument_name="ETH_USDC-25SEP26", start_timestamp=ms(windows["jun"][0]),
             end_timestamp=ms(windows["jun"][1]), resolution="60")))
    if data is not None:
        row.update(records=len(data.get("ticks", [])), chart_status=data.get("status"))
    result.append(row)
    far, row = rpc(session, deribit("far-dec-definition", "get_instrument",
        dict(instrument_name="ETH_USDC-25DEC26"), 65536))
    if far is not None:
        row.update(instrument=far["instrument_name"], creation_timestamp=far["creation_timestamp"],
            expiration_timestamp=far["expiration_timestamp"], index=far["price_index"])
    result.append(row)
    if far is not None and far["creation_timestamp"] <= ms(windows["sep"][0]):
        data, row = rpc(session, deribit("far-dec-during-sep", "get_tradingview_chart_data",
            dict(instrument_name=far["instrument_name"], start_timestamp=ms(windows["sep"][0]),
                 end_timestamp=ms(windows["sep"][1]), resolution="60"), parent="far-dec-definition"))
        if data is not None:
            row.update(records=len(data.get("ticks", [])), chart_status=data.get("status"))
        result.append(row)
    # A predeclared source-feasibility alternative for the impossible March/June
    # overlap, not an outcome-selected trading cycle or approved new campaign.
    near, row = rpc(session, deribit("near-nov-definition", "get_instrument",
        dict(instrument_name="ETH_USDC-8NOV26"), 65536))
    if near is not None:
        row.update(instrument=near["instrument_name"], creation_timestamp=near["creation_timestamp"],
            expiration_timestamp=near["expiration_timestamp"])
    result.append(row)
    start, stop = ms("2026-11-01T08:00:00"), ms("2026-11-08T20:00:00")
    if far is not None and near is not None:
        listed = max(far["creation_timestamp"], near["creation_timestamp"])
        start = max(start, (listed//3600000+1)*3600000)
    if (far is not None and near is not None and start < near["expiration_timestamp"] < far["expiration_timestamp"]
            and start < stop):
        for key, meta in (("near", near), ("far", far)):
            data, row = rpc(session, deribit(f"{key}-nov-overlap-chart", "get_tradingview_chart_data",
                dict(instrument_name=meta["instrument_name"], start_timestamp=start,
                    end_timestamp=stop, resolution="60"), parent=f"{key}-nov-definition" if key == "near" else "far-dec-definition"))
            if data is not None:
                row.update(records=len(data.get("ticks", [])), chart_status=data.get("status"))
            result.append(row)
    return result


def collect_okx(session):
    import json
    start, cursor, result = ms("2022-01-01T00:00:00"), ms("2024-01-01T00:00:00"), []
    for page in range(1, 10):
        spec = obj(f"okx-daily-{page:02}", "www.okx.com", "/api/v5/market/history-candles",
            dict(instId="ETH-USDT", bar="1Dutc", after=cursor, limit=100), 65536,
            parent=f"okx-daily-{page-1:02}" if page > 1 else None)
        record, body = session.fetch(spec)
        if record["status"] != "COMPLETE":
            result.append(dict(id=spec["id"], status=record["status"]));break
        value = json.loads(body)
        rows = value.get("data", [])
        if value.get("code") != "0" or not rows:
            result.append(dict(id=spec["id"], status="SOURCE_PAGE_EMPTY_OR_REJECTED"));break
        stamps = [int(r[0]) for r in rows]
        if (len(set(stamps)) != len(stamps) or min(stamps) >= cursor
                or any(t >= cursor or t % 86400000 for t in stamps)
                or any(len(r) != 9 or r[8] != "1" for r in rows)):
            raise ValueError("OKX page lacks strict confirmed UTC-day progress")
        result.append(dict(id=spec["id"], status="CONFIRMED_SOURCE_DAYS_NOT_EXECUTION",
            records=len(rows), first_open_ms=min(stamps), last_open_ms=max(stamps)))
        cursor = min(stamps)
        if cursor <= start:
            break
    return result


def collect_conventions(session):
    import json
    result, seen = [], set()
    for topic, query in (("option", "linear USDC options"), ("delivery", "delivery price settlement")):
        spec = obj(f"convention-{topic}-search", "support.deribit.com",
            "/api/v2/help_center/articles/search.json", dict(query=query, per_page=10, locale="en-us"), 524288)
        record, body = session.fetch(spec)
        if record["status"] != "COMPLETE":
            result.append(dict(id=spec["id"], status=record["status"]));continue
        value = json.loads(body)
        rows = sorted(value.get("results", []), key=lambda r: int(r["id"]))
        result.append(dict(id=spec["id"], status="SOURCE_DOCUMENT_SEARCH", results=len(rows)))
        fetched = 0
        for article in rows:
            identifier = int(article["id"])
            if identifier in seen:
                continue
            seen.add(identifier)
            record, body = session.fetch(obj(f"convention-article-{identifier}", "support.deribit.com",
                f"/api/v2/help_center/en-us/articles/{identifier}.json", {}, 524288, parent=spec["id"]))
            result.append(dict(id=record["id"], status=record["status"], title=article.get("title")))
            fetched += 1
            if fetched == 3:
                break
    return result
