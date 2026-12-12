"""Visible execution assumptions; no matching or accounting inference."""
from collections.abc import Mapping
import warnings


LEGACY = frozenset(('event_lifecycle_v2_next_bar_close', 'event_lifecycle_v3_next_open', 'event_v1'))
V4 = 'event_lifecycle_v4_chronological'
DCA_CLOSE_INGRESS = 'dca_ladder_close_ingress_v2'


class RetiredExecutionWarning(RuntimeWarning):
    """Compatibility execution is retired for new research."""


class UnorderedOHLCVWarning(UserWarning):
    """A legacy candle-range model cannot establish joint intrabar order."""


class ConditionalProtectionWarning(UserWarning):
    """A static order plan does not own complete protective-cycle behavior."""


class RetiredSequenceWarning(UnorderedOHLCVWarning, RetiredExecutionWarning):
    """Unordered legacy candle execution."""


class RetiredDcaWarning(ConditionalProtectionWarning, RetiredExecutionWarning):
    """Static legacy safety orders can survive the exit."""


def structured_dca_protection_assumptions(spec):
    from .structured_orders import DcaGridSpec
    if not isinstance(spec,DcaGridSpec) or (not spec.safety_order_count and spec.cycle_policy=='static_legacy'):
        return None
    if all(value is None for value in (spec.take_profit_price,spec.take_profit_pct,spec.stop_loss_price,spec.stop_loss_pct)):
        return None
    if spec.cycle_policy=='owned_actual_fill_v2':
        return dict(schema='quantbt.owned-dca.protection-assumptions.v2',cycle_policy=spec.cycle_policy,
            exit_quantity_policy='actual_strategy_owned_inventory',pending_safety_cancelled_on_exit=True,
            can_reopen_after_exit=False,protection_follows_reopened_inventory=False,
            reference_price_source='explicit_predeclared',take_profit_basis='actual_owner_entry_vwap',
            inventory_policy='strategy_symbol_netted',
            summary='Owned V2 derives guarded protection from accepted owner fills. Partial exits retain '
                    'protection; exit-started cycles stop pending safety entries, and flat cycles retire. '
                    'Partial capacity is an explicit exogenous model, not observed future volume.')
    if spec.cycle_policy=='actual_fill_vwap_v1':
        return dict(schema='quantbt.adaptive-dca.protection-assumptions.v1',
            cycle_policy=spec.cycle_policy,exit_quantity_policy='actual_filled_inventory',
            pending_safety_cancelled_on_exit=True,can_reopen_after_exit=False,
            protection_follows_reopened_inventory=False,reference_price_source='explicit_predeclared',
            take_profit_basis='actual_entry_fill_vwap',inventory_policy='exclusive_symbol',
            summary='Python V4 reprices percentage TP/SL and quantity after actual entry fills, '
                'before the next matching frontier. One cycle exclusively owns its symbol; '
                'foreign orders and external lifecycle mutations refuse. Full eligible fills only; '
                'no simultaneous strategy inventory, partial liquidity or native support.')
    if spec.cycle_policy=='cancel_pending_on_exit_v1':
        return dict(schema='quantbt.static-dca.protection-assumptions.v2',
            cycle_policy=spec.cycle_policy,exit_quantity_policy='max_planned_ladder_qty',
            pending_safety_cancelled_on_exit=True,can_reopen_after_exit=False,
            protection_follows_reopened_inventory=False,reference_price_source='explicit_predeclared',
            take_profit_basis='static_full_planned_ladder',
            summary='Python V4 retires the symbol/group atomically when an exit fill makes it flat. '
                'Pending orders are cancelled and later placements in that group refuse. '
                'Percentage TP uses the full planned ladder, not actual fill VWAP. '
                'This is a static single-cycle model; adaptive DCA and segregated campaign inventory are unsupported.')
    return dict(schema='quantbt.static-dca.protection-assumptions.v1', lifecycle_status='RETIRED',
        cycle_policy=spec.cycle_policy,
        reference_price_source='explicit_predeclared' if spec.entry_price is not None else 'entry_bar_close',
        take_profit_basis='static_full_planned_ladder',
        exit_quantity_policy='max_planned_ladder_qty',pending_safety_cancelled_on_exit=False,
        can_reopen_after_exit=True,protection_follows_reopened_inventory=False,
        summary='RETIRED for new strategies. Use owned_actual_fill_v2 with V4. Static DCA exits use maximum planned quantity and OCO cancels exit siblings only. '
                'Pending safety orders can reopen inventory after TP/SL without protection. '
                'This plan does not implement automatic cycle cancellation or a complete adaptive DCA strategy.')


