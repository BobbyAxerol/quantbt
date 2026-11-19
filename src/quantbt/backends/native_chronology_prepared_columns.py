"""Native V2 output column/schema validation; no financial or metric reduction."""
from collections.abc import Mapping
import math

import numpy as np

from .native_event_chronology_wire import _integer, _need, I64_MIN, I64_MAX, U64_MAX

OUTPUT_SCHEMA = "quantbt.native_event.chronological_output.v2"
REQUEST_SCHEMA = "native-chronological-request-v2"
SCORE_FLOATS = ("final_equity", "total_fee", "total_turnover", "total_funding",
                "max_initial_margin", "max_maintenance_margin")
COUNTS = ("fill_count", "event_count", "rejected_count", "canceled_count")
METRIC_COUNTS = (*COUNTS, "sample_count")
METRIC_FLOATS = ("annualization_factor", "risk_free_rate", "total_return", "cagr",
    "mean_return", "variance", "sharpe", "sortino", "max_drawdown", "calmar", "omega",
    "profit_factor", "average_gross_exposure", "final_equity", "turnover", "total_fee", "total_funding")
METRIC_STRINGS = ("return_frequency", "zero_variance_policy", "short_run_policy",
                  "trade_count_definition", "zero_base_return_policy")
METRIC_FIELDS = {"native_metric_" + name for name in
    (*METRIC_COUNTS, *METRIC_FLOATS, *METRIC_STRINGS, "contract_version", "variance_ddof", "liquidated")}
BASE_FIELDS = {"schema", "request_schema", "request_version", "protocol_version", "output_version",
    "request_fingerprint", "template_fingerprint", "policy_fingerprint", "output_profile",
    "audit_complete", "retain_paths", "retain_detail", "detail_row_limit", "detail_retention",
    "terminal_state_v1", "chronology", "final_positions", "liquidated", "liquidation_bar",
    "liquidation_reason", *SCORE_FLOATS, *COUNTS, *METRIC_FIELDS}
PATH_FIELDS = ("equity", "positions", "fees", "turnover", "funding", "initial_margin", "maintenance_margin")
FILL_INTS = ("bar", "order_id", "symbol", "side", "order_type", "reason", "ambiguity")
FILL_FLOATS = ("qty", "price", "fee")
EVENT_INTS = ("bar", "kind", "status", "order_id", "target_id", "symbol", "reject_code")
DETAIL_FIELDS = {*("fill_" + name for name in (*FILL_INTS, *FILL_FLOATS)),
                 *("event_" + name for name in EVENT_INTS)}
TERMINAL_INTS = ("command_index", "sorted_index", "original_index", "command_bar", "action",
    "order_id", "target_id", "symbol", "side", "order_type", "tif", "parent_id", "group_id",
    "oco_id", "activation", "expires_bar", "status", "reject_code", "qty_semantics", "event_kind",
    "bar", "command_canceled_order_count")
TERMINAL_BOOLS = ("reduce_only", "processed", "working_state_available", "active", "waiting_parent", "trigger_armed")
TERMINAL_FLOATS = ("qty", "remaining_qty", "price", "trigger")
TERMINAL_FIELDS = {"version", "schema", "canceled_order_count", "canceled_event_count",
    "canceled_orders_by_bar", *TERMINAL_INTS, *TERMINAL_BOOLS, *TERMINAL_FLOATS}
PUBLIC_SCORE_FIELD = "public_event_score_v1"
PUBLIC_SCORE_SCHEMA = "public-event-scalar-score-v1"
PUBLIC_SCORE_POLICY_FIELDS = frozenset(("schema", "policy_fingerprint", "trading_days",
    "bar_annualization", "elapsed_days", "first_ns", "last_ns", "bars"))
PUBLIC_SCORE_INTS = ("max_dd_duration_days", "avg_dd_duration_days", "num_trades")
PUBLIC_SCORE_FLOATS = ("initial_capital", "final_equity", "total_return_pct", "cagr_pct",
    "sharpe", "sortino", "calmar", "omega", "max_drawdown_pct", "avg_drawdown_pct",
    "profit_factor", "long_hitrate_pct", "short_hitrate_pct", "avg_win_pct", "avg_loss_pct",
    "expectancy_pct", "max_initial_margin", "max_maintenance_margin")
