"""Reject execution inputs a public bar route cannot consume."""
from collections.abc import Mapping

_SIGNAL = frozenset(("signal", "signal_col"))
_BAR_CONTEXT = frozenset(("datetime_index", "symbols"))
_PRICE_MAPS = frozenset(("closes", "highs", "lows"))
_SINGLE = _SIGNAL | _BAR_CONTEXT
_BRACKET = _SINGLE | {"intent", "intent_cols", "session_tape", "funding_event_timestamps", "funding_event_rates"}
_CONSUMED = {
    **dict.fromkeys(("single_signal", "pct_equity", "signal_notional", "dca_ladder", "nautilus_validation"), _SINGLE),
    "portfolio": _BAR_CONTEXT | _PRICE_MAPS | {"positions"},
    "orders": _BAR_CONTEXT | {"orders", "order_commands", "prepared_market", "prepared_instruments"},
    "native_event_strategy": _BAR_CONTEXT | {"strategy"},
    **dict.fromkeys(("intrabar_bracket_reference", "intrabar_bracket", "intrabar_bracket_rust"), _BRACKET),
    **dict.fromkeys(("native_event_dca_grid", "native_event_bracket_orders", "nautilus_dca_grid",
                     "nautilus_bracket_orders"), _BAR_CONTEXT),
    "fill_replay": _BAR_CONTEXT | {"fill_replay", "funding_replay"},
    "basket": _SINGLE | _PRICE_MAPS | {"basket"},
    "arbitrage": _SINGLE | _PRICE_MAPS | {"hedge_ratios"},
    "walk_forward": _SINGLE | _PRICE_MAPS | {"positions", "hedge_ratios", "params", "param_ranges"},
    "options": frozenset({"chain", "instruments", "packages", "strategy_run", "underlying", "hedge_policy",
                          "net_option_delta", "settlement_events", "conversion_rates", "prepared_cache"}),
}
_CLOSE_TARGETS=frozenset(('portfolio','single_signal','pct_equity','signal_notional','dca_ladder','nautilus_validation'))
_INTRABAR_ROLES=frozenset(('entry_signal','signal','entry_side','entry_size','stop_value',
    'take_profit_value','trailing_value','technical_exit','exit_long','exit_short'))


def validate_intrabar_intent_columns(columns):
    if columns is None:return
    if not isinstance(columns,Mapping):
        raise TypeError('intrabar intent_cols requires a mapping of supported roles to columns')
    unused=sorted((key for key in columns if key not in _INTRABAR_ROLES),key=str)
    if unused:
        raise ValueError(f'unsupported intrabar intent roles {unused}; use stop_value/take_profit_value/trailing_value '
                         'for protection. Limit-entry orders require an explicit event endpoint.')


def validate_bar_execution_inputs(mode,inputs):
    if mode == 'orders' and inputs.get('orders') is not None and inputs.get('order_commands') is not None:
        raise ValueError('pass either orders or order_commands; two static sources cannot shadow each other')
    consumed=_CONSUMED.get(mode)
    if consumed is None:return
    unused=sorted(name for name,value in inputs.items() if value is not None and name not in consumed)
    if unused:
        raise ValueError(f"{mode} does not consume execution inputs {unused}; select the endpoint that owns them. "
                         "Portfolio/target matrices do not implement TP, limit or conditional orders; "
                         "use an explicit event or intrabar intent contract.")
    if mode in ('intrabar_bracket_reference','intrabar_bracket','intrabar_bracket_rust'):
        validate_intrabar_intent_columns(inputs.get('intent_cols'))
        if inputs.get('intent') is not None and any(inputs.get(key) is not None for key in ('signal','signal_col','intent_cols')):
            raise ValueError('explicit intent owns entry and protection; do not supply signal, signal_col or intent_cols alongside it')


def validate_bar_execution_configuration(mode,execution_contract,*,backend=None,portfolio_mode='longshort'):
    if mode.lower().strip() in _CLOSE_TARGETS and execution_contract is not None:
        raise ValueError(f"{mode} does not consume execution_contract; V4 applies to explicit event orders/callbacks. "
                         "A target or legacy ladder endpoint cannot become chronological by passing this option.")
    if mode.lower().strip()=='portfolio':
        from .portfolio_validation import validate_portfolio_backend_mode
        validate_portfolio_backend_mode(portfolio_mode,backend)
