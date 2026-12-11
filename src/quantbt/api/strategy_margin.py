"""Finite margin-model orchestration through existing prepared orders execution."""
from dataclasses import replace
import copy
import json
import math

import pandas as pd

from ..core.orders import OrderAction, OrderCommand
from ..core.strategy_margin_plan import StrategyMarginPlanV1
from ..core.strategy_margin_result import StrategyMarginAccountV1, StrategyMarginResultV1


def validate_request(config, plan, commands):
    """Validate the whole capital/order partition before starting any account."""
    if type(plan) is not StrategyMarginPlanV1:
        raise TypeError('exact StrategyMarginPlanV1 required')
    plan.__post_init__()
    if (config.mode != 'orders' or config.backend != 'native_event'
            or config.native_backend not in ('python','rust')):
        raise NotImplementedError('strategy margin requires explicit Python or qualified Rust native_event orders')
    from ..core.liquidation_closeout import require_closeout_support
    from ..core.portfolio_validation import validate_gross_cross_account
    require_closeout_support(plan.liquidation, chronology=config.execution_contract, native_backend=config.native_backend)
    validate_gross_cross_account(config.account, allow_liquidation_execution=True)
    if config.account.initial_capital != plan.total_capital:
        raise ValueError('endpoint capital must equal the complete strategy capital partition')
    if config.account.liquidation_execution not in (None, plan.liquidation):
        raise ValueError('account and strategy plan liquidation policies conflict')
    if config.report_level not in ('audit', 'full') or config.audit_sink != 'memory':
        raise NotImplementedError('strategy margin requires complete in-memory audit retention')
    if (config.native_order_ambiguity_capture_limit is not None or config.structured_order_spec is not None
            or config.portfolio_execution is not None):
        raise NotImplementedError('strategy margin accepts static explicit strategy orders only')
    if type(commands) not in (tuple, list) or len(commands) > 1024:
        raise ValueError('a finite explicit tape of at most1024 typed commands required')
    owners, groups = {}, {}
    for command in commands:
        if type(command) is not OrderCommand or command.strategy_id not in plan.strategy_ids:
            raise ValueError('each exact OrderCommand must name an allocated strategy')
        command.__post_init__()
        for field in ('group_id', 'oco_group_id'):
            value = getattr(command, field)
            if value is not None:
                if type(value) is not str or not value.strip():
                    raise ValueError('explicit nonempty strategy order group identity required')
                key = (field, value)
                if key in groups and groups[key] != command.strategy_id:
                    raise ValueError('order group identities must be globally unique across strategies')
                groups[key] = command.strategy_id
        if command.portfolio_target is not None or command.actual_fill_group is not None:
            raise NotImplementedError('portfolio targets and exclusive-symbol campaigns need separate margin qualification')
        if command.action in (OrderAction.PLACE, OrderAction.REPLACE):
            if type(command.order_id) is not str or not command.order_id.strip() or command.order_id in owners:
                raise ValueError('globally unique explicit placement order IDs required')
            owners[command.order_id] = command.strategy_id
        # Refuse unbounded/callback metadata before deep-copying child state.
        encoded = json.dumps(command.metadata, allow_nan=False)
        if len(encoded.encode()) > 16384:
            raise ValueError('command metadata exceeds finite16KiB margin envelope')
        for value in (command.qty, command.price, command.trigger_price):
            if value is not None and (not math.isfinite(value) or value <= 0.):
                raise ValueError('finite positive command quantities/prices required')
    for command in commands:
        for target in (command.target_order_id, command.parent_order_id):
            if target is not None and owners.get(target) != command.strategy_id:
                raise ValueError('order relationships must belong to the same declared strategy')
    if config.native_backend=='rust':
        from ..backends._native_event_rust import _require_r1_extension
        from ..core.capacity_closeout import is_capacity_closeout
        if is_capacity_closeout(plan.liquidation):
            from ..backends.native_capacity_closeout_rust import require_support
        else:
            from ..backends.native_forced_closeout import require_support
        require_support(_require_r1_extension())
    return tuple(copy.deepcopy(commands))


def prepare_inputs(endpoint, data, symbols, account_count):
    """Copy once and preserve existing configured funding settlement semantics."""
    if isinstance(data, pd.DataFrame):
        names = tuple(symbols or endpoint.config.symbols or ('asset',))
        if len(names) != 1:
            raise ValueError('single frame requires exactly one symbol')
        frames = {names[0]: data}
    elif type(data) is dict and data:
        names = tuple(symbols or endpoint.config.symbols or data)
        if set(names) != set(data):
            raise ValueError('declared strategy market symbols must equal the input universe')
        frames = data
    else:
        raise TypeError('strategy margin requires OHLCV frames on one exact UTC calendar')
    idx = next(iter(frames.values())).index
    if (not isinstance(idx, pd.DatetimeIndex) or idx.tz is None or not idx.is_unique
            or not idx.is_monotonic_increasing or len(idx) < 2 or len(idx) > 100000):
        raise ValueError('between2 and100000 exact increasing timezone-aware market observations required')
    if len(names)*len(idx)*account_count > 2000000:
        raise ValueError('strategy margin complete-retention envelope exceeds2million account-symbol-bars')
    if len(names) != len(set(names)) or any(not isinstance(f, pd.DataFrame) or not f.index.equals(idx) for f in frames.values()):
        raise ValueError('one identical unique market clock required for every symbol')
    config = endpoint.config
    funding_columns = {"funding", "funding_rate", "funding_event_mask", "funding_event"}
    if (config.funding_rate is None or not config.use_funding
            or any(funding_columns.intersection(str(column).lower() for column in frame.columns)
                   for frame in frames.values())):
        return endpoint.prepare_market(frames, symbols=names)
    from ..core.preprocessor import prepare_funding, make_funding_mask
    rates = prepare_funding(config.funding_rate, list(names), idx)
    mask = make_funding_mask(idx)
    prepared = {}
    for name in names:
        frame = frames[name].copy(deep=True)
        frame['funding_rate'] = rates[name]
        frame['funding_event_mask'] = mask
        prepared[name] = frame
    return endpoint.prepare_market(prepared, symbols=names)


