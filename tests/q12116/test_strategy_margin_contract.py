"""Authored money/control doubles; no financial account is constructed."""
from dataclasses import FrozenInstanceError, replace
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt import LiquidationCloseoutV1, StrategyCapitalV1, StrategyMarginPlanV1
from quantbt.core.liquidation_closeout import require_closeout_support
from quantbt.core.schema import AccountConfig


@pytest.mark.parametrize('capital', [0., -1., True, '100', float('inf'), float('nan')])
def test_strategy_capital_is_real_positive_finite_and_not_coerced(capital):
    with pytest.raises(ValueError):
        StrategyCapitalV1(strategy_id='alpha', initial_capital=capital)


@pytest.mark.parametrize('identity', ['', ' alpha', '__account__', None])
def test_strategy_identity_is_explicit_and_unambiguous(identity):
    with pytest.raises(ValueError):
        StrategyCapitalV1(strategy_id=identity, initial_capital=500.)


def plan(mode='both'):
    return StrategyMarginPlanV1(mode=mode, allocations=(
        StrategyCapitalV1(strategy_id='alpha', initial_capital=500.),
        StrategyCapitalV1(strategy_id='beta', initial_capital=250.)))


@pytest.mark.parametrize('mode,runs', [('both', 3), ('isolated', 2), ('cross', 1)])
def test_frozen_capital_plan_counts_actual_physical_owners(mode, runs):
    p = plan(mode)
    assert p.total_capital == 750. and p.physical_account_runs == runs
    assert p.strategy_ids == ('alpha', 'beta')
    assert p.identity == plan(mode).identity
    with pytest.raises(FrozenInstanceError):
        p.mode = 'cross'
    assert p.to_metadata()['financing'] == 'linear_perpetual_margin_no_implicit_spot_loan_principal'


def test_capital_partition_requires_typed_unique_immutable_rows():
    p = plan()
    for rows in ([], (), [*p.allocations], (p.allocations[0],)*2):
        with pytest.raises(ValueError):
            StrategyMarginPlanV1(allocations=rows)
    with pytest.raises(ValueError):
        replace(p, mode='hedge')


@pytest.mark.parametrize('rate', [-.01, 1., True, '0.1', float('nan'), float('inf'), 10**1000])
def test_liquidation_fee_requires_explicit_finite_bounded_rate(rate):
    with pytest.raises(ValueError):
        LiquidationCloseoutV1(additional_fee_rate=rate)


def test_old_default_account_does_not_select_a_new_liquidation_model():
    old = AccountConfig(1000.)
    assert old.liquidation_execution is None
    require_closeout_support(None, chronology=None, native_backend='rust')
    from quantbt.core.portfolio_validation import validate_gross_cross_account
    validate_gross_cross_account(old)
    with pytest.raises(NotImplementedError, match='does not execute'):
        validate_gross_cross_account(replace(old, liquidation_execution=LiquidationCloseoutV1()))


@pytest.mark.parametrize('backend', ['auto', None, 'replay_certified'])
def test_native_or_implicit_backend_cannot_drop_the_new_liquidation_contract(backend):
    from .test_nautilus_candle_contract import fixture
    _, _, native = fixture('OHLC')
    chronology = native.chronology
    with pytest.raises(NotImplementedError, match='explicit Python') as error:
        require_closeout_support(LiquidationCloseoutV1(), chronology=chronology, native_backend=backend)
    assert error.value.quantbt_preflight_refusal_v1['native_owner_started'] is False


def test_closeout_requires_chronology_and_refuses_unqualified_partial_liquidation():
    from .test_nautilus_candle_contract import fixture
    from quantbt.core.candle_capacity import CandleFillCapacityV1
    _, _, native = fixture('OHLC')
    p = native.chronology
    require_closeout_support(LiquidationCloseoutV1(), chronology=p, native_backend='python')
    with pytest.raises(NotImplementedError, match='explicit V4/V5'):
        require_closeout_support(LiquidationCloseoutV1(), chronology=None, native_backend='python')
    with pytest.raises(NotImplementedError, match='continuing obligation'):
        require_closeout_support(LiquidationCloseoutV1(),
            chronology=replace(p, fill_capacity=CandleFillCapacityV1(((1.,),)*3)), native_backend='python')


