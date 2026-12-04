"""Named-path opening precedence, without changing loss-first defaults."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt.core.execution_contract import ExecutionContract, IntrabarSameBarPolicy as Policy, TakeProfitGapPolicy as Gap
from quantbt.core.intrabar_reference import IntrabarFillReason as Reason, IntrabarIntentTape, IntrabarLevelMode
from quantbt.core.intrabar_reference import _resolve_intrabar_exit, run_intrabar_reference
from quantbt.core.market_tape import prepare_market_tape
from quantbt.core.schema import AccountConfig


GAPS = [
    (1, 112., 113., 94., 95., 108., Policy.OLHC_PATH, Reason.TAKE_PROFIT, 108.),
    (-1, 88., 106., 87., 105., 92., Policy.OHLC_PATH, Reason.TAKE_PROFIT, 92.),
    (1, 90., 110., 89., 95., 108., Policy.OHLC_PATH, Reason.STOP_LOSS, 90.),
    (-1, 110., 111., 90., 105., 92., Policy.OLHC_PATH, Reason.STOP_LOSS, 110.),
]


def reference_case(case, gap_policy=Gap.LIMIT_PRICE_CONSERVATIVE):
    side, opening, high, low, stop, tp, policy, _, _ = case
    frame = pd.DataFrame([
        dict(open=100., high=100., low=100., close=100., volume=1.),
        dict(open=100., high=101., low=99., close=100., volume=1.),
        dict(open=opening, high=high, low=low, close=100., volume=1.),
    ], index=pd.date_range('2024-01-01', periods=3, freq='1h', tz='UTC'))
    tape = prepare_market_tape(data=frame, symbols=['BTC'], use_funding=False)
    intent = IntrabarIntentTape.from_arrays(entry_side=[side, 0, 0], entry_size=[1., 0., 0.],
        stop_value=[stop, np.nan, np.nan], take_profit_value=[tp, np.nan, np.nan],
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE)
    return run_intrabar_reference(tape=tape, intent=intent,
        account=AccountConfig(initial_capital=20_000., leverage=3.),
        contract=ExecutionContract.intrabar_bracket(same_bar_policy=policy,
            take_profit_gap_policy=gap_policy, close_on_last_bar=False), fee_rate=.0004)


@pytest.mark.parametrize('case', GAPS)
@pytest.mark.parametrize('gap', list(Gap))
def test_named_gap_original_reference_account(case, gap):
    result = reference_case(case, gap)
    side, opening, _, _, _, _, _, reason, expected = case
    if reason is Reason.TAKE_PROFIT and gap is Gap.OPEN_PRICE_IMPROVEMENT:
        expected = opening
    assert len(result.fills) == 2
    entry, exit_fill = result.fills
    assert (entry.bar_index, entry.price, entry.qty) == (1, 100., 1.)
    assert (exit_fill.bar_index, exit_fill.side, exit_fill.qty, exit_fill.reason) == (2, -side, 1., reason)
    assert exit_fill.price == expected
    assert result.fees.sum() == pytest.approx((100.+expected)*.0004, abs=1e-12)
    assert result.equity.iloc[-1] == pytest.approx(20_000.+side*(expected-100.)-(100.+expected)*.0004, abs=1e-9)
    assert result.position.iloc[-1] == 0.
    assert result.ambiguity_count == 1


@pytest.fixture(params=['reference', 'numba_source'])
def resolve(request, monkeypatch):
    if request.param == 'reference':
        return lambda *args: _resolve_intrabar_exit(side=args[0], open_price=args[1], high=args[2], low=args[3],
            stop_price=args[4], tp_price=args[5], same_bar_policy=args[6], take_profit_gap_policy=args[7],
            slippage_rate=args[8], tick_size=args[9])
    import quantbt.core.intrabar_kernel as kernel
    for name in ('_market_price_numba', '_quantize_price_numba'):
        value = getattr(kernel, name)
        monkeypatch.setattr(kernel, name, getattr(value, 'py_func', value))
    function = getattr(kernel._resolve_intrabar_exit_numba, 'py_func', kernel._resolve_intrabar_exit_numba)

    def interpreted(*args):
        value = function(*args[:6], kernel._same_bar_policy_code(args[6]),
                         kernel._tp_policy_code(args[7]), *args[8:])
        if value[2] == -1:
            raise ValueError('same bar stop/take-profit ambiguity')
        if value[2] == 0:
            return None
        return value[0], value[1], Reason.STOP_LOSS if value[2] == kernel.FILL_STOP_LOSS else Reason.TAKE_PROFIT, value[3]
    return interpreted


@pytest.mark.parametrize('case', GAPS)
@pytest.mark.parametrize('gap', list(Gap))
def test_named_gap_resolver_prices_and_ambiguity(resolve, case, gap):
    side, opening, high, low, stop, tp, policy, reason, expected = case
    if reason is Reason.TAKE_PROFIT and gap is Gap.OPEN_PRICE_IMPROVEMENT:
        expected = opening
    result = resolve(side, opening, high, low, stop, tp, policy, gap, 0., 0.)
    assert result == (-side, expected, reason, True)


@pytest.mark.parametrize('side', [1, -1])
@pytest.mark.parametrize('policy', [Policy.CONSERVATIVE, Policy.STOP_FIRST, Policy.TP_FIRST,
                                    Policy.OHLC_PATH, Policy.OLHC_PATH, Policy.REJECT_AMBIGUOUS])
def test_no_gap_dual_touch_policies_remain_explicit(resolve, side, policy):
    stop, tp = (95., 108.) if side > 0 else (105., 92.)
    args = side, 100., 110., 90., stop, tp, policy, Gap.LIMIT_PRICE_CONSERVATIVE, 0., 0.
    if policy is Policy.REJECT_AMBIGUOUS:
        with pytest.raises(ValueError, match='ambiguity'):
            resolve(*args)
        return
    stop_first = policy in {Policy.CONSERVATIVE, Policy.STOP_FIRST,
                            Policy.OLHC_PATH if side > 0 else Policy.OHLC_PATH}
    assert resolve(*args) == (-side, stop if stop_first else tp,
        Reason.STOP_LOSS if stop_first else Reason.TAKE_PROFIT, True)


@pytest.mark.parametrize('case', GAPS)
def test_exact_open_touch_and_tick_slippage(resolve, case):
    side, _, high, low, stop, tp, policy, reason, _ = case
    opening = stop if reason is Reason.STOP_LOSS else tp
    result = resolve(side, opening, high, low, stop, tp, policy, Gap.LIMIT_PRICE_CONSERVATIVE, .001, .1)
    raw = opening*(1.-side*.001) if reason is Reason.STOP_LOSS else tp
    expected = np.floor(raw/.1+1e-12)*.1 if side > 0 else np.ceil(raw/.1-1e-12)*.1
    assert result[0] == -side and result[1] == pytest.approx(expected)
    assert result[2] is reason and result[3]


@pytest.mark.parametrize('side', [1, -1])
@pytest.mark.parametrize('policy', [Policy.OHLC_PATH, Policy.OLHC_PATH])
def test_missing_level_and_no_hit(resolve, side, policy):
    stop, tp = (95., 108.) if side > 0 else (105., 92.)
    args = policy, Gap.LIMIT_PRICE_CONSERVATIVE, 0., 0.
    assert resolve(side, 100., 101., 99., stop, tp, *args) is None
    assert resolve(side, 100., 110., 90., stop, np.nan, *args) == (-side, stop, Reason.STOP_LOSS, False)
    assert resolve(side, 100., 110., 90., np.nan, tp, *args) == (-side, tp, Reason.TAKE_PROFIT, False)


@pytest.mark.parametrize('case', GAPS)
@pytest.mark.parametrize('policy', [Policy.CONSERVATIVE, Policy.STOP_FIRST, Policy.TP_FIRST])
def test_explicit_priority_defaults_do_not_become_open_first(resolve, case, policy):
    side, opening, high, low, stop, tp, _, _, _ = case
    stop_first = policy is not Policy.TP_FIRST
    stop_gap = opening <= stop if side > 0 else opening >= stop
    price = (opening if stop_gap else stop) if stop_first else tp
    assert resolve(side, opening, high, low, stop, tp, policy,
        Gap.LIMIT_PRICE_CONSERVATIVE, 0., 0.) == (-side, price,
            Reason.STOP_LOSS if stop_first else Reason.TAKE_PROFIT, True)
