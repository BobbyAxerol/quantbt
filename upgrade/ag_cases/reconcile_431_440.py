"""Reprice AG431–440 from their inputs, with separate reader and calendar limits."""

from decimal import Decimal
from fractions import Fraction
import json
import math

from reconcile_401_405 import _episodes
from reconcile_406_420 import cross


def stop(p):
    s = p["side"]
    qty = p["cap_rec"]
    base, gap, rebound, rest = [
        (100 + s * d) * (32 + s * direction) / 32
        for d, direction in [(0, 1), (-9, -1), (p["rec_delta"], -1), (0, -1)]
    ]
    child = "owned-v2-ebf8a7fd8dcbc1aad8269c4d-sl"
    trades = [
        ["base", 5 * s, base],
        [child, -2 * s, gap],
        [child, -qty * s, rebound],
        [child, (qty - 3) * s, rest],
    ]
    fees = sum(abs(q) * px for _, q, px in trades) / 256
    return dict(
        fills=trades,
        triggers=[child],
        tp_filled=False,
        final_pos=0,
        fees=fees,
        equity=1000 - sum(q * px for _, q, px in trades) - fees,
    )


def amendment(p):
    changed = p["case"] == "accepted" and 3 < p["same_time_quote"]
    price = 53 if changed else 49
    pnl = 50 + 49 + price - 300
    return dict(
        fills=[
            [101, 0, 5, 4, "100"],
            [102, 1, 7, -1, "100"],
            [103, 0, 11, -1, "50"],
            [103, 0, 14, -1, "49"],
            [103, 0, 18 if changed else 16, -1, str(price)],
        ],
        positions=[[0, 1, pnl], [1, -1, 0]],
        cash_0_1=[218 - 40 + pnl - 4, 0, 0, 0],
        fees=[[1, 1]] * 5,
        amend_report=[
            1 + changed,
            "Amended" if changed else "Rejected",
            ["16", "16", str(p["ack_recv"])],
        ],
    )


def joint(p):
    d = p["d"]
    equity = 200 - 8 * d
    # Open is already terminal at equality. On the first leg one
    # instrument moves and maintenance rises (H first) or falls (L first).
    high = p["path"] == "OHLC"
    hit = equity <= 8
    if not hit and p["wick"]:
        distance = Fraction((equity - 8) * 100, 404 if high else 396)
        assert distance <= p["wick"]
        hit = True
        equity = float(equity - 4 * distance)
    return dict(
        liquidated=hit,
        liq_bar=2 if hit else -1,
        eq_bar2=equity,
        final_eq=equity if hit else 200,
        fill_count=4 if hit else 2,
        audit_passed=True,
    )


def predict(n, p):
    if n == 403:
        return _episodes(p)
    if n == 406:
        return cross(p)
    if n == 431:
        old = 20_000_000_000 <= p["offset_ns"] * (p["high"] - 100)
        assert old == p["old_hit"]
        return dict(
            fill=[1 if old else 2, 101, 1, 180000000000, 180000000000, 180000000020],
            quote_bal=[20101] + [0] * 6,
            base_bal=[0] * 7,
            pre_receipt_cash=[20000],
            callback_cash_causal=True,
        )
    if n == 432:
        return stop(p)
    if n == 433:
        return amendment(p)
    if n == 434:
        bill = 1000 * Decimal(p["rate"])
        assert bill == p["bill"]
        q = min(4, p["depth"]) if 100 * (200 - bill - 190) < 810 else 0
        return dict(
            funding_amount=-bill,
            red_lots=q,
            terminal_lots=10 - q,
            cash_avail=200 - bill - 18 * q,
        )
    if n == 435:
        spent = 1 + 99 * p["first"] + 89 * (4 - p["first"])
        hold = 0 if p["terminal"] else 96
        return dict(
            cash=[10000 - spent - hold, hold],
            lots=4,
            nav=10400 - spent,
            correction_count=1,
        )
    if n == 436:
        if p["fee"] and p["when"] == 10:
            return dict(outcome="accepted", balances=[211, 0, 0])
        if p["fee"] and p["when"] > 10:
            return dict(
                balances=[211, 0, 1] if p["correct"] else [105, 0, 2],
                correction_count=0,
            )
        return dict(balances=[211, 0, 1 - p["fee"]], correction_count=int(p["correct"]))
    if n == 437:
        closed = p["horizon"] >= 28
        return dict(
            net_91=18,
            net_92=90 + p["p2"] - 200 - 3 if closed else None,
            term_91=18,
            term_92=28 if closed else None,
            has_receipt_pending_92=not closed,
            closed_count=1 + closed,
            allocated_fee=2 + 3 * closed,
        )
    if n == 438:
        blocked = int(1000 * p["stale_weight"] / 100 != 1)
        price = p["last_b_px"]
        return dict(
            pos_a=[0, 1, 1, 0],
            pos_b=[0, 1, blocked, 0],
            prefix_eq=[1000] * 3,
            final_eq=1000 + blocked * (price - 100),
            turnover=[0, 200, 100 * (1 - blocked), 100 + price * blocked],
        )
    if n == 439:
        return joint(p)
    assert n == 440
    if "kind" in p:
        q = 2 * int(p["flag"]) if p["kind"] == "fill_first" else 2 - int(p["flag"])
        return [q, "financial:7:0:1" if q else None]
    return dict(
        same_result_id=True,
        same_pages_id=True,
        gross_pnl=16,
        allocated_fee=0.12,
        net_pnl=15.88,
        exec_at_report=0,
    )


def match(n, actual, expected):
    if n == 433:
        # The JSON trace encodes native clock scalars as decimal strings.
        rev, status, at = actual["amend_report"]
        assert all(type(x) in (int, str) and str(x).isdigit() for x in at)
        actual = dict(actual, amend_report=[rev, status, list(map(str, at))])
    if n != 439:
        return actual == expected
    return actual.keys() == expected.keys() and all(
        math.isclose(actual[k], v, abs_tol=1e-11, rel_tol=0)
        if k in ("eq_bar2", "final_eq")
        else actual[k] == v
        for k, v in expected.items()
    )


def review(number, rows):
    if number == 403:
        detail = [r for r in rows if "detail" in r]
        assert len(detail) == 2 and all(
            r["params"]["status"] == "VERIFIED" and r["detail"] == [[0, -10], [1, -10]]
            for r in detail
        )
    if number == 406:
        assert {
            r["params"]["guard"]: r["rejected_layer"]
            for r in rows
            if "rejected_layer" in r
        } == {
            "manifest_boundary_t_vs_t1": "ContractError:POINT_RISK_GRID",
            "missing_mark": "ContractError:BAR1M_RISK_CAUSAL_ORDER",
            "stale_mark": "ValueError:BAR1M_RISK_PRICE_COVERAGE",
        }
    seen = set()
    for r in rows:
        if "got" not in r:
            continue
        expected = predict(number, r["params"])
        if not match(number, r["got"], expected) or (
            "exp" in r and not match(number, r["exp"], expected)
        ):
            raise ValueError((number, r["params"], r["got"], expected))
        altered = r["got"].copy()
        if isinstance(altered, list):
            altered[0] += 1
        else:
            del altered[next(iter(expected))]
        if match(number, altered, expected):
            raise ValueError("undetected mutation")
        seen.add(json.dumps(r["params"], sort_keys=True))
    assert (
        len(seen)
        == {
            403: 6,
            406: 8,
            431: 12,
            432: 64,
            433: 16,
            434: 18,
            435: 24,
            436: 12,
            437: 18,
            438: 16,
            439: 24,
            440: 10,
        }[number]
    )
    return len(seen)
