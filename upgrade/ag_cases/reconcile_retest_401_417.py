"""Independent attempt-002 checks. Guards and partial profiles are separate from trace counts."""

from decimal import Decimal
import json

from reconcile_401_405 import _episodes, _hedge, _pool, _resolution, _wallet
from reconcile_406_420 import cross, gap, manual, receipt


def ordered(p):
    # An activated stop needs the next price visit. Exactly at the high
    # this is one tick DOWN. A trigger below the high still sees an uptick.
    high = 125
    trigger = 110 + p["short_stop"]
    if trigger <= high:
        price = trigger + (1 if trigger < high else -1)
        assert price <= 110 + p["fixed_stop_limit"]
        cover = 5
    else:
        cover, price = 2, 110 - 7
    tp = p["path"] == "OHLC"
    fills = [
        [100, 1, 10, 100],
        [101, -1, 4, 107] if tp else [101, -1, 10, 79],
        [200, -1, 5, 110],
        [201, 1, cover, price],
    ]
    if tp:
        fills.append([102, -1, 6, 79])
    long = sum(q * (px - 100) for oid, _, q, px in fills if oid in (101, 102))
    short = cover * (110 - price)
    fees = [2] * len(fills)
    cash = 1000 + long + short - sum(fees)
    return dict(
        ordered_fills=fills,
        long_lineage_ok=True,
        short_lineage_ok=True,
        terminal_positions=[["long", 0, long], ["short", cover - 5, short]],
        fee_counts=fees,
        cash_avail=cash,
        cash_from_postings=cash,
        restore_ok=True,
    )


def forecast(i, p):
    if i == 401:
        result = _pool(p)
        loss = max(0, int(result["pool_nav"]) - int(result["scenario_nav"]))
        result["mm"] = str(Decimal(loss) / 10)
        return result
    if i == 402 and "tp_px" in p:
        take, close = p["tp_px"], p["cover_px"]
        realized = 2 * (take - 100) + close - 100
        return dict(
            fills=[[31, 110, 6], [32, take, 2], [100, 100, 10], [101, close, 1]],
            audit_distances=[[take - 100, False], [close - 100, True]],
            positions=[["long", 7, realized], ["short", -6, 0]],
            cash_avail=1000 + realized - 8,
            fees=[2] * 4,
        )
    if i == 404 and "w3_rate" in p:
        base = _wallet({"reverse": False})
        delta = 6 - int(Decimal(p["w3_rate"]) * 600)
        balances = base["wallets"]
        balances["1:3"] += delta
        return dict(
            wallets=balances,
            payments=[-9, 11, -6 + delta],
            pool_nav=str(int(base["pool_nav"]) + 4 * delta),
        )
    if i == 407 and "mode" in p:
        rows = (
            [[401, 2, 62]]
            if p["mode"] == "single_2at62"
            else [[401, 1, 61], [402, 1, 63]]
        )
        assert sum(q * px for _, q, px in rows) == p["notional"]
        return dict(
            fills=rows,
            fee_sum=100 * (4 + len(rows)),
            nav_exact=str(10 + p["notional"] - 120 - len(rows)),
        )
    if i == 409 and "pair" in p:
        a, b = p["long"] - 2, p["short"]
        exposure = (abs(a) + abs(b)) * 105
        return dict(
            sides=[["long", a], ["short", b]],
            net=a + b,
            im=exposure / 20,
            mm=exposure / 100,
            restore_eq=True,
        )
    if i == 417 and "route" in p:
        first = int(p["tif"] == "IOC" and p["open_offset"] >= -5)
        second = min(2 - first, p["cap_after"])
        fills = [["entry", 2, 100]] + [["stop", 1, 95]] * first
        if second:
            fills.append(["peer", second, 104])
        fees = sum(q * px for _, q, px in fills) / 128
        return dict(
            fills=fills,
            stop_working=0,
            final_pos=2 - first - second,
            fees=fees,
            equity=1000 - 5 * first + 4 * second - fees,
        )
    return {
        402: _hedge,
        403: _episodes,
        404: _wallet,
        405: _resolution,
        406: cross,
        407: manual,
        409: receipt,
        414: ordered,
        417: gap,
    }[i](p)


def review(number, rows):
    if number == 403:
        partial = [
            r["detail"] for r in rows if r.get("params", {}).get("status") == "PARTIAL"
        ]
        assert len(partial) == 2 and all(
            x.startswith(
                "ContractError: BAR1M_FUNDING_SOURCE: funding: funding source rows must have distinct identities"
            )
            for x in partial
        )
    if number == 406:
        layers = {
            r["params"]["guard"]: r["rejected_layer"].split(":")[:2]
            for r in rows
            if "rejected_layer" in r
        }
        assert layers == {
            "manifest_boundary_t_vs_t1": ["ContractError", "POINT_RISK_GRID"],
            "missing_mark": ["ContractError", "BAR1M_RISK_CAUSAL_ORDER"],
            "stale_mark": ["ValueError", "BAR1M_RISK_PRICE_COVERAGE"],
        }
    seen = set()
    for r in rows:
        if "got" not in r:
            continue
        predicted = forecast(number, r["params"])
        if predicted != r["got"] or predicted != r["exp"]:
            raise ValueError((r["test_id"], predicted, r["got"]))
        token = json.dumps(r["params"], sort_keys=True)
        if token in seen:
            raise ValueError("repeated input")
        seen.add(token)
        key = next(k for k, v in predicted.items() if isinstance(v, (dict, list)) and v)
        corrupt = dict(r["got"])
        if isinstance(corrupt[key], list):
            corrupt[key] = corrupt[key][:-1]
        else:
            corrupt[key] = dict(list(corrupt[key].items())[:-1])
        if corrupt == predicted:
            raise ValueError("missing row undetected")
    count = {
        401: 20,
        402: 12,
        403: 6,
        404: 12,
        405: 6,
        406: 8,
        407: 18,
        409: 6,
        414: 12,
        417: 72,
    }[number]
    if len(seen) != count:
        raise ValueError((number, len(seen), count))
    return count
