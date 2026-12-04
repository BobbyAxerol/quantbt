"""Cold fixed-control history/retention/prefix checks, never account execution.

Inputs are read_packet(...).result and the corresponding authenticated typed
envelopes. These checks establish concordance, not independent financial truth.
"""
from collections.abc import Mapping
from dataclasses import asdict, replace
import struct
from types import SimpleNamespace

import numpy as np

from quantbt.backends.financial_observations import (
    FinancialObservationHistory, _NATIVE_DTYPES, lower_financial_observation_plan,
)
from .controller_bound_history import ARRAY_DOMAINS
from .controller_controls import prefix_request, request_sha256
from .controller_controls_output import FINANCIAL_FIELDS, validate_controller_output
from .controller_output_reports import metadata_values
from .limited165.wire_schema import roster

# native_currency/transaction.rs and operations.rs retain postings only in Audit.
POSTING_ARRAYS = frozenset(("posting_metadata", "posting_counts", "position_posting_keys",
                            "position_posting_lots", "position_posting_basis"))
# orders/execution_v1/output.rs gates these details on Audit, not their counters.
ORDER_OMISSIONS = frozenset((
    "report_ids", "report_ids_valid", "report_keys", "report_keys_valid", "report_times",
    "report_quantities", "report_quantities_valid", "report_fill_delta_lots",
    "report_fill_price_ticks", "report_fill_price_valid", "report_codes", "report_codes_valid",
    "report_sides", "report_sides_valid", "report_fee_report_ids", "report_fee_currencies",
    "report_fee_counts", "report_reasons", "report_definitions", "account_report_ids",
    "account_report_times", "account_operation_ptr", "account_operation_ids",
    "account_report_delivered",
))
FAMILIES = {"accounts": "account_offsets", "wallets": "wallet_offsets",
            "positions": "position_offsets", "prices": "price_offsets"}
# FinancialObservationClockV1 in native_currency/observations.rs, also enforced
# by financial_observations._clock_rows: opening=0, event=1, grid=4, closing=5.
OPENING, EVENT, GRID, CLOSING = 0, 1, 4, 5


def _need(condition, path):
    if not condition:
        raise ValueError("actual history: " + path)


def _fields(value, names, path):
    _need(type(value) is SimpleNamespace, path + " cold namespace required")
    fields = vars(value)
    _need(set(fields) == set(names), path + " field roster")
    return fields


def _same(left, right, path, depth=0):
    _need(depth <= 24, path + " nesting budget")
    if type(left) is np.ndarray or type(right) is np.ndarray:
        _need(type(left) is type(right) is np.ndarray and not left.dtype.hasobject
              and left.shape == right.shape and left.dtype == right.dtype
              and left.tobytes() == right.tobytes(), path + " array differs")
    elif isinstance(left, Mapping) and isinstance(right, Mapping):
        _need(set(left) == set(right), path + " mapping roster")
        for key in left:
            _need(type(key) is str, path + " string keys required")
            _same(left[key], right[key], path + "." + key, depth + 1)
    elif type(left) is SimpleNamespace and type(right) is SimpleNamespace:
        _same(vars(left), vars(right), path, depth + 1)
    elif type(left) in (list, tuple) and type(right) in (list, tuple):
        _need(len(left) == len(right), path + " sequence length")
        for index, (a, b) in enumerate(zip(left, right)):
            _same(a, b, path + "[" + str(index) + "]", depth + 1)
    else:
        _need(type(left) is type(right) and type(left) in (type(None), bool, int, float, str, bytes),
              path + " scalar type")
        equal = struct.pack(">d", left) == struct.pack(">d", right) if type(left) is float else left == right
        _need(equal, path + " value differs")


def _snapshot(history, index):
    buffers = history.buffers
    values = {name: buffers[name][index:index+1] for name, (_, family, _) in ARRAY_DOMAINS.items()
              if family == "snapshots"}
    for family, offset in FAMILIES.items():
        start, end = map(int, buffers[offset][index:index+2])
        values.update({name: buffers[name][start:end] for name, (_, group, _) in ARRAY_DOMAINS.items()
                       if group == family})
    return dict(buffers=values, issues=history.issues[index])


def _state(snapshot):
    return dict(issues=snapshot["issues"], buffers={k:v for k,v in snapshot["buffers"].items()
                if k not in {"clocks", "identities", "kinds"}})


