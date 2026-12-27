"""AG274 independent audit: FX invalidation AFTER a negative fee (rebate) while
the foreign wallet stays strictly non-zero, restoring BEFORE and AFTER invalidation,
shifting recovery FX clock, and verifying NAV & validity metadata at every cutoff
WITHOUT pre-filtering CarryEvents by `as_of`!

Hypotheses:
  - H1 [ENGINE]: Foreign wallet ccy=1 starts at 20, receives negative fee (rebate)
    `(1, -5, 901)` -> balance stays non-zero (`25`). ALL CarryEvents (`fx rev=2 5.0@12`,
    `fx_invalidate rev=3 @15`, recovery `fx rev=4` at shifted `rec_at in (20, 24)`
    with `rec_rate in ('7.0', '11.0')`, same `source_id=600`) live unconditionally
    in ONE `CarryBundle` (ZERO pre-filtering by `as_of`!). Query `fill_replay` at
    `as_of in (10, 12, 15, 19, 20, 24, 30)`: verify exact NAV (`1060`, `1125`,
    `None` while invalidated, `1000 + 25*rec_rate` after recovery), wallet `25`,
    fee `(1, -5)`, and `fx_validity_metadata`.
  - H2 [ENGINE]: `NativeFinancialStreamSessionV2` restore on `cases(cross)`
    (a) BEFORE invalidation (opening valid -> checkpoint -> append invalidation
        -> `fx_validity_metadata[4] == 1`) AND
    (b) AFTER invalidation (checkpoint while invalidated -> wrong `source_id=999`
        & retrograde `economic_at=34` rejected atomically leaving checkpoint
        unchanged -> append recovery at shifted `rec_at in (38, 41)` -> recovered!).
  - H3 [ENGINE+GUARD]: Single-field negative mutation on H1 (`nav` during
    invalidation `None -> 1125.0`, or `invalid_flag 1 -> 0`) pinpointed by
    `_first_diff`; mismatched opening FX quote raises `OutcomeInvalid`.

Seed: 20261274.
Routes: QuantBTEndpoint.fill_replay (native_currency_v1) +
        `tests.q12116.test_imported_fx_opening_continuity` (`WT=True` only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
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
    CALLER_BYTES,
    CALLER_SCHEMA,
    CLOCKS,
    _advance,
    _foreign_fee,
    _opening_fx,
    _restore,
    _run as _imp_run,
    cases,
)

SEED = 20261274


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _run_single_bundle(as_of: int, rec_at: int, rec_rate: str):
    # ZERO pre-filtering by as_of: ALL events live in ONE CarryBundle!
    events = (
        CarryEvent(601, "fx", (1, 1000), 10, 12, 600, 1, reference="5.0", revision=2),
        CarryEvent(602, "fx_invalidate", (1, 1), 14, 15, 600, 2, revision=3),
        CarryEvent(603, "fx", (1, 1000), rec_at - 2, rec_at, 600, 3, reference=rec_rate, revision=4),
    )
    ops = (
        FinancialOperation(
            1, 1, "position_fill", (0, 0, 4), 5, 5, price="100",
            fees=((1, -5, 901),),  # negative fee (rebate) keeps foreign wallet non-zero (20 -> 25)!
        ),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)), (0, 1, (20, 0, 0, 0, 0, 0, 0))),
            operations=ops,
            carry_bundle=CarryBundle(events),
            as_of=as_of,
            reporting_currency=0,
            fx=(
                FinancialPrice(1.0, 0, 0, revision=1, maximum_age_ns=1000),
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
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=req
    )


def _first_diff(got: dict, exp: dict):
    for k in ("wallets", "fees", "meta", "nav"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("rec_at,rec_rate", [(20, "7.0"), (24, "11.0")])
@pytest.mark.parametrize("as_of", [10, 12, 15, 19, 20, 24, 30])
def test_ag274_h1_rebate_nonzero_wallet_single_bundle_all_cutoffs(
    request, rec_at: int, rec_rate: str, as_of: int
):
    res = _run_single_bundle(as_of, rec_at, rec_rate)
    if as_of < 12:
        exp_nav, exp_meta = 1000.0 + 25 * 3.0, []
    elif as_of < 15:
        exp_nav, exp_meta = 1000.0 + 25 * 5.0, [10, 12, 12, 2, 0]
    elif as_of < rec_at:
        exp_nav, exp_meta = None, [14, 15, 15, 3, 1]
    else:
        exp_nav, exp_meta = 1000.0 + 25 * float(rec_rate), [rec_at - 2, rec_at, rec_at, 4, 0]

    exp = {
        "wallets": {(0, 0): 1000, (0, 1): 25},
        "fees": [(1, -5)],
        "meta": exp_meta,
        "nav": exp_nav,
    }
    got = {
        "wallets": {k: int(v[0]) for k, v in balances(res).items()},
        "fees": [(int(r["currency"]), int(r["count"])) for r in res.financial_audit_page("account.fees", 0)["rows"]],
        "meta": res.native.fx_validity_metadata.tolist(),
        "nav": None if res.nav is None else float(res.nav),
    }
    assert _first_diff(got, exp) is None, (rec_at, rec_rate, as_of, got, exp)

    mut_pins = None
    if rec_at == 24 and rec_rate == "11.0" and as_of == 19:
        mut = deepcopy(got)
        mut["nav"] = 1125.0
        assert _first_diff(mut, exp) == "nav"
        mut_m = deepcopy(got)
        mut_m["meta"][4] = 0
        assert _first_diff(mut_m, exp) == "meta"
        mut_pins = ["nav", "meta"]
    _record({
        "test_id": request.node.nodeid,
        "round": "AG274",
        "tag": "ENGINE",
        "as_of": as_of,
        "rec_at": rec_at,
        "rec_rate": rec_rate,
        "nav": got["nav"],
        "meta": got["meta"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("cross", (False, True), ids=("isolated", "cross"))
@pytest.mark.parametrize("rec_at", (38, 41))
def test_ag274_h2_restore_after_invalidation_shifted_recovery_and_authority_guards(
    request, cross: bool, rec_at: int
):
    source, (root, _, _, terminal), plan = cases(cross)
    component = source.financial
    events = tuple(
        replace(row, source_id=766, source_sequence=i) if row.kind == "fx" else row
        for i, row in enumerate(component.carry_bundle.events)
    )
    invalidation = CarryEvent(766, "fx_invalidate", (1, 1), 34, 34, 766, len(events), revision=5)
    carry = replace(component.carry_bundle, events=(*events, invalidation))
    handshake = replace(
        source.handshake,
        required_capabilities=tuple(sorted({*source.handshake.required_capabilities, FX_INVALIDATION})),
    )
    src_inv = FinancialExecutionRequestV1(financial=replace(component, carry_bundle=carry), handshake=handshake)
    prefix = _imp_run(src_inv, plan).with_action_fx_basis(src_inv).action_prefix_for_import()
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prefix)

    # Restore BEFORE clearing invalidation: checkpoint while invalidated
    rcomp = root.financial
    root_inv = replace(root, financial=replace(rcomp, as_of=rcomp.audit_plan.opening_at, fx=(rcomp.fx[0], None), operations=()))
    with NativeFinancialStreamSessionV2(root_inv, **config) as owner:
        _advance(owner)
        opening = owner.result()
        assert opening.native.fx_validity_metadata.tolist() == [34, 34, 34, 5, 1]
        cp = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    term_fx = _foreign_fee(terminal)
    tcomp = term_fx.financial
    recovery = CarryEvent(767, "fx", (1, 100), 35, rec_at, 766, len(events) + 1, reference="2", revision=6)
    clocks = (FinancialInputClockV2(operation_id=71, source_id=71, source_sequence=0), *CLOCKS)

    def make_req(ev):
        return replace(
            term_fx,
            financial=replace(
                tcomp,
                fx=(tcomp.fx[0], None),
                carry_bundle=replace(tcomp.carry_bundle, events=(ev,)),
            ),
        )

    valid = make_req(recovery)
    with _restore(root_inv, cp, config) as owner:
        unchanged = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
        for bad in (replace(recovery, source_id=999), replace(recovery, economic_at=34)):
            with pytest.raises(ValueError, match="retrograde/conflicting FX witness"):
                owner.append(make_req(bad), financial_clocks=clocks, expected_generation=0)
        assert owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES) == unchanged
        owner.append(valid, financial_clocks=clocks, expected_generation=0)
        pending = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    with _restore(root_inv, pending, config) as owner:
        if rec_at > 40:
            # Recovery arrives AFTER t=40 foreign fee: FX is still invalidated at execution -> rejected!
            with pytest.raises(ValueError, match="recorded execution refers to a rejected order"):
                _advance(owner)
            _record({"test_id": request.node.nodeid, "round": "AG274", "tag": "GUARD", "cross": cross, "rec_at": rec_at, "guard": "rejected_order_still_invalidated"})
            return
        _advance(owner)
        res = owner.result(finalize=True).with_action_fx_basis((root_inv, valid))
        assert res.native.fx_validity_metadata.tolist() == [35, rec_at, rec_at, 6, 0]
        cash = res.financial_audit_page("account.terminal_balances", 0)["rows"]
        assert [row["available"] for row in cash] == [1269, 0, 1104, 0]
    _record({"test_id": request.node.nodeid, "round": "AG274", "tag": "ENGINE", "cross": cross, "rec_at": rec_at, "meta": res.native.fx_validity_metadata.tolist()})


def test_ag274_h3_mismatched_opening_fx_guard(request):
    source, (root, _, _, terminal), plan = cases(False)
    prior = _imp_run(source, plan).with_action_fx_basis(source)
    prefix = prior.action_prefix_for_import()
    config = dict(execution_source="recorded_reports", outcome_plan=plan, imported_action_prefix=prefix)
    bad = _opening_fx(_foreign_fee(terminal), replace(terminal.financial.fx[1], value=10.0))
    with pytest.raises(OutcomeInvalid, match="opening FX differs from sealed predecessor"):
        NativeFinancialStreamSessionV2(bad, **config)
    _record({"test_id": request.node.nodeid, "round": "AG274", "tag": "GUARD", "guard": "opening_fx_mismatch_OutcomeInvalid"})
