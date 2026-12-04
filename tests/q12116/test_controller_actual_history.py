"""Synthetic cold histories only; no endpoint, native import or account run."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory, _NATIVE_DTYPES
from tools.q121_runtime import controller_actual_history as check
from tools.q121_runtime import controller_output_golden as golden
from tools.q121_runtime.controller_bound_history import ARRAY_DOMAINS
from tools.q121_runtime.controller_controls import HOUR, MS, pilot_roster
from tools.q121_runtime.controller_output_reports import metadata_values


def _history(request, terminal, prior=None):
    """Author boundary/event rows and ragged families in the source schema."""
    financial = request.financial
    end, cutoff = financial.as_of, 2 * HOUR + MS
    events = [(financial.observation_plan.opening_at, check.OPENING)]
    events += [(at, check.GRID) for at in financial.observation_plan.grid_times]
    events += [(at, check.EVENT) for at in (HOUR + 2 * MS, cutoff, end) if at <= end]
    events = sorted(set(events), key=lambda row: (row[0], {0:0, 1:1, 4:2}[row[1]]))
    events.append((end, check.CLOSING))
    rows = {name: [] for name in _NATIVE_DTYPES}
    for offset in check.FAMILIES.values():
        rows[offset] = [0]
    for at, kind in events:
        owner = prior if prior is not None and at <= cutoff else terminal
        rows["clocks"].extend((at, at, at, at))
        rows["identities"].extend((at + 1, 7, at + 1) if kind == check.EVENT else (0, 0, 0))
        rows["kinds"].append(kind)
        rows["nav"].append(owner.nav)
        rows["valid"].append(True)
        rows["flow_counts"].append(0)
        payload = dict(account_ids=owner.account_ids, account_nav=owner.account_nav,
            account_valid=owner.account_nav_valid, wallet_keys=owner.balance_keys,
            wallet_counts=owner.balance_counts, position_keys=owner.position_keys,
            position_lots=owner.position_lots, position_basis=owner.position_basis,
            position_value=np.zeros(len(owner.position_lots), dtype="float64"),
            position_valid=np.ones(len(owner.position_lots), dtype="bool"),
            price_keys=np.array([0, 0], dtype="uint32"),
            price_clocks=np.array([0, 0, 3 * HOUR], dtype="int64"),
            price_revisions=np.array([0], dtype="uint64"), price_values=np.array([1.001]))
        for family, offset in check.FAMILIES.items():
            fields = [name for name, (_, group, _) in ARRAY_DOMAINS.items() if group == family]
            for name in fields:
                rows[name].extend(payload[name].reshape(-1).tolist())
            name = fields[0]
            rows[offset].append(len(rows[name]) // ARRAY_DOMAINS[name][2])
    raw = NS(schema_version=1, complete=True, issues=[[] for _ in events], **{
        name: np.asarray(value, dtype=_NATIVE_DTYPES[name]) for name, value in rows.items()})
    return raw


def _public(raw):
    adapted = FinancialObservationHistory.from_native(raw)
    return NS(header=dict(adapted.header), buffers={k:v.copy() for k,v in adapted.buffers.items()})


def _result(request, *, native=None, prior=None):
    native = golden._native() if native is None else native
    native.observation_history = _history(request, native, prior)
    return NS(native=native, metadata=metadata_values(request),
              observation_history=_public(native.observation_history))


def _retained_pair(mode):
    requests = pilot_roster()
    baseline = _result(requests["B01"])
    candidate_request = requests["B07" if mode == "compact" else "B08"]
    candidate = _result(candidate_request)
    for field in check.POSTING_ARRAYS | ({"carry_trace"} if mode == "score" else set()):
        setattr(candidate.native, field, getattr(candidate.native, field)[:0])
    candidate.native.audit_posting_rows = 0
    candidate.native.bar_controller.update(audit=[], audit_detail_status="OMITTED_BY_RETENTION",
        audit_dropped=baseline.native.bar_controller["audit_dropped"]
                      + len(baseline.native.bar_controller["audit"]))
    candidate.native.order_execution.reports_available = False
    for field in check.ORDER_OMISSIONS:
        setattr(candidate.native.order_execution, field, None)
    return baseline, candidate, requests["B01"], candidate_request


def _prefix_family():
    requests = pilot_roster()
    prior, changed = golden._native(), golden._native()
    changed.nav += 1.0
    changed.account_nav = changed.account_nav.copy() + 1.0
    changed.position_lots = changed.position_lots.copy() - 20
    changed.bar_controller["actual_position_lots"] = 980
    row = deepcopy(changed.bar_controller["audit"][-1])
    row.update(committed_at=requests["B05"].financial.as_of, reason="REVERSAL_EXIT",
               actual_fill_lots=20, actual_position_lots=980)
    changed.bar_controller["audit"].append(row)
    results = {"B05": _result(requests["B05"], native=changed, prior=prior)}
    results.update({name: _result(requests[name]) for name in ("B09", "B10", "B11")})
    return results, requests, 2 * HOUR + MS


def test_complete_history_uses_all_24_flat_getters_and_exact_public_shapes():
    request = pilot_roster()["B01"]
    result = _result(request)
    history = check.validate_history(result, request)
    assert len(history.buffers) == 24
    assert history.buffers["clocks"].shape[1] == 4
    assert history.buffers["wallet_counts"].shape[1] == 7
    assert history.complete


@pytest.mark.parametrize("field", list(_NATIVE_DTYPES))
def test_missing_native_or_public_buffer_rejects(field):
    request = pilot_roster()["B01"]
    for owner in ("native", "public"):
        result = _result(request)
        if owner == "native":
            delattr(result.native.observation_history, field)
        else:
            del result.observation_history.buffers[field]
        with pytest.raises(ValueError):
            check.validate_history(result, request)


@pytest.mark.parametrize("owner", ["native", "public"])
def test_incomplete_history_rejects(owner):
    request = pilot_roster()["B01"]
    result = _result(request)
    if owner == "native":
        result.native.observation_history.complete = False
    else:
        result.observation_history.header["complete"] = False
    with pytest.raises(ValueError, match="incomplete|header"):
        check.validate_history(result, request)


@pytest.mark.parametrize("mutation", ["nav", "shape", "dtype", "offsets", "clock", "grid", "closing", "issues"])
def test_native_public_disagreement_or_invalid_history_rejects(mutation):
    request = pilot_roster()["B01"]
    result = _result(request)
    raw = result.native.observation_history
    if mutation == "nav":
        result.observation_history.buffers["nav"][1] += 1
    elif mutation == "shape":
        result.observation_history.buffers["clocks"] = raw.clocks.copy()
    elif mutation == "dtype":
        raw.kinds = raw.kinds.astype("int64")
    elif mutation == "offsets":
        raw.wallet_offsets[-1] -= 1
    elif mutation == "clock":
        raw.clocks[0] = 1
    elif mutation in {"grid", "closing"}:
        raw.kinds[np.flatnonzero(raw.kinds == (check.GRID if mutation == "grid" else check.CLOSING))[0]] = check.EVENT
        raw.identities = raw.identities.copy()
        result.observation_history = _public(raw)
    else:
        raw.issues[0].append("unavailable price")
        result.observation_history = _public(raw)
    with pytest.raises((ValueError, TypeError)):
        check.validate_history(result, request)


@pytest.mark.parametrize("field,value", [("nav", 0.0), ("status", "FAILED")])
def test_terminal_nav_and_native_status_reject(field, value):
    request = pilot_roster()["B01"]
    result = _result(request)
    setattr(result.native, field, value)
    with pytest.raises(ValueError):
        check.validate_history(result, request)


@pytest.mark.parametrize("mode", ["compact", "score"])
def test_retained_facts_allow_only_explicit_omissions(mode):
    a, b, ar, br = _retained_pair(mode)
    proof = check.compare_retention(a, b, baseline_request=ar, candidate_request=br)
    assert proof["status"] == "PASS_RETAINED_FACTS"
    assert ("carry_trace" in proof["omitted_native"]) == (mode == "score")
    assert proof["controller_audit_dropped"] == len(a.native.bar_controller["audit"])


@pytest.mark.parametrize("mode,delta", [("compact", -1), ("compact", 1), ("score", -1), ("score", 1)])
def test_retention_requires_exact_suppressed_audit_count(mode, delta):
    a, b, ar, br = _retained_pair(mode)
    b.native.bar_controller["audit_dropped"] += delta
    with pytest.raises(ValueError, match="omitted audit row count"):
        check.compare_retention(a, b, baseline_request=ar, candidate_request=br)


@pytest.mark.parametrize("field", ["nav", "status", "posting_count", "original_fill_count", "command_count",
                                   "callback_failed", "controller", "history", "report_detail", "unknown_order"])
def test_retention_mutated_facts_never_pass(field):
    a, b, ar, br = _retained_pair("score")
    if field == "nav":
        b.native.nav += 1
    elif field == "status":
        b.native.status = "UNPRICEABLE"
    elif field == "posting_count":
        b.native.posting_count += 1
    elif field in {"original_fill_count", "command_count"}:
        order = b.native.order_execution
        setattr(order, field, getattr(order, field) + 1)
    elif field == "callback_failed":
        b.native.order_execution.callback_failed = True
    elif field == "controller":
        b.native.bar_controller["actual_position_lots"] -= 1
    elif field == "history":
        raw = b.native.observation_history
        raw.nav[1] += 1
        b.observation_history = _public(raw)
    elif field == "report_detail":
        b.native.order_execution.report_fee_counts = np.array([], dtype="int64")
    else:
        b.native.order_execution.unregistered = 0
    with pytest.raises(ValueError):
        check.compare_retention(a, b, baseline_request=ar, candidate_request=br)


def test_retention_request_changes_are_not_treated_as_omissions():
    a, b, ar, br = _retained_pair("compact")
    altered = replace(br, financial=replace(br.financial, maximum_operations=255))
    with pytest.raises(ValueError, match="retention request"):
        check.compare_retention(a, b, baseline_request=ar, candidate_request=altered)


def test_actual_future_prefix_and_cutoff_accounts_match_despite_changed_terminal_nav():
    results, requests, cutoff = _prefix_family()
    assert results["B05"].native.nav != results["B09"].native.nav
    assert requests["B05"].financial.as_of != requests["B10"].financial.as_of
    proof = check.compare_prefix(results, requests, cutoff=cutoff)
    assert proof["status"] == "PASS_ACTUAL_FUTURE_PREFIX"
    assert proof["cases"] == ["B05", "B09", "B10", "B11"]


@pytest.mark.parametrize("case,field", [("B09", "nav"), ("B09", "audit"), ("B10", "state"),
                                       ("B11", "fill_count"), ("B11", "header")])
def test_actual_future_prefix_mutations_reject(case, field):
    results, requests, cutoff = _prefix_family()
    value = results[case]
    raw = value.native.observation_history
    if field == "nav":
        raw.nav[0] += 1
        value.observation_history = _public(raw)
    elif field == "audit":
        value.native.bar_controller["audit"][0]["committed_at"] += 1
    elif field == "state":
        raw.nav[-1] += 1
        value.native.nav += 1
        value.observation_history = _public(raw)
    elif field == "fill_count":
        value.native.order_execution.original_fill_count += 1
    else:
        value.metadata["valuation_asof_ns"] += 1
    with pytest.raises(ValueError):
        check.compare_prefix(results, requests, cutoff=cutoff)


def test_identical_full_requests_do_not_prove_future_causality():
    results, requests, cutoff = _prefix_family()
    requests["B09"] = requests["B05"]
    with pytest.raises(ValueError, match="future mutation"):
        check.compare_prefix(results, requests, cutoff=cutoff)
