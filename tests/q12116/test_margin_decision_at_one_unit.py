"""Margin decides at one unit of the reporting currency, not at float noise.

Ten contracts of size L from 100, marked at m, with 20% initial margin. Opening
them, or holding them while two one-lot closes work, needs L(1000 - 8m) of cash
exactly. One unit less is a shortage. Equality is not, whatever the last bits of
the intermediate floats say.
"""

from dataclasses import replace
from fractions import Fraction

import pytest

from quantbt.core.financial_replay import FinancialCurrency
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_ordinary_margin import gross

ACCEPTED, REJECTED = 1, 2


def decision(kind, mark, size, unit, gap):
    count = size * (1000 - 8 * Fraction(mark)) / Fraction(unit)
    assert count.denominator == 1
    if kind == "open":
        orders, lots = (_command(11, 5, 0, 1, 10, 100),), 0
    else:
        orders, lots = tuple(_command(i, t, 0, -1, 1, 120, reduce_only=True) for i, t in ((10, 1), (11, 5))), 10
    raw = gross(orders, opening_lots=lots, mark=float(mark), quantum=str(size), horizon=20)
    raw = replace(raw, financial=replace(
        raw.financial, currencies=(raw.financial.currencies[0], FinancialCurrency(unit)),
        opening_balances=((0, 1, (int(count) + gap, 0, 0, 0, 0, 0, 0)),)))
    return next(row["report_kind"] for row in reports(run_hedge(raw)) if row["order_id"] == 11)


# Every scale here keeps one unit wider than two float spacings of the equity.
SCALES = [(size, unit) for unit in (".01", ".000001", ".00000001") for size in (1, 10**3, 10**5, 10**7)
          if float(unit) > 4 * 200 * size * 2**-52]


@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("size,unit", SCALES)
@pytest.mark.parametrize("mark", ["99.1", "100.3", "101"])
@pytest.mark.parametrize("kind", ["open", "close"])
def test_one_unit_decides(kind, mark, size, unit, gap):
    assert decision(kind, mark, size, unit, gap) == (ACCEPTED if gap >= 0 else REJECTED)


def funded_after_a_loss(entry, mark, gap, extra):
    """Ten held lots carry a large loss; one more at 100 needs margin on eleven at the mark."""
    need = Fraction(22, 10) * Fraction(mark) + 10 * (Fraction(entry) - Fraction(mark)) + 100 - Fraction(mark)
    count = need * 100
    assert count.denominator == 1
    raw = gross((_command(11, 5, 0, 1, 1, 100),), opening_lots=10, mark=float(mark), quantum="1", horizon=20)
    f = raw.financial
    change = dict(currencies=(f.currencies[0], FinancialCurrency(".01")),
                  opening_balances=((0, 1, (int(count) + gap, 0, 0, 0, 0, 0, 0)),),
                  opening_positions=((0, 0, 10, float(entry), 0),))
    if extra is not None:
        fx = f.fx + (replace(f.fx[0], value=extra),)
        risk = f.order_bundle.initial_risk
        change.update(
            currencies=change["currencies"] + (FinancialCurrency(".00000001"),), fx=fx,
            order_bundle=replace(f.order_bundle, initial_risk=replace(risk, frame=replace(risk.frame, fx=fx))),
            risk_request=replace(f.risk_request, frame=replace(f.risk_request.frame, fx=fx)))
    result = run_hedge(replace(raw, financial=replace(f, **change)))
    return next(row["report_kind"] for row in reports(result) if row["order_id"] == 11)


@pytest.mark.parametrize("extra", [None, 1.0, 1e-5], ids=["none", "at par", "cheap"])
@pytest.mark.parametrize("entry,mark", [("3026.69", "98.90"), ("89123.47", "97.35"), ("512346.11", "99.55"), ("899999.99", "95.05")])
def test_an_unused_currency_never_changes_a_decision(entry, mark, extra):
    assert [funded_after_a_loss(entry, mark, gap, extra) for gap in (-1, 0, 1)] == [REJECTED, ACCEPTED, ACCEPTED]
