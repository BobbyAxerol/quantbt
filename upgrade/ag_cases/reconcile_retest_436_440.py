"""Independent count, timing and lot oracles for the three second submissions."""

import json
from decimal import Decimal


def _expect(n, p):
    if n == 436:
        # Buy 99 precedes the sale at the tie. A rejected revision keeps
        # the unadjusted sale, a rejected original never posts its proceeds.
        late = p["when"] > 10 and p["fee"]
        sale = int(not late or p["correct"])
        return dict(
            balances=[204 - 99 + 106 * sale, 0, 2 - sale - (0 if late else p["fee"])],
            correction_count=int(p["correct"] and not late),
        )
    if n == 438:
        step = Decimal(str(p.get("qty_step", 1)))
        target = (
            Decimal(str(p.get("w_a", p.get("stale_weight"))))
            * 1000
            // (100 * step)
            * step
        )
        hold = int(target != 1)
        px = p.get("last_b_px", 120)
        result = dict(
            pos_a=[0, 1, 1, 0], pos_b=[0, 1, hold, 0], final_eq=1000 + hold * (px - 100)
        )
        if "col_order" in p:
            result.update(
                prefix_eq=[1000] * 3,
                turnover=[0, 200, 100 * (1 - hold), 100 + hold * px],
            )
        return result
    assert n == 440
    if "kind" in p:
        # A fill adds two lots, the correction removes one.
        lots = 2 * p["flag"] if p["kind"] == "fill_first" else 2 - p["flag"]
        return [lots, "financial:7:0:1" if lots else None]
    assert p["available_at"] == 25 and p["received_at"] == 25 + p["delta"] >= 25
    return dict(
        same_result_id=True,
        same_pages_id=True,
        net_count=16 * 100 - 12,
        funding_count=-17,
        membership="ACTUAL_DISPATCH_OBSERVED_OPENING_OPERATION_RIGHTS",
        received_at=25 + p["delta"],
        exec_at_report=0,
    )


def review(number, rows):
    seen = set()
    for r in rows:
        if "outcome" in r:
            assert number == 438 and r["outcome"] == "INNER_JOIN_LEN_3"
        if "got" not in r:
            continue
        p = r["params"]
        expected = _expect(number, p)
        assert r["got"] == r["exp"] == expected, (number, p, expected, r["got"])
        altered = expected.copy()
        if isinstance(altered, list):
            altered[0] += 1
        else:
            altered.pop(next(iter(altered)))
        assert altered != _expect(number, p)
        seen.add(json.dumps(p, sort_keys=True))
    assert len(seen) == {436: 12, 438: 22, 440: 8}[number]
    return len(seen)