PUBLIC_SCORE_WORK_INTS = ("entered_marks", "completed_marks", "bar_samples", "daily_samples",
    "finalization_attempts", "selected_samples")
PUBLIC_SCORE_WORK_FIELDS = (*PUBLIC_SCORE_WORK_INTS, "finalized", "selected_population", "invalid_reason")
PUBLIC_SCORE_FIELDS = PUBLIC_SCORE_POLICY_FIELDS | {
    *("score_" + name for name in (*PUBLIC_SCORE_INTS, *PUBLIC_SCORE_FLOATS)),
    *("reducer_" + name for name in PUBLIC_SCORE_WORK_FIELDS)}
_NS_PER_DAY = 86_400_000_000_000
_PERCENTAGE_TOLERANCE = 1e-9


def _array(value, dtype, size, name, *, finite=False):
    _need(isinstance(value, np.ndarray) and not np.ma.isMaskedArray(value)
          and value.dtype == np.dtype(dtype) and value.ndim == 1 and len(value) == size,
          f"exact {name} dtype/shape")
    _need(not finite or np.isfinite(value).all(), f"finite {name}")
    return value


def _fingerprint(value):
    _need(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
          "exact hexadecimal fingerprint")
    return value


def _public_score_policy(policy, fingerprint, closing_ns):
    _need(isinstance(policy, Mapping) and set(policy) == PUBLIC_SCORE_POLICY_FIELDS,
          "exact admitted public score policy fields")
    _need(type(policy["schema"]) is str and policy["schema"] == PUBLIC_SCORE_SCHEMA,
          "public score schema")
    _need(_fingerprint(policy["policy_fingerprint"]) == _fingerprint(fingerprint),
          "admitted public score fingerprint")
    _integer(policy["trading_days"], 1)
    _need(_integer(policy["bars"], 1, U64_MAX) == len(closing_ns), "public score bar count")
    first = _integer(policy["first_ns"], I64_MIN + 1)
    last = _integer(policy["last_ns"], I64_MIN + 1)
    _need(first == int(closing_ns[0]) and last == int(closing_ns[-1])
          and 0 <= last - first <= I64_MAX, "public score closing clock projection")
    for name in ("bar_annualization", "elapsed_days"):
        _need(type(policy[name]) is float and math.isfinite(policy[name]), "public score f64 " + name)
    _need(policy["bar_annualization"] > 0.0 and policy["elapsed_days"] >= 0.0,
          "public score annualization/duration")
    # The public policy truncates submicroseconds before Timedelta.total_seconds().
    span = last - first
    seconds = span // _NS_PER_DAY * 86_400 + span % _NS_PER_DAY // 1_000_000_000
    elapsed = (seconds + (span % 1_000_000_000 // 1_000) / 1_000_000.0) / 86_400.0
    _need(policy["elapsed_days"] == elapsed, "public score elapsed clock projection")


def _public_score(payload, policy, fingerprint, closing_ns, n_symbols):
    if policy is None:
        _need(fingerprint is None and PUBLIC_SCORE_FIELD not in payload, "unrequested public score sidecar")
        return set()
    _public_score_policy(policy, fingerprint, closing_ns)
    score = payload.get(PUBLIC_SCORE_FIELD)
    _need(isinstance(score, Mapping) and set(score) == PUBLIC_SCORE_FIELDS, "exact public score fields")
    for name in PUBLIC_SCORE_POLICY_FIELDS:
        _need(type(score[name]) is type(policy[name]) and score[name] == policy[name],
              "admitted public score policy " + name)
    for name in PUBLIC_SCORE_FLOATS:
        value = score["score_" + name]
        _need(type(value) is float and (math.isfinite(value)
              or name in {"sortino", "omega", "profit_factor"} and value == math.inf),
              "public score f64 metric " + name)
    for name in PUBLIC_SCORE_INTS:
        _integer(score["score_" + name])
    _need(score["score_initial_capital"] > 0.0, "positive public score initial capital")
    for name in ("final_equity", "max_initial_margin", "max_maintenance_margin"):
        _need(score["score_" + name] == payload[name], "public score/account projection " + name)
    _need(score["score_profit_factor"] == score["score_omega"], "public score shared loss ratio")
    for name in ("long_hitrate_pct", "short_hitrate_pct"):
        _need(0.0 <= score["score_" + name] <= 100.0 + _PERCENTAGE_TOLERANCE,
              "public score activity hitrate " + name)
    # Native sums positive drawdowns sequentially; a fixed tolerance can reject
    # a valid long plateau. Bound accumulation and final percentage scaling.
    rounding = (len(closing_ns) + 3) * 2.0**-53
    accumulation_error = (score["score_max_drawdown_pct"] * rounding / (1.0 - rounding)
                          if rounding < 1.0 else math.inf)
    drawdown_tolerance = max(_PERCENTAGE_TOLERANCE, accumulation_error)
    _need(score["score_max_drawdown_pct"] >= 0.0
          and 0.0 <= score["score_avg_drawdown_pct"] <= score["score_max_drawdown_pct"] + drawdown_tolerance
          and score["score_avg_win_pct"] >= 0.0 and score["score_avg_loss_pct"] <= 0.0,
          "public score drawdown/return ranges")
    bars = len(closing_ns)
    days = closing_ns // _NS_PER_DAY
    daily_returns = int(np.count_nonzero(days[1:] != days[:-1]))
    _need(0 <= score["score_avg_dd_duration_days"] <= score["score_max_dd_duration_days"] <= daily_returns,
          "public score observed daily durations")
    _need(n_symbols <= score["score_num_trades"] <= min(I64_MAX, n_symbols * bars),
          "public score legacy activity count")
    for name in PUBLIC_SCORE_WORK_INTS:
        _integer(score["reducer_" + name], maximum=U64_MAX)
    _need(score["reducer_entered_marks"] == score["reducer_completed_marks"] == bars
          and score["reducer_finalization_attempts"] == 1
          and type(score["reducer_finalized"]) is bool and score["reducer_finalized"]
          and score["reducer_invalid_reason"] is None, "complete public score reducer work")
    # The reducer can skip nonfinite returns; never reconstruct them from paths.
    _need(1 <= score["reducer_bar_samples"] <= bars
          and 0 <= score["reducer_daily_samples"] <= daily_returns, "public score sample support")
    population = "daily_returns" if daily_returns else "bar_returns"
    samples = score["reducer_daily_samples"] if daily_returns else score["reducer_bar_samples"]
    _need(type(score["reducer_selected_population"]) is str
          and score["reducer_selected_population"] == population
          and score["reducer_selected_samples"] == samples, "public score selected population/count")
    return {PUBLIC_SCORE_FIELD}


def validate_clocks(opening, closing, n_symbols):
    _integer(n_symbols, 1)
    _need(isinstance(opening, np.ndarray) and opening.ndim == 1 and len(opening) > 0, "opening calendar")
    n = len(opening)
    _array(opening, np.int64, n, "opening clocks"); _array(closing, np.int64, n, "closing clocks")
    _need(np.all(opening > I64_MIN) and np.all(closing > I64_MIN) and np.all(opening < closing)
          and np.all(opening[1:] >= closing[:-1]), "nonoverlapping exact calendar")


def _retention(value):
    _need(isinstance(value, Mapping) and set(value) == {"row_limit", "retained_rows", "dropped_rows", "truncated"},
          "exact detail retention fields")
    limit = _integer(value["row_limit"], maximum=U64_MAX)
    kept = _integer(value["retained_rows"], maximum=U64_MAX)
    dropped = _integer(value["dropped_rows"], maximum=U64_MAX)
    _need(kept <= limit and type(value["truncated"]) is bool
          and value["truncated"] == (dropped > 0), "retention support identity")
    return kept, dropped


def _terminal(payload, n_bars):
    state = payload["terminal_state_v1"]
    if state is None:
        return set()
    _need(isinstance(state, Mapping) and set(state) == TERMINAL_FIELDS, "exact terminal fields")
    _need(state["schema"] == "terminal-command-slots-v1" and type(state["version"]) is int
          and state["version"] == 1, "terminal schema")
    _need(isinstance(state["command_index"], np.ndarray), "terminal command array")
    size = len(state["command_index"])
    aliases = {"version": "terminal_state_version", "schema": "terminal_state_schema",
        "canceled_order_count": "canceled_order_count", "canceled_event_count": "canceled_event_count",
        "canceled_orders_by_bar": "canceled_orders_by_bar",
        "command_canceled_order_count": "terminal_canceled_order_count"}
    for name in (*TERMINAL_INTS, *TERMINAL_BOOLS, *TERMINAL_FLOATS):
        dtype = np.bool_ if name in TERMINAL_BOOLS else np.float64 if name in TERMINAL_FLOATS else np.int64
        _array(state[name], dtype, size, "terminal " + name)
        aliases.setdefault(name, "terminal_" + name)
    _array(state["canceled_orders_by_bar"], np.int64, n_bars, "terminal cancellation calendar")
    for name in ("canceled_order_count", "canceled_event_count"):
        _integer(state[name])
    for name, alias in aliases.items():
        _need(alias in payload, "terminal alias missing " + alias)
        value = state[name]
        _need((isinstance(payload[alias], np.ndarray) and value.dtype == payload[alias].dtype
               and value.shape == payload[alias].shape and np.array_equal(value, payload[alias], equal_nan=True))
              if isinstance(value, np.ndarray)
              else type(payload[alias]) is type(value) and payload[alias] == value,
              "terminal alias mismatch " + alias)
    return set(aliases.values())


def validate_packet(payload, *, opening_ns, closing_ns, n_symbols,
                    request_fingerprint, template_fingerprint, policy_fingerprint,
                    public_score_policy=None, public_score_fingerprint=None):
    validate_clocks(opening_ns, closing_ns, n_symbols)
    _need(isinstance(payload, Mapping) and all(type(name) is str for name in payload), "output mapping")
    _need(BASE_FIELDS <= set(payload), "complete native output header")
    _need(payload["schema"] == OUTPUT_SCHEMA and payload["request_schema"] == REQUEST_SCHEMA, "output schema")
    for name, expected in (("request_version", 2), ("output_version", 1), ("protocol_version", 1)):
        _need(type(payload[name]) is int and payload[name] == expected, "native version " + name)
    for name, expected in (("request_fingerprint", request_fingerprint), ("template_fingerprint", template_fingerprint),
                           ("policy_fingerprint", policy_fingerprint)):
        _need(_fingerprint(payload[name]) == _fingerprint(expected), "admitted identity " + name)
    profile = payload["output_profile"]; n_bars = len(opening_ns)
    _need(type(profile) is str and profile in {"score", "compact", "audit"}, "output profile")
    detail = profile == "audit"; paths = profile != "score"
    _need(type(payload["retain_paths"]) is bool and payload["retain_paths"] == paths
          and type(payload["retain_detail"]) is bool and payload["retain_detail"] == detail, "profile retention")
    for name in SCORE_FLOATS:
        _need(type(payload[name]) is float and math.isfinite(payload[name]), "finite accounting " + name)
    for name in ("total_fee", "total_turnover", "max_initial_margin", "max_maintenance_margin"):
        _need(payload[name] >= 0.0, "nonnegative accounting " + name)
    for name in COUNTS: _integer(payload[name])
    _array(payload["final_positions"], np.float64, n_symbols, "final positions", finite=True)
    _need(type(payload["liquidated"]) is bool, "liquidation boolean")
    bar = _integer(payload["liquidation_bar"], -1, n_bars - 1)
    reason = _integer(payload["liquidation_reason"], 0, 3)
    _need((bar >= 0 and reason > 0) if payload["liquidated"] else (bar == -1 and reason == 0), "liquidation identity")
    if payload["liquidated"]:
        _need(payload["final_equity"] == 0.0 and np.all(payload["final_positions"] == 0.0), "zero-equity terminal convention")
    _need(type(payload["native_metric_contract_version"]) is int and payload["native_metric_contract_version"] == 2, "native metric version")
    for name in METRIC_FLOATS:
        _need(type(payload["native_metric_" + name]) is float, "native f64 metric " + name)
    for name in METRIC_COUNTS: _integer(payload["native_metric_" + name], maximum=U64_MAX)
    for name in METRIC_STRINGS: _need(type(payload["native_metric_" + name]) is str, "metric policy " + name)
    _need(payload["native_metric_return_frequency"] in {"daily", "per_bar"}
          and payload["native_metric_zero_base_return_policy"] in {"native_skip_zero_base_v1", "legacy_zero_base_v1"}
          and payload["native_metric_zero_variance_policy"] == payload["native_metric_short_run_policy"] == "return_zero"
          and payload["native_metric_trade_count_definition"] == "committed_fills", "native metric policies")
    _integer(payload["native_metric_variance_ddof"], 0, 1)
    _need(math.isfinite(payload["native_metric_annualization_factor"]) and payload["native_metric_annualization_factor"] > 0
          and math.isfinite(payload["native_metric_risk_free_rate"]), "metric convention")
    _need(type(payload["native_metric_liquidated"]) is bool and payload["native_metric_liquidated"] == payload["liquidated"], "metric liquidation")
    for metric, source in (("final_equity", "final_equity"), ("turnover", "total_turnover"),
        ("total_fee", "total_fee"), ("total_funding", "total_funding"), *((name, name) for name in COUNTS)):
        _need(payload["native_metric_" + metric] == payload[source], "metric/account projection " + source)
    allowed = set(BASE_FIELDS) | _public_score(payload, public_score_policy, public_score_fingerprint,
                                              closing_ns, n_symbols)
    if paths:
        allowed.update(PATH_FIELDS)
        for name in PATH_FIELDS:
            _array(payload.get(name), np.float64, n_bars * n_symbols if name == "positions" else n_bars,
                   "path " + name, finite=True)
        _need(payload["equity"][-1] == payload["final_equity"]
              and np.array_equal(payload["positions"][-n_symbols:], payload["final_positions"]), "terminal path projection")
    if detail:
        _integer(payload["detail_row_limit"], maximum=U64_MAX)
        kept, dropped = _retention(payload["detail_retention"])
        _need(payload["detail_retention"]["row_limit"] == payload["detail_row_limit"], "detail requested limit")
        allowed.update(DETAIL_FIELDS)
        for prefix, ints, floats in (("fill_", FILL_INTS, FILL_FLOATS), ("event_", EVENT_INTS, ())):
            _need(isinstance(payload.get(prefix + "bar"), np.ndarray), "native detail array")
            size = len(payload[prefix + "bar"])
            for name in ints: _array(payload.get(prefix + name), np.int64, size, prefix + name)
            for name in floats: _array(payload.get(prefix + name), np.float64, size, prefix + name, finite=True)
            bars = payload[prefix + "bar"]
            _need(np.all((bars >= 0) & (bars < n_bars)) and np.all(bars[1:] >= bars[:-1]), "ordered native detail bars")
        fills, events = len(payload["fill_bar"]), len(payload["event_bar"])
        _need(kept == fills + events and fills <= payload["fill_count"] and events <= payload["event_count"]
              and dropped == payload["fill_count"] + payload["event_count"] - kept, "native detail coverage")
        _need(np.isin(payload["fill_side"], (-1, 1)).all() and (payload["fill_qty"] > 0).all()
              and (payload["fill_price"] > 0).all() and (payload["fill_fee"] >= 0).all()
              and ((payload["fill_symbol"] >= 0) & (payload["fill_symbol"] < n_symbols)).all()
              and np.isin(payload["fill_order_type"], (0, 1, 2, 3)).all()
              and (payload["fill_reason"] >= 0).all() and (payload["fill_ambiguity"] >= 0).all(), "actual fill units")
        _need(np.isin(payload["event_kind"], tuple(range(8))).all()
              and np.isin(payload["event_status"], (0, 1, 2, 3)).all()
              and ((payload["event_symbol"] >= -1) & (payload["event_symbol"] < n_symbols)).all()
              and ((payload["event_reject_code"] >= 0) & (payload["event_reject_code"] <= 8)).all(), "native event units")
        allowed.update(_terminal(payload, n_bars))
    else:
        _need(payload["detail_row_limit"] is None and payload["detail_retention"] is None
              and payload["terminal_state_v1"] is None and payload["chronology"] is None
              and payload["audit_complete"] is None, "non-audit omission is explicit")
    _need(set(payload) == allowed, "exact profile fields; no missing or unknown output")