def execution_double(quantity=2., equity=1019.8, basis=100., price=110.):
    from quantbt.core.bar_outcome_journal import BarOutcomeJournalV1
    from quantbt.core.strategy_inventory import StrategyInventoryBook
    from quantbt.backends.native_event import _ReactiveOrderState
    journal = BarOutcomeJournalV1(['A'], [1.], quantity_steps=[.1])
    journal.positions[0] = quantity
    journal.basis[0] = basis
    book = StrategyInventoryBook(['A'], [1.], quantity_steps=[.1])
    book.enable()
    book.fill(strategy_id='alpha', symbol=0, delta=quantity, price=basis, fee=0., bar=0, order_id='entry')
    events = []
    owner = NS(chronology=NS(fill_capacity=None), _bar_outcome_journal=journal,
        current_pos=np.array([quantity]), equity=equity, _equity_residual=0., contract_sizes=np.array([1.]),
        constraints=NS(qty_step=np.array([.1])), strategy_inventory=book,
        fee_path=np.zeros(2), turnover_path=np.zeros(2), total_fee=0., total_turnover=0.,
        window=NS(local=lambda bar: bar), idx=pd.date_range('2026-01-01', periods=2, freq='h', tz='UTC'),
        symbols=['A'], emit_context_fills=True, retain_fill_ledger=True,
        fills_by_bar={}, fills=[], fill_count=0, event_count=0, _chronology_trace={'phase': 'PATH'},
        _chronology_prices=np.array([price]), _event=lambda *args: events.append(args),
        _terminalize_state=lambda state: setattr(state, 'active', False),
        pending=[], _is_pending=lambda state: state.status == 0,
        _cancel_state=lambda *args: (_ for _ in ()).throw(AssertionError('no pending order in authored fixture')),
        command_seq=0, id_to_order={}, fee_rates=np.array([.001]), slippage=0.,
        actual_fill_groups={}, owned_protection_groups={},
        _refresh_close_margin=lambda bar: (100., equity),
        _chronology_account_event=lambda *args: events.append(args))
    def place(bar, command, kind):
        state = _ReactiveOrderState(command, owner.command_seq, 0, active=True, working_qty=command.qty)
        owner.command_seq += 1
        owner.pending.append(state)
        return state
    owner._place_order = place
    return owner, events


def test_shared_ordinary_commit_reconciles_literal_mark_fee_lot_and_gross():
    from quantbt.backends.native_event import _ReactiveOrderState
    from quantbt.backends.native_event_commit import commit_execution
    from quantbt.core.orders import OrderCommand
    from quantbt.core.schema import OrderSide, OrderType
    owner, _ = execution_double()
    command = OrderCommand(timestamp=owner.idx[1], symbol='A', side=OrderSide.SELL,
        order_type=OrderType.MARKET, qty=.5, strategy_id='alpha', reduce_only=True, order_id='reduce')
    state = _ReactiveOrderState(command, 0, 0, active=True, working_qty=.5)
    fill = commit_execution(owner, 1, state, qty=.5, exec_price=109., fee_cost=.0545,
                            close=110., trade_notional=54.5, parent_fully_filled=True)
    assert owner.equity == pytest.approx(1019.2455, abs=1e-10)
    assert owner.current_pos.tolist() == [1.5] and fill.price == 109. and fill.fee == .0545
    row, = owner._bar_outcome_journal.rows
    assert row[7:9] == (4.5, .0545)
    assert owner.total_fee == .0545 and owner.total_turnover == 54.5
    assert owner.strategy_inventory.quantity('alpha', 0) == 1.5


@pytest.mark.parametrize('equity,residual,writeoff', [(80., 78.24, 0.), (-5., 0., 6.76)])
def test_forced_execution_preserves_residual_and_separates_insolvency_credit(equity, residual, writeoff):
    from quantbt.backends.native_liquidation_closeout import execute_closeout
    owner, _ = execution_double(equity=equity, price=80.)
    owner.liquidation_execution = LiquidationCloseoutV1(additional_fee_rate=.01)
    execute_closeout(owner, 1, 1)
    assert owner.equity == pytest.approx(residual, abs=1e-10)
    assert owner.current_pos.tolist() == [0.] and owner.liquidated
    fill, = owner.fills
    assert fill.qty == 2. and fill.price == 80. and fill.fee == pytest.approx(1.76)
    assert fill.metadata['ordinary_execution_fee'] == .16
    assert fill.metadata['additional_liquidation_fee'] == 1.6
    assert owner._chronology_liquidation['insolvency_writeoff'] == pytest.approx(writeoff)
    assert owner._bar_outcome_journal.rows[0][12] == 'liquidation'
    adjustments = [r[10] for r in owner._bar_outcome_journal.rows if r[1] == 'adjustment']
    assert adjustments == ([] if not writeoff else [pytest.approx(writeoff)])
