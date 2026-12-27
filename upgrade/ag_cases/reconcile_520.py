"""Check the AG520 submitted pool observations using exact currency counts."""

from decimal import Decimal
import json
from pathlib import Path
import sys


def validate(p, g):
    mark = p["future_mark"]
    # Member 1 buys one at 100. The delayed IOC sells at 83 if still breached.
    held = int(mark == 100)
    wallets = [85 - 2 * 2, 24 - 2 - (1 - held) * (100 - 83 + 2)]
    assert g["balances"] == wallets
    if "volume" not in p:
        assert g["post_cut_inputs_differ"] is True
        return
    short = min(6, p["volume"] - 1 - 10)
    assert g["first_bar"] == {"29": 1, "100": 10, "31": short}
    assert sum(g["first_bar"].values()) == p["volume"]
    assert g["positions"] == {"0_long": 10, "0_short": -short, "1_long": held}
    upl = (mark - 100) * (10 + held) + (110 - mark) * short
    collateral = 2 * (sum(wallets) + upl)
    mm = Decimal(2 * mark * (10 + short + held)) / 100
    assert g["pool_collateral"] == collateral
    assert Decimal(str(g["pool_shortfall"])) == max(0, mm - collateral)


def review(rows):
    if not __debug__:
        raise RuntimeError("Assertions required")
    combinations = set()
    altered = 0
    for row in rows:
        p, g = row["params"], row["got"]
        if "future_mark" not in p:
            continue
        validate(p, g)
        combinations.add((p["feedback"], p["future_mark"], p.get("volume")))
        for field in ("balances", "pool_collateral", "pool_shortfall", "first_bar"):
            if field not in g:
                continue
            corrupted = dict(g)
            if field == "balances":
                corrupted[field] = [g[field][0] + 1, g[field][1]]
            elif field == "first_bar":
                corrupted[field] = {**g[field], "31": g[field]["31"] + 1}
            else:
                corrupted[field] += 1
            try:
                validate(p, corrupted)
            except AssertionError:
                altered += 1
            else:
                raise AssertionError((row["test_id"], field))
    assert len(combinations) == 12 and altered == 36
    return dict(combinations=len(combinations), detected=altered)


if __name__ == "__main__":
    print(json.dumps(review(json.loads(Path(sys.argv[1]).read_bytes()))))
