"""Recompute selected invariants from observed AG rows, without reading exp."""

from collections import Counter
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ready import require
from reconcile_346_349 import check_economics


def reconcile(n, p, x):
    if n == 346:
        check_economics(n, {**p, "edit": (p["bar"], p["symbol"])}, x)
        return "fees"
    if n == 347:
        check_economics(n, p, x)
        for key, when in (("parent_late_fill", 21), ("parent_t24_report", 24)):
            report = x[key]
            require(report[3:] == [when, when + p["feedback"], 2 - p["late"]], key)
        return "stop_lots"
    if n == 348:
        qty = 0
        cash = Fraction(1000)
        fee = Fraction(0)
        for count, price in x["fills"]:
            qty += count
            flow = Fraction(count) * Fraction(price)
            fee += abs(flow) / 256
            cash -= flow
        require(
            qty == 0 and x["fees"] == fee and cash - fee == x["equity"],
            "reversal ledger",
        )
        sign = p["side"]
        require(
            x["fills"][-1] == [2 * sign, 100 + (10 if p["gap"] else 7) * sign],
            "new anchor",
        )
        require(
            x["positions"][2] == (0 if p["pre_extreme"] >= 114 else 4 * sign),
            "old stop",
        )
        return "equity"
    if n == 349:
        check_economics(n, p, x)
        return "final_pos"
    if n == 350:
        invalid = p["term2_rx"] <= p["cutoff_ns"] and p["second_leaves"] > 0
        code = "PROTECTION_TERMINAL_REGRESSION" if invalid else None
        require(x["error_code"] == code, "terminal owner")
        if not invalid:
            state = (
                "TERMINAL" if p["sibling"] == "CANCELED" else "AWAITING_SIBLING_EFFECT"
            )
            require(
                (x["state"], x["remaining_lots"], x["filled_lots"]) == (state, 0, 4),
                "sibling",
            )
        return "error_code"
    if n == 351:
        sold = p["retry_depth"]
        require(sold == x["retry_fill_lots"] == 10 - x["pos"], "forced quantity")
        require(x["realized"] == sold * (67 - 100), "forced realized")
        require(
            x["cash_reserved"] == 0
            and x["cash"] == 298 + x["realized"] - 2 * int(sold > 0),
            "forced cash",
        )
        return "cash"
    if n == 352:
        entry, *exit_rows = x["fills"]
        require(entry == [100, 40] and sum(q for _, q in exit_rows) == 40, "partition")
        require(x["per_fill_fees"] == [p["charge"]] * len(x["fills"]), "fee per fill")
        net = sum((price - 100) * q for price, q in exit_rows) - sum(x["per_fill_fees"])
        require(x["cash"] == x["nav"] == 20000 + net, "bracket ledger")
        require(
            x["base_held"] == x["base_reserved"] == x["cash_reserved"] == 0,
            "unreleased",
        )
        # Original AG352 lacked fill IDs. Their ownership is checked in the integrated test.
        return "cash"
    if n == 353:
        closed = 1 + (p["final_at"] >= 33)
        proceeds = [
            112 * (3 + (p["fx_case"] == "price_only_50")),
            95 * (1 + (p["fx_case"] == "at_settlement_short")),
        ]
        for a, value in enumerate(proceeds):
            require(
                x[f"posting_{50 + a}_q"] == [value] and x[f"cash_a{a}"] == 999 + value,
                "conversion",
            )
        net = [v - 201 if a < closed else None for a, v in enumerate(proceeds)]
        require(
            x["reporting_net_counts"] == net and x["net_pnl"] == sum(net[:closed]),
            "attribution",
        )
        return "net_pnl"
    if n == 354:
        if "fixing_delay" in p:
            first = 180_000_000_020
            last = first + max(p["fixing_delay"], p["pay_offset"])
            require(
                x["eligible_lots"] == 10 and x["amount_count"] == -2, "funding lots"
            )
            require(
                x["last_view"] == [last, 6, 200 - 2 - 4 * 18]
                and x["bill_received_at"] == last,
                "receipt",
            )
            return "bill_received_at"
        require(
            x["orig_fix_rx"] == x["rev_fix_rx"] == 143_000_000_001 + p["fix_extra"],
            "fixing",
        )
        require(
            x["rev_corr_src_rx"]
            == x["rev_booked_rx"]
            == 240_000_000_040 + p["corr_extra"],
            "revision",
        )
        return "rev_booked_rx"
    require(n == 355 and x["working"] == 0, "unknown or still working")
    if "fix" in p:
        lots = 10 + 2 * (p["fix"] > 10)
        require(x["cash"] == x["nav"] == p["initial_cash"] - lots * p["side"], "bill")
        require(
            (x["im"], x["mm"], x["cancel_econ"], x["cancel_rx"]) == (240, 60, 18, 21),
            "gross",
        )
    else:
        qty = p["start"] + 2
        require(x["pos"] == qty * p["side"], "position")
        fx = Decimal(p["index"])
        if p["venue"] == "binance":
            # Tier on settlement notional, then convert to reporting units.
            mm = Decimal(min(qty, 3000)) * Decimal(".4") + max(qty - 3000, 0) * Decimal(
                ".5"
            )
            im = 10 * qty
        else:
            require(p["venue"] == "okx", "profile")
            mm = 13 * qty
            im = Decimal("1.3") * mm
        require(
            Decimal(str(x["mm"])) == mm * fx and Decimal(str(x["im"])) == im * fx,
            "tier",
        )
    return "im"


def review(rows):
    counts = Counter()
    seen = set()
    for row in rows:
        if row["tag"] != "ENGINE" or row["kind"] != "new":
            continue
        n = int(row["round"][2:])
        params, actual = row["params"], row["got"]
        key = (n, json.dumps(params, sort_keys=True))
        require(key not in seen, "repeated inputs")
        seen.add(key)
        field = reconcile(n, params, actual)
        changed = deepcopy(actual)
        changed[field] = "wrong" if field == "error_code" else changed[field] + 1
        try:
            reconcile(n, params, changed)
        except ValueError:
            counts[row["round"]] += 1
        else:
            raise ValueError(f"Undetected mutation {key}: {field}")
    expected = dict(
        zip(
            (f"AG{n}" for n in range(346, 356)),
            (24, 24, 72, 24, 24, 72, 48, 16, 32, 24),
            strict=True,
        )
    )
    require(counts == expected, "incomplete economic observations")
    return dict(
        checked=len(seen),
        mutations_detected=sum(counts.values()),
        by_round=dict(counts),
    )


if __name__ == "__main__":
    print(json.dumps(review(json.loads(Path(sys.argv[1]).read_bytes())), indent=2))
