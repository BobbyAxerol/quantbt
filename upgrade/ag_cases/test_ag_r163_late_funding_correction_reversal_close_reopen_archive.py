"""AG163 independent audit: REAL funding producer ('funding_entitlement', 'funding_payment',
'funding_correction') with late funding correction arriving AFTER REVERSAL (+5 -> -3), CLOSE
(-3 -> 0), and REOPEN same side (0 -> +4, new order ID 14) on the same symbol!
  - H1 (REAL funding producer correction isolation across reversal -> close -> reopen):
       Two receipt schedules (corr_at=16 vs delayed corr_at=20):
         * t=2:  op 11 +5 @ 100 (Ep 1 long +5)
         * t=4:  op 12 -8 @ 102 (REVERSAL +5 -> -3; Ep 1 closes realized=+10, Ep 2 short -3 @ 102)
         * t=8:  op 13 +3 @ 101 (CLOSE -3 -> 0; Ep 2 closes realized=+3)
         * t=12: op 14 +4 @ 105 (REOPEN same side 0 -> +4, new ID 14; Ep 3 open!)
         * Real funding producer on Ep 1 (fixing_at=3, lots=5 @ ref=100):
             - CarryEvent(101, 'funding_entitlement', (0,0,5), 3, 3, 501, 0, reference='100', causes=(11,))
             - CarryEvent(102, 'funding_payment', (101,), 6, 6, 501, 1, rate='0.01', causes=(101,)) -> -5
             - CarryEvent(105, 'funding_correction', (102,), corr_at, corr_at, 501, 2, rate='0.02', revision=1, causes=(102,)) -> extra -5 (total 10 on Ep 1's 5 lots, NEVER Ep 3!)
         * Cold restore from NativeFinancialStreamSessionV2.checkpoint(cut=14) matches direct replay bit-for-bit.
         * Real outcome attribution via produce_financial_outcomes(res, build_financial_outcome_source(res)).
  - H2 (exact error messages for clock & duplicate funding_correction — NO bare ValueError!):
       * Bad fill clock (economic_at != available_at with carry):
         "carry requires local economic fill clock and reserved ID namespace"
       * Bad funding_correction clock (economic_at precedes its payment):
         "funding correction economic clock precedes its payment"
       * Duplicate funding_correction with CHANGED rate (0.02 vs 0.03): "DuplicateConflict"
       * Duplicate funding_correction EXACT resend: idempotent exact-once booking!
  - H3 (cold packed archive readback, 0 engine/native/numba imports, keeping .venv site-packages).
       Explicitly notes that H1 uses the REAL CarryEvent funding producer + native outcome source
       (NOT constructed FinancialPositionFillV1 inputs!).
  - H4 (real-output mutation control through SAME comparator).

Goal: quantbt-ag-a535935-r160-r165 (GOAL_AG160_165_VI.md).
Closes Codex REVIEW AG163 (2026-12-19T16:34:34Z).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261163.
"""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from tools.q121_runtime import carry167_packed_archive as packed

SEED = 20261163
CAND_TOOLS_DIR = os.environ.get("AG_CAND_TOOLS_DIR", "")
CALLER_SCHEMA = "ag163.stream.v1"
CALLER_BYTES = b"ag163-cut-14"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_funding_state(
    actual_pre_nav: float,
    actual_post_nav: float,
    actual_ep_funding: list[tuple[int, int, int]],
    expected_pre_nav: float,
    expected_post_nav: float,
    expected_ep_funding: list[tuple[int, int, int]],
) -> None:
    """Shared comparator for real outputs and mutated real outputs.
    ep_funding tuples: (gross_pnl, allocated_funding_cost, net_pnl)."""
    assert actual_pre_nav == pytest.approx(expected_pre_nav, abs=1e-9), (
        f"pre-corr NAV mismatch: {actual_pre_nav} != {expected_pre_nav}"
    )
    assert actual_post_nav == pytest.approx(expected_post_nav, abs=1e-9), (
        f"post-corr NAV mismatch: {actual_post_nav} != {expected_post_nav}"
    )
    assert actual_ep_funding == expected_ep_funding, (
        f"episode funding mismatch: {actual_ep_funding} != {expected_ep_funding}"
    )