def sequence_assumptions(contract_id, *, path=None):
    if not isinstance(contract_id, str):
        return None
    if contract_id in LEGACY:
        basis = 'UNORDERED_BAR_RANGE'
        summary = 'Unordered OHLCV: same-bar limit entry and TP/SL can reuse pre-entry extremes. '
        if contract_id != 'event_v1':
            summary += 'When several OCO legs are touched, matching order can select the winner. '
        if contract_id == 'event_lifecycle_v3_next_open':
            summary += 'Full-bar liquidation can preempt a market exit priced at the open. '
        summary += ('Use event_driven_chronological with explicit opening clocks/path; '
                    'candles alone do not establish observed intrabar order.')
        limit_entry = True
    elif contract_id == 'dca_ladder_legacy_v1':
        basis = 'CLOSE_ENTRY_UNORDERED_LADDER_RANGE'
        summary = ('Legacy DCA ladder uses close entry, whole-bar safety-limit touches and TP priority. '
                   'TP and post-entry liquidation can reuse pre-entry extremes; no chronological intrabar sequence is certified. '
                   'Use explicit event_driven_chronological orders for an ordered ladder experiment.')
        limit_entry = True
    elif contract_id == DCA_CLOSE_INGRESS:
        basis = 'CLOSE_INGRESS_STANDING_LADDER_RANGE'
        summary = ('Legacy DCA applies close instructions after the bar range. Standing safety limits, '
                   'TP priority and simultaneous adverse marks are modeled from unordered bar ranges. '
                   'Use explicit event_driven_chronological orders for an ordered ladder experiment.')
        limit_entry = True
    elif contract_id in ('native_portfolio_v1','numba_portfolio','close_target_v2'):
        basis = 'CLOSE_TARGET_SIMULTANEOUS_ADVERSE_EXTREMES_RISK'
        summary = ('Close targets execute at close with shared-capital netting; TP/SL/limit orders are unsupported. '
                   'Risk uses simultaneous adverse symbol extrema, not observed joint intrabar chronology. '
                   'Use explicit event orders for conditional execution.')
        limit_entry = False
    elif contract_id == V4:
        basis = 'DECLARED_OHLC_PATH'
        summary = ('Entry, activation and exits follow the declared candle path. '
                   'This is a modeled scenario, not observed intrabar order.')
        limit_entry = True
    elif contract_id=='event_lifecycle_v5_close_chronological':
        basis='DECLARED_OHLC_PATH_CLOSE_INGRESS'
        summary=('Standing orders follow the declared path; new commands enter only after close funding and standing close orders. '
                 'A close entry cannot consume earlier extrema. This is a modeled scenario, not observed intrabar order.')
        limit_entry=True
    elif contract_id == 'nautilus_candle_liquidity_v2':
        basis = 'DECLARED_NATIVE_VERTEX_BOOKS_AND_SETTLEMENT_QUOTES'
        summary = ('Native partial execution uses one declared bid/ask depth snapshot per OHLC/OLHC vertex. '
                   'Settlement quotes do not replenish capacity. This is a financed modeled scenario, not observed venue liquidity.')
        limit_entry = True
    elif contract_id == 'nautilus_candle_vertices_v1':
        basis = 'DECLARED_NATIVE_DISCRETE_QUOTE_VERTICES_AND_PULSES'
        summary = ('Native execution follows predeclared OHLC/OLHC quote vertices and settlement pulses. '
                   'This is a financed modeled scenario, not observed ticks, continuous interpolation or venue queue calibration.')
        limit_entry = True
    elif contract_id in ('intrabar_bracket_v1', 'intrabar_bracket_chronological_v1'):
        basis = 'MARKET_ENTRY_AT_OPEN_WITH_DECLARED_PROTECTION_POLICY'
        summary = ('Bracket entry is at the eligible open; protection follows its declared policy. '
                   'This endpoint does not model a limit entry or certify observed intrabar order.')
        limit_entry = False
    else:
        return None
    if contract_id == 'close_target_v2':
        summary += ' Targets use sequential symbol-order admission; partial rebalance acceptance is possible.'
    if path in ('OHLC', 'OLHC', 'ohlc_path', 'olhc_path'):
        summary += ' PnL applies to the selected path. Comparing OHLC and OLHC does not establish PnL bounds.'
    result = dict(schema='quantbt.ohlcv.execution-assumptions.v1', contract_id=contract_id,
        sequence_basis=basis, path=path, observed_intrabar_order=False,
        joint_sequence_certified=contract_id in (V4,'event_lifecycle_v5_close_chronological', 'intrabar_bracket_chronological_v1','nautilus_candle_vertices_v1','nautilus_candle_liquidity_v2'),
        certification_scope='DECLARED_MODEL_ONLY', supports_limit_entry=limit_entry,
        individual_fill_ambiguity_is_joint_sequence_proof=False, pnl_bounds_established=False, summary=summary)
    if contract_id in LEGACY or contract_id in ("dca_ladder_legacy_v1", DCA_CLOSE_INGRESS):
        result.update(lifecycle_status="RETIRED", summary="RETIRED for new strategies. " + summary)
    if contract_id in (V4, 'event_lifecycle_v5_close_chronological'):
        result['open_gap_priority'] = 'MODELED_SAME_POINT_PRIORITY'
        result['summary'] += (' At an opening gap, simultaneous executable OCO legs can depend on order priority.'
                              ' Replay alternate priorities when the actual sequence is unknown.')
    if contract_id == 'close_target_v2':
        result['target_admission'] = 'sequential_symbol_order'
    return result