def validate_history(result, request):
    """Return a validated immutable FinancialObservationHistory from a cold result.

    Exact native/public layouts come from the production adapter, not guessed
    widths. Fixed-request boundary kinds remain separate even at equal clocks.
    """
    native = _fields(result.native, FINANCIAL_FIELDS, "native")
    _need(native["status"] == "COMPLETE", "native.status must be COMPLETE")
    financial = request.financial
    plan = lower_financial_observation_plan(financial.observation_plan, as_of=financial.as_of)
    _need(plan is not None and plan["schema_version"] == 1 and plan["capture_events"] is True,
          "fixed V1 event observation plan required")
    _same(result.metadata, metadata_values(request), "metadata")
    raw = native["observation_history"]
    _fields(raw, {*_NATIVE_DTYPES, "schema_version", "complete", "issues"}, "native.history")
    _need(raw.complete is True, "native.history incomplete")
    history = FinancialObservationHistory.from_native(raw)
    public = _fields(result.observation_history, ("header", "buffers"), "public.history")
    _same(history.header, public["header"], "public.history.header")
    _same(history.buffers, public["buffers"], "public.history.buffers")
    buffers, opening, closing = history.buffers, plan["opening_at"], financial.as_of
    times, kinds = buffers["clocks"][:, 0], buffers["kinds"]
    _need(2 <= len(times) <= plan["maximum_snapshots"], "history snapshot count")
    _need(np.all((times >= opening) & (times <= closing)), "history outside request horizon")
    _need(np.array_equal(np.flatnonzero(kinds == OPENING), [0]) and int(times[0]) == opening,
          "opening boundary missing, repeated or displaced")
    _need(np.array_equal(np.flatnonzero(kinds == CLOSING), [len(times)-1])
          and int(times[-1]) == closing, "closing boundary missing, repeated or displaced")
    _need(tuple(map(int, times[kinds == GRID])) == plan["grid_times"], "exact grid boundaries")
    _need(np.isin(kinds, (OPENING, EVENT, GRID, CLOSING)).all()
          and not buffers["flow_counts"].any(), "unexpected fixed-request flow/kind")
    _need(buffers["valid"].all() and buffers["account_valid"].all()
          and not any(history.issues), "fixed-request invalid valuation/issues")
    terminal = _snapshot(history, len(times)-1)["buffers"]
    _same(float(terminal["nav"][0]), native["nav"], "terminal NAV")
    for name in ("account_ids", "account_nav", "account_valid", "wallet_keys", "wallet_counts",
                 "position_keys", "position_lots", "position_basis"):
        target = {"account_valid": "account_nav_valid", "wallet_keys": "balance_keys",
                  "wallet_counts": "balance_counts"}.get(name, name)
        value = native[target]
        _need(type(value) is np.ndarray, "terminal native." + target)
        _same(terminal[name].reshape(-1), value, "terminal " + name)
    return history


def _order_fields(value):
    authority = roster()["classes"]["OrderExecutionOutputCore"]
    names = set(authority["getters"]) | set(authority["methods"]) | {
        "business_responses", "report_frontiers"}
    return _fields(value, names, "order_execution")


def compare_retention(baseline, candidate, *, baseline_request, candidate_request):
    """Compare B07/B08 cold retained facts with B01; return explicit omissions."""
    validate_history(baseline, baseline_request)
    validate_history(candidate, candidate_request)
    mode = candidate_request.financial.retention
    _need(baseline_request.financial.retention == "audit" and mode in {"compact", "score"},
          "audit baseline and compact/score candidate required")
    restored = replace(candidate_request, financial=replace(candidate_request.financial, retention="audit"))
    _same(asdict(baseline_request), asdict(restored), "retention request")
    a, b = vars(baseline.native), vars(candidate.native)
    for name in FINANCIAL_FIELDS:
        if name in POSTING_ARRAYS or name == "carry_trace" and mode == "score":
            _need(type(a[name]) is np.ndarray, "baseline detail " + name)
            _same(a[name][:0], b[name], "explicit empty " + name)
        elif name == "audit_posting_rows":
            _same(b[name], 0, "omitted audit_posting_rows")
        elif name not in {"order_execution", "bar_controller"}:
            _same(a[name], b[name], "native." + name)
    for native, mode_name in ((baseline.native, "audit"), (candidate.native, mode)):
        validate_controller_output(native.bar_controller, require_full_audit=mode_name == "audit")
    # bar_audit counts every suppressed row under non-Audit retention.
    _same(b["bar_controller"]["audit_dropped"],
          a["bar_controller"]["audit_dropped"] + len(a["bar_controller"]["audit"]),
          "controller omitted audit row count")
    excluded = {"audit", "audit_detail_status", "audit_dropped"}
    _same({k:v for k,v in a["bar_controller"].items() if k not in excluded},
          {k:v for k,v in b["bar_controller"].items() if k not in excluded}, "controller facts")
    left, right = _order_fields(a["order_execution"]), _order_fields(b["order_execution"])
    _same(left["reports_available"], True, "baseline reports_available")
    _same(right["reports_available"], False, "omitted reports_available")
    for name in left:
        if name in ORDER_OMISSIONS:
            _same(right[name], None, "omitted order." + name)
            _need(left[name] is not None, "baseline audit detail missing: " + name)
        elif name != "reports_available":
            _same(left[name], right[name], "order." + name)
    _same(baseline.observation_history, candidate.observation_history, "retained public history")
    _same({k:v for k,v in baseline.metadata.items() if k != "retention"},
          {k:v for k,v in candidate.metadata.items() if k != "retention"}, "retained metadata")
    return dict(status="PASS_RETAINED_FACTS", retention=mode,
                omitted_native=sorted(POSTING_ARRAYS | {"audit_posting_rows"}
                                      | ({"carry_trace"} if mode == "score" else set())),
                omitted_order=sorted(ORDER_OMISSIONS), omitted_controller=["audit", "audit_detail_status"],
                controller_audit_dropped=b["bar_controller"]["audit_dropped"])


