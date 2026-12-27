"""AG535. Verify native fee and FX availability across restored session boundaries."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
import pickle
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryEvent
from quantbt.core.outcome_source import OutcomeInvalid
from tests.q12116.test_imported_product_preflight import CLOCKS, SUCCESSOR_FILL_OPERATION_ID, cases
from tests.q12116.test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance
from tests.q12116.test_physical_action_imported_receipts import _values
from tests.q12116.test_physical_action_receipts import _run
from tests.q12116.test_physical_imported_root_restore import _restore
from tests.q12116.test_imported_fx_opening_continuity import _foreign_fee, _opening_fx


def _first_diff(a, b, path_s: str = "root"):
    if type(a) is not type(b):
        return f"{path_s}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path_s}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path_s}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path_s}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path_s}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path_s
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path_p = Path(p)
        path_p.parent.mkdir(parents=True, exist_ok=True)
        with path_p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG535",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _cases_with_max_age(cross: bool, max_age: int):
    source, (root, middle, received, terminal), plan = cases(cross)
    # Set event_id=1006 FX quote's maximum_age_ns to `max_age` on source
    s_fin = source.financial
    s_events = tuple(
        replace(ev, payload=(ev.payload[0], max_age)) if ev.event_id == 1006 else ev
        for ev in s_fin.carry_bundle.events
    )
    source = replace(source, financial=replace(s_fin, carry_bundle=replace(s_fin.carry_bundle, events=s_events)))
    source = _opening_fx(source, replace(source.financial.fx[1], maximum_age_ns=max_age))
    # Sync opening FX maximum_age_ns on root/middle/received/terminal
    new_reqs = []
    for req in (root, middle, received, terminal):
        q = req.financial.fx[1]
        new_reqs.append(_opening_fx(req, replace(q, maximum_age_ns=max_age)))
    return source, tuple(new_reqs), plan


def _with_fx_event(req, event: CarryEvent):
    fin = req.financial
    return replace(req, financial=replace(fin, carry_bundle=replace(fin.carry_bundle, events=(*fin.carry_bundle.events, event))))


def _run_reconnect(source, root, terminal, plan, *, multi_hop=None):
    prior = _run(source, plan).with_action_fx_basis(source)
    prefix = pickle.loads(pickle.dumps(prior.action_prefix_for_import(), protocol=5))
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prefix)
    with NativeFinancialStreamSessionV2(root, **config) as owner:
        _advance(owner)
        saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    if multi_hop is None:
        with _restore(root, saved, config) as owner:
            owner.append(terminal, financial_clocks=CLOCKS, expected_generation=0)
            _advance(owner)
            work = owner.continuation_work()
            raw_result = owner.result(finalize=True)
            sources = (root, terminal)
    else:
        middle, received = multi_hop
        with _restore(root, saved, config) as owner:
            owner.append(middle, financial_clocks=CLOCKS, expected_generation=0)
            _advance(owner)
            saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with _restore(root, saved, config) as owner:
            owner.append(received, expected_generation=1)
            _advance(owner)
            saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with _restore(root, saved, config) as owner:
            owner.append(terminal, expected_generation=2)
            _advance(owner)
            work = owner.continuation_work()
            raw_result = owner.result(finalize=True)
            sources = (root, middle, received, terminal)
    return raw_result, sources, work


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize(
    "mode",
    ["avail_39", "avail_40", "avail_41", "no_refresh_age12", "no_refresh_age13"],
)
def test_ag535_h1a_fx_expiry_at_fee_avail_cutoff(request, cross: bool, mode: str):
    max_age = 13 if mode == "no_refresh_age13" else 12
    source, (root, _, _, terminal), plan = _cases_with_max_age(cross, max_age)
    terminal = _foreign_fee(terminal)
    if mode.startswith("avail_"):
        new_avail = int(mode.split("_")[1])
        fx = CarryEvent(766, "fx", (1, 100), 39, new_avail, 766, 0, reference="2", revision=5)
        terminal = _with_fx_event(terminal, fx)

    raw_result, sources, work = _run_reconnect(source, root, terminal, plan)
    cash = [int(row["available"]) for row in raw_result.financial_audit_page("account.terminal_balances", 0)["rows"]]
    refreshed_ok = mode in ("avail_39", "avail_40")
    valid_old = mode == "no_refresh_age13"
    avail_expected = refreshed_ok or valid_old

    if avail_expected:
        result = raw_result.with_action_fx_basis(sources)
        group = result.closed_outcomes()["closed_action"]
        status = str(group["status"])
        fixings = [
            row
            for row in group["source"]["fx_basis"]["fixings"]
            if row["kind"] == "CURRENT_FEE" and row["operation_id"] == SUCCESSOR_FILL_OPERATION_ID
        ]
        assert len(fixings) == 1
        fee_count = int(fixings[0]["reporting_count"])
        quote_rev = int(fixings[0]["quote_revision"])
        vals = [int(v) if i < 3 else float(v) for i, v in enumerate(_values(group))]
    else:
        from quantbt.core.outcome_source import OutcomeUnavailable
        with pytest.raises(OutcomeUnavailable, match="FX fixing observation is stale at actual dispatch"):
            raw_result.with_action_fx_basis(sources)
        status = "stale_outcome_unavailable"
        fee_count = -1
        quote_rev = -1
        vals = []

    got = {
        "status": status,
        "terminal_balances": cash,
        "fee_reporting_count": fee_count,
        "quote_revision": quote_rev,
        "closed_values": vals,
        "inherited_fills": int(work["inherited_nonzero_fills"]),
        "suffix_fills": int(work["physical_suffix"].original_nonzero_fills),
    }
    exp = {
        "status": "available" if avail_expected else "stale_outcome_unavailable",
        "terminal_balances": [1269, 0, 1104, 0],
        "fee_reporting_count": (2 if refreshed_ok else 1) if avail_expected else -1,
        "quote_revision": (5 if refreshed_ok else 4) if avail_expected else -1,
        "closed_values": [2, -27, 14 if refreshed_ok else 13, 0.5] if avail_expected else [],
        "inherited_fills": 1,
        "suffix_fills": 3,
    }
    diff = _first_diff(got, exp)
    assert diff is None, f"mode={mode} cross={cross} mismatch {diff}\ngot={got}\nexp={exp}"

    mut1 = deepcopy(got)
    mut1["status"] = "bogus"
    assert _first_diff(mut1, exp) == "root.status"
    mut2 = deepcopy(got)
    mut2["fee_reporting_count"] += 1
    assert _first_diff(mut2, exp) == "root.fee_reporting_count"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"cross": cross, "mode": mode, "max_age": max_age, "hops": 1},
        "got": got,
        "exp": exp,
        "clock": {"opening_fx_at": 27, "fee_at": 40},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": got["inherited_fills"] + got["suffix_fills"],
        "raw_total_lots": 0,
        "branch_evidence": {"native_fee_collected_regardless_of_fx": True, "valuation_available": avail_expected},
    })


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("new_avail", [39, 40, 41])
def test_ag535_h1a_two_hop_reconnect_fx_avail_cutoff(request, cross: bool, new_avail: int):
    source, (root, middle, received, terminal), plan = _cases_with_max_age(cross, 12)
    fx = CarryEvent(766, "fx", (1, 100), 39, new_avail, 766, 0, reference="2", revision=5)
    # Apply _foreign_fee consistently to all hops containing the recorded exit report
    middle = _foreign_fee(_with_fx_event(middle, fx)) if new_avail <= 44 else _foreign_fee(middle)
    received = _foreign_fee(_with_fx_event(received, fx)) if new_avail <= 49 else _foreign_fee(received)
    terminal = _foreign_fee(_with_fx_event(terminal, fx))
    raw_result, sources, work = _run_reconnect(source, root, terminal, plan, multi_hop=(middle, received))
    cash = [int(row["available"]) for row in raw_result.financial_audit_page("account.terminal_balances", 0)["rows"]]
    avail_expected = new_avail <= 40
    if avail_expected:
        group = raw_result.with_action_fx_basis(sources).closed_outcomes()["closed_action"]
        status = str(group["status"])
    else:
        from quantbt.core.outcome_source import OutcomeUnavailable
        with pytest.raises(OutcomeUnavailable, match="FX fixing observation is stale at actual dispatch"):
            raw_result.with_action_fx_basis(sources)
        status = "stale_outcome_unavailable"
    got = {"status": status, "terminal_balances": cash}
    exp = {"status": "available" if avail_expected else "stale_outcome_unavailable", "terminal_balances": [1269, 0, 1104, 0]}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"cross": cross, "new_avail": new_avail, "max_age": 12, "hops": 2},
        "got": got,
        "exp": exp,
        "clock": {"opening_fx_at": 27, "fee_at": 40, "new_avail": new_avail},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": int(work["inherited_nonzero_fills"] + work["physical_suffix"].original_nonzero_fills),
        "raw_total_lots": 0,
        "branch_evidence": {"two_hop_reconnect": True, "valuation_available": avail_expected},
    })


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "cross"])
@pytest.mark.parametrize("mode", ["avail_39", "no_refresh_age13"])
def test_ag535_h1b_future_fx_quote_invariance(request, cross: bool, mode: str):
    max_age = 13 if mode == "no_refresh_age13" else 12
    source, (root, _, _, terminal), plan = _cases_with_max_age(cross, max_age)
    term_b = _foreign_fee(terminal)
    if mode == "avail_39":
        term_b = _with_fx_event(term_b, CarryEvent(766, "fx", (1, 100), 39, 39, 766, 0, reference="2", revision=5))
    fut_fx = CarryEvent(799, "fx", (1, 100), 52, 52, 799, 0, reference="9", revision=6)
    term_m = _with_fx_event(term_b, fut_fx)
    assert len(term_b.financial.carry_bundle.events) < len(term_m.financial.carry_bundle.events)

    res_b, src_b, _ = _run_reconnect(source, root, term_b, plan)
    res_m, src_m, _ = _run_reconnect(source, root, term_m, plan)
    gb = res_b.with_action_fx_basis(src_b).closed_outcomes()["closed_action"]
    gm = res_m.with_action_fx_basis(src_m).closed_outcomes()["closed_action"]
    vb = [int(v) if i < 3 else float(v) for i, v in enumerate(_values(gb))]
    vm = [int(v) if i < 3 else float(v) for i, v in enumerate(_values(gm))]
    exp_v = [2, -27, 14 if mode == "avail_39" else 13, 0.5]
    assert _first_diff(vb, exp_v) is None
    assert _first_diff(vb, vm) is None
    mut = deepcopy(vb)
    mut[2] += 1
    assert _first_diff(mut, exp_v) == "root[2]"
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"cross": cross, "mode": mode, "future_fx_at": 52},
        "got": {"closed_values": vb},
        "exp": {"closed_values": exp_v},
        "clock": {"fee_at": 40, "receipt_at": 49, "future_fx_at": 52},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": 4,
        "raw_total_lots": 0,
        "branch_evidence": {"future_inputs_differ": True, "closed_values_identical": True},
    })


@pytest.mark.parametrize("observe", [False, True])
def test_ag535_h2_regression_opening_fx_durable_restore(request, observe: bool):
    source, (root, _, _, terminal), plan = cases(True)
    terminal = _foreign_fee(terminal)
    if observe:
        fx = CarryEvent(766, "fx", (1, 100), 39, 39, 766, 0, reference="2", revision=5)
        terminal = _with_fx_event(terminal, fx)
    raw_res, srcs, _ = _run_reconnect(source, root, terminal, plan)
    group = raw_res.with_action_fx_basis(srcs).closed_outcomes()["closed_action"]
    got = [int(v) if i < 3 else float(v) for i, v in enumerate(_values(group))]
    exp = [2, -27, 14 if observe else 13, 0.5]
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"cross": True, "observe": observe},
        "got": {"closed_values": got},
        "exp": {"closed_values": exp},
        "clock": {"mode": "regression"},
        "currency_unit": "native_int_counts",
        "fills": [],
        "exits": [],
        "raw_row_count": 4,
        "raw_total_lots": 0,
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("guard_kind", ["mismatched_opening_max_age", "mid_session_altered_fx"])
def test_ag535_h3_guards(request, guard_kind: str):
    source, (root, _, _, terminal), plan = _cases_with_max_age(False, 12)
    prior = _run(source, plan).with_action_fx_basis(source)
    prefix = prior.action_prefix_for_import()
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prefix)
    if guard_kind == "mismatched_opening_max_age":
        bad = _opening_fx(_foreign_fee(terminal), replace(terminal.financial.fx[1], maximum_age_ns=100))
        with pytest.raises(OutcomeInvalid, match="opening FX differs from sealed predecessor") as exc:
            NativeFinancialStreamSessionV2(bad, **config)
    else:
        with NativeFinancialStreamSessionV2(root, **config) as owner:
            _advance(owner)
            saved = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        with _restore(root, saved, config) as owner:
            bad = _opening_fx(_foreign_fee(terminal), replace(terminal.financial.fx[1], value=10.0))
            before = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
            with pytest.raises(ValueError, match="changed immutable observation/risk/audit/execution policy|changed immutable execution configuration") as exc:
                owner.append(bad, financial_clocks=CLOCKS, expected_generation=0)
            assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == before
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "got": {"error_class": type(exc.value).__name__, "error_msg": str(exc.value)},
        "exp": {"rejected": True},
        "clock": {"guard": guard_kind},
        "currency_unit": "n/a",
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard_kind": guard_kind},
    })
