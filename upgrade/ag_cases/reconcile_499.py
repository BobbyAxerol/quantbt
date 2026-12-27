"""Reconcile split entry and single-child exit, keeping the integer prefix scoped."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reconcile_476_485 import compare


def review(number, rows):
    assert number == 499 and len(rows) == len({r["test_id"] for r in rows}) == 20
    for row in rows:
        assert row["round"] == "AG499"
        p = row["params"]
        if "guard" in p:
            field = {
                "zero_trail_distance": "value",
                "nonpositive_obs_price": "price_ticks",
            }[p["guard"]]
            expected = dict(
                error_type="ValueError",
                error_msg=f"{field} must be in [1, 9223372036854775807]",
            )
        else:
            side, clip = p["side"], p["clip"]
            assert side in (-1, 1) and clip in (1, 2, 4)
            rest = 5 - clip
            fills = [
                [4, clip, 100],
                [5, rest, 100 + 2 * side],
                [11, rest, 100 + 8 * side],
            ]
            if "rec_alt" in p:
                # The historical reader truncates NAV before export. This
                # fingerprint checks the packet, not unrounded prefix equity.
                assert clip == 2 and row["clock"]["horizon"] == 11
                expected = dict(
                    fills=fills, nav=20017, mutation_diff="root[2][1]: 4 != 3"
                )
            elif "retouch_at_13" in p:
                assert row["clock"]["acks"] == [[100, 2, 5], [101, 10, 13]]
                fills.append([13, clip, 100 + 10 * side])
                inflow = sum(q * p for _, q, p in fills[2:])
                outflow = sum(q * p for _, q, p in fills[:2])
                expected = dict(
                    fills=fills,
                    exit_order_ids=[101],
                    nav=20000 + side * (inflow - outflow),
                )
            else:
                assert clip == 1 and p["cut"] == 10
                expected = dict(nav=20000 + rest * (8 - 2) + clip * 19)
        compare(row["got"], expected)
    return len(rows)