def _funding_req(
    *,
    as_of: int = 24,
    corr_at: int = 16,
    dup_exact: bool = False,
    dup_conflict: bool = False,
    bad_op_clock: bool = False,
    bad_corr_clock: bool = False,
):
    """Opening cash=1000, mark=105 (so reopened +4 @ 105 has 0 unrealized PnL!).
      - t=2:  op 11 +5 @ 100 (Ep 1 long +5)
      - t=4:  op 12 -8 @ 102 (Ep 1 closes realized=+10, Ep 2 short -3 @ 102)
      - t=8:  op 13 +3 @ 101 (Ep 2 closes realized=+3)
      - t=12: op 14 +4 @ 105 (Ep 3 reopen +4 @ 105, new ID 14)
      - Ep 1 funding (fixing_at=3, lots=5, ref=100):
          * t=6: bill rate=0.01 -> -5 funding (pre-corr NAV = 1000 + 10 + 3 - 5 = 1008.0!)
          * t=corr_at (16 or 20): correction rate=0.02 -> total -10 funding
            (post-corr NAV = 1000 + 10 + 3 - 10 = 1003.0!)"""
    op1 = FinancialOperation(11, 11, "position_fill", (0, 0, 5), 2, 3 if bad_op_clock else 2, price="100")
    op2 = FinancialOperation(12, 12, "position_fill", (0, 0, -8), 4, 4, price="102")
    op3 = FinancialOperation(13, 13, "position_fill", (0, 0, 3), 8, 8, price="101")
    op4 = FinancialOperation(14, 14, "position_fill", (0, 0, 4), 12, 12, price="105")
    ops = tuple(o for o in (op1, op2, op3, op4) if o.available_at <= as_of)

    fix = CarryEvent(101, "funding_entitlement", (0, 0, 5), 3, 3, 501, 0, reference="100", causes=(11,))
    bill = CarryEvent(102, "funding_payment", (101,), 6, 6, 501, 1, rate="0.01", causes=(101,))
    events = [fix, bill]
    if bad_corr_clock:
        events.append(CarryEvent(105, "funding_correction", (102,), 5, 10, 501, 2, rate="0.02", revision=1, causes=(102,)))
    else:
        corr = CarryEvent(105, "funding_correction", (102,), corr_at, corr_at, 501, 2, rate="0.02", revision=1, causes=(102,))
        if corr.available_at <= as_of:
            events.append(corr)
            if dup_exact:
                events.append(corr)
            if dup_conflict:
                events.append(CarryEvent(105, "funding_correction", (102,), corr_at, corr_at, 501, 2, rate="0.03", revision=1, causes=(102,)))
    events = tuple(e for e in events if e.available_at <= as_of)

    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(105.0, 0, 0, maximum_age_ns=100),),
            operations=ops,
            carry_bundle=CarryBundle(events),
            as_of=as_of,
            reporting_currency=0,
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(4, 6, 8, 12, 14), capture_events=False),
            retention="audit",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0,
            maximum_operations=64,
            maximum_cash_postings=128,
            maximum_position_postings=128,
            maximum_state_cells=256,
            maximum_auxiliary_rows=640,
        ),
    )


def _replay(req):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=req
    )


def _episode_records(res) -> list[tuple[int, int, int]]:
    src = build_financial_outcome_source(res)
    recs = produce_financial_outcomes(res, src).ledger.records
    return [(int(r.gross_pnl), int(r.allocated_funding_cost), int(r.net_pnl)) for r in recs]


@pytest.mark.parametrize("corr_at", (16, 20))
def test_ag163_h1_real_funding_correction_after_reversal_close_reopen_cold_restore(corr_at: int):
    """H1: Under BOTH receipt schedules (corr_at=16 vs 20), cold restore from cut=14 matches
    direct replay bit-for-bit. Late correction targets ONLY Ep 1 (5 lots -> funding 5->10, net 5->0);
    Ep 2 (short -3) keeps funding=0 (gross=3, net=3); reopened Ep 3 (+4, new ID 14) is untouched!"""
    prefix = _funding_req(as_of=14, corr_at=corr_at)
    full = _funding_req(as_of=24, corr_at=corr_at)
    before_corr = _funding_req(as_of=corr_at - 1, corr_at=corr_at)

    pre_res = _replay(before_corr)
    direct = _replay(full)

    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    cold, caller = NativeFinancialStreamSessionV2.restore(
        prefix,
        pkt,
        expected_sha256=sha256(pkt).hexdigest(),
        caller_schema=CALLER_SCHEMA,
    )
    with cold:
        assert caller == CALLER_BYTES
        cold.append(full, expected_generation=0)
        assert cold.advance_orders() is None
        restored = cold.result(finalize=True)

    assert float(restored.nav) == float(direct.nav)
    got_eps = _episode_records(restored)
    assert got_eps == _episode_records(direct)
    exp_eps = [(10, 10, 0), (3, 0, 3), (0, 0, 0)]  # Ep 1: 10 funding; Ep 2: 0; Ep 3 (reopen): 0 leaked!
    _assert_funding_state(float(pre_res.nav), float(restored.nav), got_eps, 1008.0, 1003.0, exp_eps)

    # H4: real-output mutation checks through SAME comparator
    with pytest.raises(AssertionError, match="post-corr NAV mismatch"):
        _assert_funding_state(float(pre_res.nav), float(restored.nav) + 5.0, got_eps, 1008.0, 1003.0, exp_eps)
    with pytest.raises(AssertionError, match="episode funding mismatch"):
        _assert_funding_state(float(pre_res.nav), float(restored.nav), [(10, 5, 5), (3, 5, -2)], 1008.0, 1003.0, exp_eps)

    _record({
        "round": "AG163",
        "case": f"real_funding_corr_at_{corr_at}",
        "producer": "real CarryEvent (funding_entitlement/funding_payment/funding_correction)",
        "pre_nav": float(pre_res.nav),
        "post_nav": float(restored.nav),
        "closed_episodes_gross_funding_net": got_eps,
        "seed": SEED,
    })


