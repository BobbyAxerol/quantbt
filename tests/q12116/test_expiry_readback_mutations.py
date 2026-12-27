"""Deliberately corrupt readback copies. Production objects and inputs stay untouched."""

import pytest
from tests.q12116 import test_partial_profit_maintenance_retry as margin
from tests.q12116 import test_queue_reveal_split_print as depth
from tests.q12116 import test_trailing_quote_lifetime_fix as trail


def must_trip(func, name, *args):
    with pytest.raises(AssertionError) as exc:
        func(*args)
    source = exc.traceback[-1]
    assert source.name == name and "assert" in str(source.statement)


@pytest.mark.parametrize("mutation", ["drop", "other", "clock"])
def test_queue(mutation, monkeypatch):
    mod = depth.queue
    original = mod.reports

    def corrupt(out):
        rows = [dict(r) for r in original(out)]
        i = next(
            i
            for i, r in enumerate(rows)
            if r["economic_at"] == 31 and r["fill_delta_lots"]
        )
        if mutation == "drop":
            rows.pop(i)
        elif mutation == "other":
            rows[i]["order_id"] = mod.PEER[rows[i]["order_id"]]
        else:
            rows[i]["received_at"] -= 1
        return rows

    monkeypatch.setattr(mod, "reports", corrupt)
    must_trip(
        depth.test_trade_before_level_or_on_reveal, "audit", 401, 29, None, 27, True
    )


@pytest.mark.parametrize("mutation", ["clock", "funding"])
def test_trailing(mutation, monkeypatch):
    if mutation == "clock":
        original = trail.halt.reports

        def corrupt(out):
            rows = [dict(r) for r in original(out)]
            r = next(r for r in rows if r["economic_at"] == 9 and r["fill_delta_lots"])
            r["economic_at"] = 5
            return rows

        monkeypatch.setattr(trail.halt, "reports", corrupt)
    else:
        original = trail._rows

        def corrupt(out, page):
            rows = [dict(r) for r in original(out, page)]
            if page == "carry.funding_payments":
                rows[0]["amount"] = -3
            return rows

        monkeypatch.setattr(trail, "_rows", corrupt)
    fn = trail.test_eligibility_at_trailing_trigger_and_fix
    must_trip(fn, fn.__name__, 1, 7, 2, 8)


@pytest.mark.parametrize("mutation", ["skip_retry", "extra_fee", "lost_cancel"])
def test_margin(mutation, monkeypatch):
    mod = margin.risk
    if mutation == "extra_fee":
        original = mod._rows

        def corrupt(result, key):
            rows = [dict(r) for r in original(result, key)]
            if key == "account.fees":
                rows.append(dict(rows[-1]))
            return rows

        monkeypatch.setattr(mod, "_rows", corrupt)
    elif mutation == "skip_retry":
        original = mod.fills
        monkeypatch.setattr(
            mod,
            "fills",
            lambda result: [f for f in original(result) if f["order_id"] != mod.RETRY],
        )
    else:
        original = mod.reports

        def corrupt(result):
            rows = [dict(r) for r in original(result)]
            next(r for r in rows if r["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL")[
                "terminal_unfilled_count"
            ] = 4
            return rows

        monkeypatch.setattr(mod, "reports", corrupt)
    fn = margin.test_recheck_after_tp_and_first_liquidation
    must_trip(fn, fn.__name__, mod.FEEDBACK_POLICIES[0], 1, 1, 61, mod.C3)
