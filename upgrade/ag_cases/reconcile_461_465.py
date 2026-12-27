"""Reconstruct fee schedules, expiry recognition and funding FX from packet inputs."""

import json


def expected(number, p):
    if number == 462:
        if "effect" in p:
            edited = p["effect"] < 8
            return dict(
                edited=edited,
                terminal_remainder=(405 if edited else p["opening"]) - 100 - 3,
            )
        # The new grid is five ticks. All executions after cancel-all
        # occur after both fee schedules in the submitted matrix.
        ids = [10, 15]
        if p["price"] % 5 == 0:
            ids.insert(1, 14)
        fees = [
            3 if at < p["fee_at"] else 1
            for at in [5, 11 if p["source"] >= 10 else 13, 13][: len(ids)]
        ]
        return dict(fees=fees, nav=600 - sum(fees), fill_ids=ids)
    assert number == 464
    cutoff = p["horizon"]
    last = max(29, p["expiry_receipt"])
    # Convert 100 opening units plus expiry and both funding debits at 3,
    # less one fee and the opening FX basis. Report funding at posting FX.
    debit = 4 * 100 // 100
    net = (100 + 4 * (105 - 100) - 2 * debit) * 3 - 1 - 100 * 2
    return dict(
        alpha_terminal_at=last if cutoff >= last else None,
        alpha_net=net if cutoff >= last else None,
        alpha_funding=-debit * 2 - debit * 5 // 2,
        alpha_pending_empty=cutoff >= last,
        beta_terminal_at=33 if cutoff >= 33 else None,
        closed_count=int(cutoff >= last) + int(cutoff >= 33),
    )


def review(number, rows):
    seen = set()
    for r in rows:
        if "got" not in r:
            continue
        p = r["params"]
        result = expected(number, p)
        assert result == r["got"], (number, p, result, r["got"])
        if "exp" in r:
            assert r["exp"] == result
        changed = dict(result)
        key = next(
            k for k in ("nav", "terminal_remainder", "alpha_funding") if k in result
        )
        changed[key] += 1
        assert changed != expected(number, p)
        seen.add(json.dumps(p, sort_keys=True))
    assert len(seen) == {462: 36, 464: 20}[number]
    return len(seen)
