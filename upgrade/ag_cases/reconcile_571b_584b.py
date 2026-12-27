"""Reconstruct AG supplements using inputs rather than reported fills or NAV."""

from decimal import Decimal as D, ROUND_HALF_UP
import json

from reconcile_536_542 import _leaves, _mutate
from reconcile_543_545 import validate


def amendment(p):
    bad = p["with_bad_first"]
    if "bad_total" in p:
        if bad:
            assert 0 < p["bad_total"] < 6
        return dict(
            fills=[[12, 101, 6], [12, 101, 1], [14, 101, 2]],
            fees=[1] * 3,
            nav=21000 + 9 - 3,
            rev12=2 + int(bad),
            n_rej=int(bad),
        )
    reduce = "qty_valid" in p
    if bad:
        minimum = 1 if reduce else 10
        assert int(10 * D(str(p["qty_bad"]))) < minimum
    codes = [4] if bad else []
    if not reduce:
        return dict(
            fills=[[2.0, 100.0], [-1.0, 101.0], [-1.2, 101.0]], reject_codes=codes
        )
    qty = int(10 * D(str(p["qty_valid"]))) / D(10)
    last = 102 if p["clock"] == "V4" else 101
    fills = [(D(2), 100), (D(-1), 101), (-qty, 101), (qty - 1, last)]
    gross = -sum(n * px for n, px in fills)
    fee = sum(abs(n) * px for n, px in fills) / 512
    net = float((gross - fee).quantize(D("0.000000001"), rounding=ROUND_HALF_UP))
    return dict(
        fills=[[float(q), float(px)] for q, px in fills],
        gross_pnl=float(gross),
        net_pnl=net,
        eq_delta=net,
        reject_codes=codes,
    )


def delivery(p):
    latency = p.get("feedback_latency_ns", 4)
    fills = [[12, 101, 6]]
    times = [max(8 + latency, p.get("recv1", 8))]
    if p["style"] == "ioc":
        fills.append([15, 99, 1])
        times.append(8 + latency)
    amend = p.get("edit", "amend") == "amend"
    fills.extend([[12 if amend else 14, 101, 1], [14, 101, 1 + int(amend)]])
    times.extend([12 + latency, 13 + latency])
    got = dict(
        fills=fills,
        fill_recvs=times,
        nav=21000 + sum(q * (px - 100) - 1 for _, px, q in fills),
    )
    if "recv1" in p:
        got["held0"] = 0
    return got


def fifo(p):
    if "cut" in p:
        return dict(fills=[[14, 101, 2]], nav=21002)
    fee = p["fee"]
    mode = p["mode"]
    reports = []
    if mode != "none":
        reports.append([9, 7, 12])
    if mode == "shrink_then_regrow":
        reports.append([9, 10, 15])
    # Growth loses priority even if the capacity is removed again before the print.
    grew = bool(reports) and p["demand"] * (1 + fee) > 4
    peer = 2 // (1 + fee) if grew else 0
    fills = [[oid, 101, n] for oid, n in ((14, peer), (12, 2 - peer)) if n]
    base = 4 * (1 + fee) + 4 + 2
    nav = 20000 + 100 * base + sum((px - 100) * n - 100 * fee for _, px, n in fills)
    return dict(fills=fills, reps10=reports, fees=[fee] * len(fills), nav=nav)


def identity(p):
    mismatch = "AMEND_EFFECT_MISMATCH"
    if "symbol_match" in p:
        return dict(
            pre_none=True, at_25="None" if p["symbol_match"] == "same" else mismatch
        )
    assert p["target_symbol"] != p["other_symbol"]
    return dict(pre_cross_none=True, code=mismatch, same_accepted=True)


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    calc, n = {
        "571b": (amendment, 44),
        "574b": (delivery, 24),
        "582b": (fifo, 28),
        "584b": (identity, 24),
    }[i]
    params = set()
    checked = changes = 0
    for r in rows:
        p = r["params"]
        if "_h1" not in r["test_id"] and "bad_total" not in p:
            continue
        checked += 1
        key = p.copy()
        if p.get("with_bad_first") is False:
            key.pop("qty_bad", None)
            key.pop("bad_total", None)
        params.add(json.dumps(key, sort_keys=True))
        got = calc(p)
        fills = got.get("fills", [])
        units = 0 if i == "571b" and "bad_total" not in p else 2
        expect = dict(
            got=got,
            fills=fills,
            raw_row_count=len(fills),
            raw_total_lots=sum(abs(x[units]) for x in fills),
        )
        actual = {k: r[k] for k in expect}
        validate(expect, actual)
        for path, _ in _leaves(actual):
            try:
                validate(expect, _mutate(actual, path))
            except ValueError as error:
                assert error.args == (path,)
                changes += 1
            else:
                raise AssertionError(path)
    assert checked == n
    return dict(rows=n, changes_detected=changes, active_parameter_sets=len(params))