def test_ag163_h2_exact_clock_and_duplicate_funding_correction_guards():
    """H2: Pinned exact error messages (NO bare ValueError!) + idempotent exact resend."""
    with pytest.raises(ValueError, match="carry requires local economic fill clock and reserved ID namespace"):
        _replay(_funding_req(bad_op_clock=True))
    with pytest.raises(ValueError, match="funding correction economic clock precedes its payment"):
        _replay(_funding_req(bad_corr_clock=True))
    with pytest.raises(ValueError, match="DuplicateConflict"):
        _replay(_funding_req(dup_conflict=True))

    exact_once = _replay(_funding_req(as_of=24, corr_at=16))
    dup_exact = _replay(_funding_req(as_of=24, corr_at=16, dup_exact=True))
    assert float(dup_exact.nav) == float(exact_once.nav) == 1003.0
    assert _episode_records(dup_exact) == _episode_records(exact_once) == [(10, 10, 0), (3, 0, 3), (0, 0, 0)]

    _record({
        "round": "AG163",
        "case": "exact_guards_and_idempotent_resend",
        "bad_op_clock": "carry requires local economic fill clock and reserved ID namespace",
        "bad_corr_clock": "funding correction economic clock precedes its payment",
        "dup_conflict": "DuplicateConflict",
        "dup_exact_nav": float(dup_exact.nav),
        "seed": SEED,
    })


def test_ag163_h3_cold_packed_archive_zero_runtime_imports(tmp_path: Path):
    """H3: Cold packed archive readback in a fresh subprocess with ZERO quantbt/native/numba imports
    (keeping .venv site-packages for numpy) preserves exact result metadata & observation history."""
    req = _funding_req(as_of=24, corr_at=16)
    res = _replay(req)
    archive_dir = tmp_path / "ag163_archive"
    meta_clean = {"round": "AG163", "nav": float(res.nav)}
    mf = packed.write_output(
        archive_dir,
        SimpleNamespace(native=res.native, metadata=meta_clean, observation_history=res.observation_history),
        binding={"round": "AG163"},
        provenance={"kind": "actual_native", "fidelity": "AG163_FUNDING_CORR"},
    )
    tools_root = CAND_TOOLS_DIR or str(Path(__file__).resolve().parents[2])
    reader = (
        "import json, sys; from pathlib import Path\n"
        "sys.path[:] = [sys.argv[3], *[p for p in sys.path if 'direct' not in p and 'rebuilt' not in p and not p.endswith('/src')]]\n"
        "from tools.q121_runtime import carry167_packed_archive as packed\n"
        "loaded = packed.read_output(Path(sys.argv[1]), manifest_sha256=sys.argv[2])\n"
        "bad = [m for m in sys.modules if m == 'quantbt' or m.startswith(('quantbt.', '_quantbt_native', 'numba'))]\n"
        "assert not bad, f'unexpected runtime imports: {bad}'\n"
        "print(json.dumps({'nav': float(loaded.result.metadata['nav']), 'bad_imports': bad, 'obs_len': len(loaded.result.observation_history.buffers['nav'])}))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-I", "-B", "-c", reader, str(archive_dir), mf["manifest_sha256"], tools_root],
        capture_output=True, text=True, check=True,
    )
    payload = json.loads(proc.stdout.strip())
    assert payload["nav"] == float(res.nav) == 1003.0
    assert payload["obs_len"] == len(res.observation_history.buffers["nav"])
    assert payload["bad_imports"] == []

    _record({
        "round": "AG163",
        "case": "cold_packed_archive",
        "nav": payload["nav"],
        "archive_bad_imports": payload["bad_imports"],
        "seed": SEED,
    })
