"""AG497. Compare the combined trigger and limit fixture at the next Open."""

from fractions import Fraction
from math import ceil, floor


def review(number, rows):
    assert number == 497 and len(rows) == len({r["test_id"] for r in rows}) == 28
    for r in rows:
        assert r["round"] == "AG497"
        p = r["params"]
        if "guard" in p:
            err, msg = {
                "nonexact_fraction": (
                    "ValueError",
                    'financial order session: InvalidInput("MODELED_BAR_PATH_EXECUTION_TERMINAL")',
                ),
                "zero_fraction": (
                    "ContractError",
                    "INVALID_COUNT: numerator: expected a strictly positive count; Correct the declared inputs or request a supported contract",
                ),
            }[p["guard"]]
            assert r["got"] == dict(error_type=err, error_msg=msg)
            continue
        fills = [[100, 88, 3, 180000000000]]
        expected = dict(fills=fills)
        if "depth" in p:
            fills.append([101, p["second"], -p["depth"], 240000000000])
        elif "wick_after" in p:
            fills.append([101, 85, -3, 240000000000])
            expected.update(exit_count=1, mutation_diff="root[1][1]: 84 != 85")
        else:
            rule = {"ceiling": ceil, "floor": floor}[p["rounding"]]
            level = rule(Fraction(88 * 965, 1000))
            assert p["stop_limit"] == level
            price = p["bar1_open"]
            lots = 2 if price >= level else 0
            if lots:
                fills.append([101, price, -lots, 240000000000])
            cash = 20000 - sum(px * size for _, px, size, _ in fills)
            expected.update(base=3 - lots, cash=cash, nav=cash + (3 - lots) * 100)
        assert r["got"] == expected
    return len(rows)
