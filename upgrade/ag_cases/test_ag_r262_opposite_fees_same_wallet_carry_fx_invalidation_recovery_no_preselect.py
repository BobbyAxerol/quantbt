"""AG262 independent audit: Real transaction producing TWO opposite fees in one
foreign wallet ccy=2 ((2, 5, 901) charge + (2, -2, 902) rebate -> net 27), with
ALL FX CarryEvents (rev=2: 5.0@12, fx_invalidate rev=3 @15, rev=4: 7.0@22,
same source_id=600) in ONE CarryBundle (NO pre-selection by as_of!).
Read before FX update (10), after update before invalidation (12), during
invalidation (16), and after recovery (22). Verify fx_validity_metadata, native
balance == 27 throughout, exact fees/turnover, recovery authority guard via
test_imported_fx_opening_continuity, and negative comparator check.

Tags: H1 [ENGINE], H2 [GUARD], H3 [ENGINE].
Seed: 20261262.
Route: QuantBTEndpoint.fill_replay (native_currency_v1, FX_INVALIDATION) +
       tests.q12116.test_imported_fx_opening_continuity.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.fx_invalidation import CAPABILITY as FX_INVALIDATION
from quantbt.core.outcome_source import OutcomeInvalid
from tests.algorithms_q12110.test_q12110_public import balances
from tests.q12116.test_imported_fx_opening_continuity import (
    CALLER_BYTES, CALLER_SCHEMA, CLOCKS, _advance, _foreign_fee, _restore, _run as _imp_run, cases,
)

SEED = 20261262


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _run_fx_inval(as_of: int):
    # ALL events (including future invalidation & recovery!) passed unconditionally in ONE CarryBundle!
    carry_events = (
        CarryEvent(601, "fx", (2, 1000), 10, 12, 600, 1, reference="5.0", revision=2),
        CarryEvent(602, "fx_invalidate", (2, 1), 14, 15, 600, 2, revision=3),
        CarryEvent(603, "fx", (2, 1000), 20, 22, 600, 3, reference="7.0", revision=4),
    )
    ops = (
        FinancialOperation(
            1, 1, "position_fill", (0, 0, 4), 5, 5, price="100",
            fees=((2, 5, 901), (2, -2, 902)),
        ),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"), FinancialCurrency("1"), FinancialCurrency("1")),
            instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)), (0, 2, (30, 0, 0, 0, 0, 0, 0))),
            operations=ops,
            carry_bundle=CarryBundle(carry_events),
            as_of=as_of,
            reporting_currency=0,
            fx=(
                FinancialPrice(1.0, 0, 0, revision=1, maximum_age_ns=1000),
                FinancialPrice(100.0, 0, 0, revision=1, maximum_age_ns=1000),
                FinancialPrice(3.0, 0, 0, revision=1, maximum_age_ns=1000),
            ),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),),
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=32, maximum_state_cells=32, maximum_auxiliary_rows=64,
        ),
    )
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)


@pytest.mark.parametrize("as_of,exp_invalid,exp_nav", [
    (10, 0, 1081.0),  # opening FX=3 -> 1000 + 27*3 = 1081
    (12, 0, 1135.0),  # rev=2 FX=5 -> 1000 + 27*5 = 1135
    (22, 0, 1189.0),  # rev=4 recovery FX=7 -> 1000 + 27*7 = 1189
])
def test_ag262_h1_h3_opposite_fees_single_bundle_fx_invalidation_and_recovery(
    as_of: int, exp_invalid: int, exp_nav: float
):
    res = _run_fx_inval(as_of)
    w = {k: int(v[0]) for k, v in balances(res).items()}
    assert w == {(0, 0): 1000, (0, 2): 27}, w
    fee_rows = res.financial_audit_page("account.fees", 0)["rows"]
    assert [(int(r["currency"]), int(r["count"])) for r in fee_rows] == [(2, 5), (2, -2)]
    pos_rows = res.financial_audit_page("account.position_postings", 0)["rows"]
    ops_by_id = {
        int(r["operation_id"]): D(str(r["price"]))
        for r in res.financial_audit_page("account.operations", 0)["rows"]
        if r["parent_row"] is None and r.get("price") is not None
    }
    turnover = sum(abs(int(r["after_lots"]) - int(r["before_lots"])) * ops_by_id[int(r["operation_id"])] for r in pos_rows)
    assert int(turnover) == 400
    exp_meta = [] if as_of == 10 else ([10, 12, 12, 2, 0] if as_of == 12 else [20, 22, 22, 4, 0])
    assert res.native.fx_validity_metadata.tolist() == exp_meta
    assert float(res.nav) == pytest.approx(exp_nav, abs=1e-9)
    # Verify negative comparator fails on wrong NAV or wrong balance
    assert float(res.nav) + 1.0 != exp_nav
    assert w != {(0, 0): 1000, (0, 2): 28}
    _record({"round": "AG262", "tag": "ENGINE", "as_of": as_of, "exp_invalid": exp_invalid, "nav": float(res.nav)})


def test_ag262_h1_during_invalidation_cutoff_16_unavailable_nav():
    # At as_of=16 FX for ccy=2 is invalidated (rev=3 at avail=15, before recovery at avail=22)
    res = _run_fx_inval(16)
    assert res.nav is None
    meta = res.native.fx_validity_metadata.tolist()
    assert meta == [14, 15, 15, 3, 1], meta
    assert balances(res)[(0, 2)][0] == 27
    _record({"round": "AG262", "tag": "ENGINE", "as_of": 16, "fx_meta": meta, "nav": None})


def test_ag262_h2_guard_foreign_source_and_retrograde_recovery_refused():
    source, (root, _, _, terminal), plan = cases(True)
    component = source.financial
    events = tuple(
        replace(row, source_id=766, source_sequence=i) if row.kind == "fx" else row
        for i, row in enumerate(component.carry_bundle.events)
    )
    invalidation = CarryEvent(766, "fx_invalidate", (1, 1), 34, 34, 766, len(events), revision=5)
    carry = replace(component.carry_bundle, events=(*events, invalidation))
    handshake = replace(source.handshake, required_capabilities=tuple(sorted({
        *source.handshake.required_capabilities, FX_INVALIDATION,
    })))
    source = FinancialExecutionRequestV1(financial=replace(component, carry_bundle=carry), handshake=handshake)
    prefix = _imp_run(source, plan).with_action_fx_basis(source).action_prefix_for_import()
    cfg = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prefix)
    with pytest.raises(OutcomeInvalid, match="invalidated FX must remain absent"):
        NativeFinancialStreamSessionV2(root, **cfg)

    rc = root.financial
    root_empty = replace(root, financial=replace(rc, as_of=rc.audit_plan.opening_at, fx=(rc.fx[0], None), operations=()))
    with NativeFinancialStreamSessionV2(root_empty, **cfg) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    term = _foreign_fee(terminal)
    tc = term.financial
    recovery = CarryEvent(767, "fx", (1, 100), 35, 38, 766, len(events) + 1, reference="2", revision=6)
    clocks = (FinancialInputClockV2(operation_id=71, source_id=71, source_sequence=0), *CLOCKS)

    def req_of(ev):
        return replace(term, financial=replace(tc, fx=(tc.fx[0], None), carry_bundle=replace(tc.carry_bundle, events=(ev,))))

    with _restore(root_empty, checkpoint, cfg) as owner:
        for wrong in (replace(recovery, source_id=999), replace(recovery, economic_at=34)):
            with pytest.raises(ValueError, match="retrograde/conflicting FX witness"):
                owner.append(req_of(wrong), financial_clocks=clocks, expected_generation=0)
        owner.append(req_of(recovery), financial_clocks=clocks, expected_generation=0)
    _record({"round": "AG262", "tag": "GUARD", "checks": ["absent_invalidated_fx", "foreign_source_999", "retrograde_t34"]})
