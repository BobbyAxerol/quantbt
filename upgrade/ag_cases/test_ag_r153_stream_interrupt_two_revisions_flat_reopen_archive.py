"""AG153 independent audit: Interrupted stream with TWO chained revisions on the SAME origin
(source_event_id=1: rev=1 fee 10->6 @ t=16, rev=2 fee 6->4 @ t=20) arriving AFTER flat (t=8) and
reopen (t=12, Episode 2), duplicate/conflict refusal preserving quantbt_financial_partial,
strict episode isolation (Episode 1 funding/correction NEVER attaches to Episode 2!), cold packed
archive readback (native + metadata + observation_history, 0 engine/native/numba imports), and
independent cutoffs (t=14, 16, 20 + APF reconcile_execution asof_ns=19 vs 20).

Goal: quantbt-ag-a535935-r148-r153 (GOAL_AG148_153_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261153.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
    run_financial_replay,
)
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.diagnostics.apf.bridge import reconcile_execution
from quantbt.diagnostics.apf.execution_adapters import financial_execution_evidence
from quantbt.diagnostics.apf.execution_capture import capture_financial_execution
from tests.q12116.test_financial_funding_attribution import LONG, _attribute, _case, _funding_cash, _trace
from tests.q12116.test_physical_action_durable_receipts import _advance
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261153
CAND_TOOLS_DIR = os.environ.get("AG_CAND_TOOLS_DIR", "")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_rev_trace(actual_cash: tuple[int, int, int], exp_cash: tuple[int, int, int], ep_amounts: tuple) -> None:
    """Shared comparator for (cash_t14, cash_t16, cash_t20) and episode attribution."""
    assert actual_cash == exp_cash, f"cash trace mismatch: {actual_cash} != {exp_cash}"
    assert ep_amounts[1][1] == 0, f"Episode 2 MUST have 0 leaked funding/correction: {ep_amounts}"


def _two_rev_req(
    *,
    as_of: int = 25,
    include_reopen: bool = True,
    conflict_alias: bool = False,
    rev2_targets_rev1: bool = False,
):
    """Episode 1: +2 @ 100 (t=2, fee=10), -2 @ 105 (t=8, flat, realized=+1000 minor).
    Episode 2 (reopen): +1 @ 105 (t=12).
    Two revisions on origin source_event_id=1 (both MUST target original op 1; targeting correction
    op 4 raises UnsupportedCorrection preserving partial 10_994!):
      - rev=1 (t=16, target=(1,)): fee 10 -> 6 (+4 minor restored -> 10_994)
      - rev=2 (t=20, target=(1,)): fee  6 -> 4 (+2 minor restored -> 10_996)
    Shared grid_times=(8, 12, 14) stays immutable across stream append (pre as_of=14 -> full as_of=25)."""
    open1 = FinancialOperation(1, 1, "position_fill", (0, 0, 2), 2, 2, price="100", fees=((0, 10, 9301),))
    flat1 = FinancialOperation(2, 2, "position_fill", (0, 0, -2), 8, 8, price="105")
    ops = [open1, flat1]
    if include_reopen:
        ops.append(FinancialOperation(3, 3, "position_fill", (0, 0, 1), 12, 12, price="105"))
    if conflict_alias:
        # Per account/carry/inputs.rs:103-114: CarryBundle requires economic_at == available_at and
        # rejects duplicate operation_id with modified fee as pre-execution DuplicateConflict!
        ops.append(replace(open1, fees=((0, 99, 9301),)))
    if as_of >= 16:
        rep1 = replace(open1, revision=1, available_at=16, fees=((0, 6, 9301),))
        ops.append(FinancialOperation(4, 1, "correction", (1,), 16, 16, revision=1, replacement=rep1))
    if as_of >= 20:
        rep2 = replace(open1, revision=2, available_at=20, fees=((0, 4, 9301),))
        target2 = (4,) if rev2_targets_rev1 else (1,)
        ops.append(FinancialOperation(5, 1, "correction", target2, 20, 20, revision=2, replacement=rep2))
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("0.01"),),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
            operations=tuple(ops), as_of=as_of, reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(105.0, 0, 0, maximum_age_ns=100),),
            carry_bundle=CarryBundle(()),
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(8, 12, 14), capture_events=False),
            retention="audit", admission="recorded_fact",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=64, maximum_cash_postings=128,
            maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=256,
        ),
    )


def test_ag153_h1_stream_interrupt_two_revisions_after_flat_reopen_and_episode_isolation():
    """H1: Cut stream at t=14 (after flat & reopen), checkpoint/restore, append two revisions
    on origin source_event_id=1 (both targeting original op 1: rev=1 @ t=16 -> 10_994,
    rev=2 @ t=20 -> 10_996); warm == cold restore.
    Separate funding-attribution control confirms delayed payment after close+reopen stays bound
    to Episode 1 (does NOT prove attribution of this fee correction episode)."""
    pre = FinancialExecutionRequestV1(financial=_two_rev_req(as_of=14))
    full = FinancialExecutionRequestV1(financial=_two_rev_req(as_of=25))
    clocks = (
        FinancialInputClockV2(operation_id=4, source_id=4, source_sequence=0),
        FinancialInputClockV2(operation_id=5, source_id=5, source_sequence=0),
    )
    schema = "ag153.2rev.v1"
    with NativeFinancialStreamSessionV2(pre) as owner:
        _advance(owner)
        assert int(owner.result().financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]) == 10_990
        pkt = owner.checkpoint(caller_schema=schema, caller_state=b"at14")
        owner.append(full, financial_clocks=clocks, expected_generation=0)
        _advance(owner)
        warm = owner.result(finalize=True)
    cold_o, st = NativeFinancialStreamSessionV2.restore(
        pre, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema
    )
    assert st == b"at14"
    with cold_o:
        cold_o.append(full, financial_clocks=clocks, expected_generation=0)
        _advance(cold_o)
        cold = cold_o.result(finalize=True)

    for sec in ("account.terminal_balances", "account.cash_postings", "account.operations", "account.fees"):
        assert cold.financial_audit_page(sec, 0)["rows"] == warm.financial_audit_page(sec, 0)["rows"]
    assert int(warm.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]) == 10_996
    assert len(warm.financial_audit_page("account.operations", 0)["rows"]) == 7

    # Independent cutoff evaluation across t=14, 16, 20
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    c14 = int(ep.simulate(financial_request=_two_rev_req(as_of=14)).financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
    c16 = int(ep.simulate(financial_request=_two_rev_req(as_of=16)).financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
    c20 = int(ep.simulate(financial_request=_two_rev_req(as_of=20)).financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])

    # Targeting correction op 4 instead of original op 1 raises UnsupportedCorrection preserving partial 10_994!
    with pytest.raises(ValueError, match="UnsupportedCorrection") as uerr:
        ep.simulate(financial_request=_two_rev_req(as_of=20, rev2_targets_rev1=True))
    upartial = getattr(uerr.value, "quantbt_financial_partial", None)
    assert upartial is not None
    assert int(upartial.balance_counts.reshape(-1, 7)[0, 0]) == 10_994

    # Separate funding-attribution control (explicitly NOT fee-correction attribution of Episode 1 above!)
    from tests.q12116.test_financial_funding_attribution import CASES
    transitions = (*CASES["A02"], (0, 0, -3, 2000, 2000, ()))
    attr = _attribute(_case(31, transitions=transitions, payment_at=80))
    _assert_rev_trace((c14, c16, c20), (10_990, 10_994, 10_996), attr.episode_amounts)
    assert attr.episode_amounts == ((LONG, 31), ("financial:0:0:3", 0))

    # Real-output mutation leaking 1 unit onto Episode 2 MUST fail SAME comparator!
    leaked = (attr.episode_amounts[0], (attr.episode_amounts[1][0], 1))
    with pytest.raises(AssertionError, match="Episode 2 MUST have 0"):
        _assert_rev_trace((c14, c16, c20), (10_990, 10_994, 10_996), leaked)

    _record({
        "round": "AG153", "case": "h1_two_revs_flat_reopen",
        "cash_trace": [c14, c16, c20],
        "rev2_target_correction_raises": "UnsupportedCorrection",
        "rev2_target_correction_partial_cash": 10_994,
        "funding_control_ep_amounts": attr.episode_amounts,
        "funding_control_scope": "SEPARATE_FUNDING_ATTRIBUTION_CONTROL",
    })


def test_ag153_h2_duplicate_conflict_cold_archive_and_apf_cutoff(tmp_path):
    """H2: Duplicate operation_id with modified fee (same clock 2/2) raises ValueError(DuplicateConflict)
    at pre-execution CarryBundle validation (account/carry/inputs.rs:103-114, partial=None);
    cold packed archive readback (native + metadata + obs, 0 engine/native/numba imports) matches warm;
    reconcile_execution blocks asof_ns=19 and reconciles at asof_ns=20."""
    with pytest.raises(ValueError, match="DuplicateConflict") as err:
        QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
            financial_request=_two_rev_req(as_of=14, conflict_alias=True)
        )
    assert getattr(err.value, "quantbt_financial_partial", None) is None

    # Cold packed archive readback with metadata & observation_history
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    res20 = ep.simulate(financial_request=_two_rev_req(as_of=20))
    w_rows = res20.financial_audit_page("account.terminal_balances", 0)["rows"]
    meta_clean = {k: v for k, v in res20.metadata.items() if isinstance(v, (str, int, float, bool, type(None), dict, list, tuple))}
    arc = tmp_path / "ag153_arc"
    mf = packed.write_output(
        arc, SimpleNamespace(native=res20.native, metadata=meta_clean, observation_history=res20.observation_history),
        binding={"round": "AG153"}, provenance={"kind": "actual_native", "fidelity": "AG153_TWO_REV"},
    )
    tools_root = CAND_TOOLS_DIR or str(Path(__file__).resolve().parents[2])
    w_meta_json = json.loads(json.dumps(meta_clean))
    w_obs_clocks = [int(x) for x in res20.observation_history.buffers["clocks"][:, 0].tolist()]
    w_obs_navs = [float(x) for x in res20.observation_history.buffers["nav"].tolist()]
    reader = (
        "import sys; from pathlib import Path; "
        "sys.path[:] = [sys.argv[3], *[p for p in sys.path if 'direct' not in p and 'rebuilt' not in p and not p.endswith('/src')]]; "
        "from tools.q121_runtime import carry167_packed_archive as packed; "
        "loaded = packed.read_output(Path(sys.argv[1]), manifest_sha256=sys.argv[2]); "
        "bad = [m for m in ('_quantbt_native','quantbt','quantbt.engines','quantbt.backends','numba') if m in sys.modules]; "
        "assert not bad, bad; "
        "rows = loaded.result.native.financial_audit_page_v1['account.terminal_balances'][0]['rows']; "
        f"assert rows == {w_rows!r}, rows; "
        f"assert loaded.result.metadata == {w_meta_json!r}, loaded.result.metadata; "
        "buf = loaded.result.observation_history.buffers; "
        f"assert [int(x) for x in buf['clocks'][:, 0].tolist()] == {w_obs_clocks!r}; "
        f"assert [float(x) for x in buf['nav'].tolist()] == {w_obs_navs!r}; "
        "print('AG153_COLD_OK')"
    )
    proc = subprocess.run([sys.executable, "-I", "-B", "-c", reader, str(arc), mf["manifest_sha256"], tools_root], capture_output=True, text=True)
    assert proc.returncode == 0, f"cold archive read failed: rc={proc.returncode} stderr={proc.stderr}"
    assert "AG153_COLD_OK" in proc.stdout

    # APF reconcile_execution cutoff check at asof_ns=19 (blocked) vs 20 (reconciled)
    witness = capture_financial_execution(ep, _two_rev_req(as_of=20))
    bindings = {
        "alpha_code_digest": "a" * 64, "parameter_digest": "b" * 64, "opening_state_digest": "c" * 64,
        "capital_policy_digest": "d" * 64, "market_snapshot_digest": "e" * 64,
        "scope_id": "ag153-acct0", "risk_numeraire": "USDT", "currency": "USDT", "execution_fidelity": "native_audit_v1",
    }
    ev = financial_execution_evidence(
        witness, bindings=bindings, mode="recorded_fill_accounting",
        source_revisions=[{"source_id": "ag153", "revision": mf["manifest_sha256"], "kind": "fill", "depends_on": [], "independent": True}],
        artifact_refs=["ag153:arc"], currency_names=("USDT",),
    )
    assert "EVIDENCE_VINTAGE_NOT_AVAILABLE" in reconcile_execution(ev, ev, mode="recorded_fill_accounting", asof_ns=19).data["blockers"]
    assert reconcile_execution(ev, ev, mode="recorded_fill_accounting", asof_ns=20).data["blockers"] == []
    _record({"round": "AG153", "case": "h2_conflict_archive_cutoff", "conflict_partial": None, "conflict_stage": "pre_exec_carry_validation", "cold_ok": True})