def run_comparison(endpoint, *, plan, data, commands, symbols):
    commands = validate_request(endpoint.config, plan, commands)
    cfg = endpoint.config
    specifications = []
    if plan.mode in ('isolated', 'both'):
        specifications.extend((f'isolated:{r.strategy_id}', 'isolated', (r.strategy_id,), r.initial_capital)
                              for r in plan.allocations)
    if plan.mode in ('cross', 'both'):
        specifications.append(('cross', 'cross', plan.strategy_ids, plan.total_capital))
    # Only the immutable market/instrument pair is shared. All command metadata,
    # account configs, execution state and RNG lifetimes are independent.
    market = prepare_inputs(endpoint, data, symbols, plan.physical_account_runs)
    completed, attempted = [], []
    try:
        step = cfg.qty_step if cfg.qty_step is not None else cfg.lot_size if cfg.lot_size is not None else cfg.slot_size
        registry = endpoint.prepare_instruments(specs=cfg.instruments, symbols=market.symbols,
            contract_size=cfg.contract_size, leverage=cfg.account.leverage, fee_rate=cfg.v2_fee_rate,
            qty_step=step, min_qty=cfg.min_qty, min_notional=cfg.min_notional)
        children = []
        from ..core.order_compiler import compile_order_commands
        from ..backends.native_event_chronological_tape import bind_commands
        from ..preparation.native_event import lower_event_market_view
        view = market.execution_view()
        arrays = lower_event_market_view(view, market.datetime_index, chronology=cfg.execution_contract,
                                        funding_rate=cfg.funding_rate, use_funding=cfg.use_funding)
        cfg.execution_contract.validate_market(market.datetime_index, arrays, view.opens)
        for identity, mode, strategies, capital in specifications:
            tape = tuple(copy.deepcopy(c) for c in commands if c.strategy_id in strategies)
            compiled = compile_order_commands(market.datetime_index, tape, {s:j for j,s in enumerate(market.symbols)})
            _, timing = bind_commands(chronology=cfg.execution_contract, compiled=compiled,
                idx=market.datetime_index, commands=tape)
            child_config = replace(cfg, account=replace(cfg.account, initial_capital=capital,
                liquidation_execution=plan.liquidation, metadata=copy.deepcopy(cfg.account.metadata)),
                execution=copy.deepcopy(cfg.execution), metadata=copy.deepcopy(cfg.metadata))
            children.append((identity, mode, strategies, capital, type(endpoint)(child_config), tape, timing))
        shared_identity = dict(market_fingerprint=market.fingerprint, instruments_fingerprint=registry.fingerprint,
            plan_fingerprint=plan.identity, chronology_fingerprint=cfg.execution_contract.fingerprint)
        for identity, mode, strategies, capital, child, tape, timing in children:
            attempted.append(identity)
            try:
                result = child.backtest(order_commands=tape, symbols=market.symbols,
                    prepared_market=market, prepared_instruments=registry, calendar_contract='exact_v2')
            except BaseException as error:
                error.quantbt_strategy_margin_partial_v1 = dict(completed_accounts=tuple(completed),
                    attempted_account_ids=tuple(attempted), failed_account_id=identity,
                    actual_stopped_owner=getattr(error, 'quantbt_partial_owner', None), **shared_identity)
                raise
            result.metadata['strategy_margin_account_v1'] = dict(account_id=identity, mode=mode,
                strategy_ids=strategies, capital=capital, command_timing_fingerprint=timing, **shared_identity)
            completed.append(StrategyMarginAccountV1(account_id=identity, mode=mode,
                strategy_ids=strategies, initial_capital=capital, result=result))
        return StrategyMarginResultV1(accounts=tuple(completed), metadata=dict(
            schema='quantbt.strategy-margin-result.v1', plan=plan.to_metadata(), **shared_identity,
            actual_physical_account_runs=len(completed), requested_physical_account_runs=plan.physical_account_runs,
            financial_oracle_replays=0, immutable_market_preparations=1, execution_schedule='serial_independent_accounts',
            ownership='separate_isolated_strategy_accounts_or_one_actual_cross_netting_account'))
    finally:
        market.close()