def assumptions_from_result(result):
    metadata = getattr(result, 'metadata', None)
    if not isinstance(metadata, Mapping):
        return None
    contract = metadata.get('execution_contract')
    contract = contract if isinstance(contract, Mapping) else {}
    profile = metadata.get('chronological_profile_v1')
    profile = profile if isinstance(profile, Mapping) else {}
    contract_id = metadata.get('execution_contract_id') or contract.get('engine_id') or metadata.get('engine_id')
    if metadata.get('hedge_type') in ('dca_ladder', 'dca'):
        if metadata.get('execution_contract_id') != DCA_CLOSE_INGRESS:
            contract_id = 'dca_ladder_legacy_v1'
    path = profile.get('path') or contract.get('same_bar_policy')
    if contract_id in ('nautilus_candle_vertices_v1','nautilus_candle_liquidity_v2'):
        native=metadata.get('nautilus_candle_execution_v2' if contract_id=='nautilus_candle_liquidity_v2' else 'nautilus_candle_execution_v1',{})
        path=native.get('profile',{}).get('path')
    result=sequence_assumptions(contract_id, path=path)
    retired = metadata.get("retired_execution_model")
    if result is not None and retired in ("static_legacy", "portfolio_native_vectorized", "legacy_portfolio"):
        result.update(lifecycle_status="RETIRED", retired_model=retired)
        if not result["summary"].startswith("RETIRED"):
            result["summary"] = f"RETIRED for new strategies ({retired}). " + result["summary"]
    if contract_id in ('nautilus_candle_vertices_v1','nautilus_candle_liquidity_v2'):
        price_grid = native.get('price_grid')
        if isinstance(price_grid, Mapping):
            result.update(price_grid_policy=price_grid['policy'], projected_vertex_count=price_grid['projected_vertex_count'],
                          projected_command_count=price_grid['projected_command_count'])
            if price_grid['policy'] == 'round_to_tick':
                result['summary'] += ' Candle and supplied order prices use the declared native tick projection.'
    if (result is not None and contract_id=='nautilus_candle_liquidity_v2'
            and native.get('profile',{}).get('stop_market_activation')=='persistent_native_market_v1'):
        result.update(stop_market_activation='persistent_native_market_v1',
            stop_activation_owner='QuantBT_observed_quote_latch_cancel_ACK_and_native_IOC_children',
            stop_fill_authority='NATIVE_L2_CAPACITY_FEES_AND_CASH_NO_ADAPTER_FILLS')
    return result


def warn_legacy_sequence(contract_id):
    if contract_id in LEGACY or contract_id in ('dca_ladder_legacy_v1', DCA_CLOSE_INGRESS):
        warnings.warn(sequence_assumptions(contract_id)['summary'], RetiredSequenceWarning, stacklevel=3)
