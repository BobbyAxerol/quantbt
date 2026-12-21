"""Reprice synthetic owner claims from contract units, FX and receipt clocks."""

from copy import deepcopy
from fractions import Fraction
from itertools import product


def _valuation(p):
    rate = Fraction(p["scope_fx"])
    a = 120 + (110 - 100) - 2
    b = 100 + (100 - 95) - 3
    gross = 200 + round(a * rate) + round(b * rate)
    equity = 200 + round((a - 20 - 4) * rate) + round(b * rate)
    return dict(
        metrics=[2, 12, 12, 0.5],
        scope_avail=gross,
        scope_debt=gross - equity,
        baseline_eq=equity,
    )


def _economic(number, p):
    if number == 390:
        return _valuation(p)
    cutoff = p.get("horizon", p.get("final_at"))
    at_a = max(29, p.get("alpha_rcpt", p.get("corr_rcpt", 0)))
    at_b = max(33, p.get("pay_rcpt", 0))
    terminals = [at if at <= cutoff else None for at in (at_a, at_b)]
    # Alpha settles four expiring lots less corrected funding.
    # The correction-only packet instead converts 92 units after fills.
    delta = 105 - 100
    a = 92 if number == 388 else 100 + 4 * delta - 4 * 2
    b = 100 + (-delta if number == 389 else delta)
    # Beta's executed sale on 387 and 388 nets 108 - 100 - 3.
    opening = 100 if number == 388 else 1000
    cash = [opening + a * 3 - 1, opening + b - 1]
    pnl = [
        value - opening - 100 * 2 if end is not None else None
        for end, value in zip(terminals, cash, strict=True)
    ]
    fields = dict(
        closed_count=2 - terminals.count(None),
        net_pnl=sum(x for x in pnl if x is not None),
    )
    if number == 386:
        return dict(
            **fields,
            terminals=terminals,
            cash_avail=[cash[0], 0, cash[1], 0],
            claims=[[0, 4 * delta, 0], [1, delta, 0]],
        )
    fields.update(alpha_term=terminals[0], beta_term=terminals[1])
    if number == 387:
        return dict(**fields, alpha_pnl=pnl[0], beta_pnl=pnl[1])
    if number == 388:
        return dict(
            **fields,
            fee_counts=[3 * 2 + 1] * 2,
            balances=[[0, 0, cash[0]], [0, 1, 0], [1, 0, cash[1]], [1, 1, 0]],
        )
    return dict(**fields, claims=[[0, 4 * delta, 0], [1, -delta, 0]], all_pos_flat=True)


_OPTIONS = {
    386: dict(alpha_rcpt=[32, 34], horizon=[29, 33, 35]),
    387: dict(alpha_rcpt=[32, 33, 34], horizon=[32, 33, 34]),
    388: dict(corr_rcpt=[32, 33, 34], horizon=[33, 35]),
    389: dict(pay_rcpt=[23, 34], final_at=[29, 35]),
    390: dict(scope_fx=["1.024", "1.026"]),
}


def review(number, rows):
    grid = dict(cross=[False, True], **_OPTIONS[number])
    missing = set(product(*grid.values()))
    count = len(missing)
    for row in rows:
        if "got" not in row:
            continue
        p = row["params"]
        missing.remove(tuple(p[k] for k in grid))
        expected = _economic(number, p)
        if expected != row["got"] or expected != row["exp"]:
            raise ValueError(row["test_id"])
        # No reported PnL/equity change. Corrupt only a clock, owner or liability.
        bad = deepcopy(row["got"])
        if number == 386:
            bad["claims"].reverse()
        elif number == 390:
            bad["scope_debt"] += 1
            bad["scope_avail"] += 1
        else:
            bad["beta_term"] = (bad["beta_term"] or 33) + 1
        if expected == bad:
            raise ValueError("surviving mutation")
    if missing:
        raise ValueError("incomplete parameter grid")
    return count