def compare_prefix(results, requests, *, cutoff):
    """Compare actual B05/B09 prefixes, then B10/B11 history, audit and state.

    Only kind-5 closing rows are excluded from tape comparison. Their state is
    checked against the last actual full-run row at cutoff; no interpolation.
    Metadata valuation_asof_ns and each history's closing boundary are the only
    horizon differences allowed. Request/capture identities are not rewritten.
    """
    names = ("B05", "B09", "B10", "B11")
    _need(type(cutoff) is int, "prefix cutoff must be int")
    _need(set(names) <= set(results) and set(names) <= set(requests), "four prefix controls required")
    for name in names:
        _need(requests[name].financial.retention == "audit", name + " requires audit retention")
    _need(request_sha256(requests["B05"]) != request_sha256(requests["B09"]),
          "full requests must retain the future mutation")
    for full, prefix in (("B05", "B10"), ("B09", "B11")):
        _need(requests[full].financial.observation_plan.opening_at < cutoff
              < requests[full].financial.as_of, "strict interior cutoff required")
        _need(request_sha256(prefix_request(requests[full], cutoff)) == request_sha256(requests[prefix]),
              prefix + " must be the exact declared prefix request")
    histories = {name: validate_history(results[name], requests[name]) for name in names}
    tapes, audits, states = {}, {}, {}
    for name, history in histories.items():
        selected = np.flatnonzero((history.buffers["clocks"][:, 0] <= cutoff)
                                  & (history.buffers["kinds"] != CLOSING))
        _need(len(selected) > 0 and int(history.buffers["clocks"][selected[-1], 0]) == cutoff,
              name + " lacks an actual cutoff snapshot")
        tapes[name] = [_snapshot(history, int(index)) for index in selected]
        states[name] = _state(tapes[name][-1])
        controller = results[name].native.bar_controller
        validate_controller_output(controller, require_full_audit=True)
        audits[name] = [row for row in controller["audit"] if row["committed_at"] <= cutoff]
        _need(bool(audits[name]), name + " nonempty actual controller audit required")
        if name in {"B10", "B11"}:
            _same(states[name], _state(_snapshot(history, len(history.buffers["nav"])-1)),
                  name + " closing cutoff state")
        _same({k:v for k,v in results["B05"].metadata.items() if k != "valuation_asof_ns"},
              {k:v for k,v in results[name].metadata.items() if k != "valuation_asof_ns"},
              name + " prefix metadata")
    for name in names[1:]:
        _same(tapes["B05"], tapes[name], name + " actual prefix history")
        _same(audits["B05"], audits[name], name + " actual prefix audit")
        _same(states["B05"], states[name], name + " actual prefix state")
    _same(results["B10"].native, results["B11"].native, "prefix native isolation facts")
    for name in ("B10", "B11"):
        controller, last = results[name].native.bar_controller, audits[name][-1]
        for field in ("actual_position_lots", "average_entry"):
            _same(controller[field], last[field], name + " terminal controller." + field)
    return dict(status="PASS_ACTUAL_FUTURE_PREFIX", cases=list(names), cutoff=cutoff,
                prefix_snapshots=len(tapes["B05"]), audit_rows=len(audits["B05"]),
                allowed_horizon_differences=["metadata.valuation_asof_ns", "kind-5 closing row"])
