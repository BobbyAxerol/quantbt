"""Native owner witnesses for the bounded RI-05 and RI-06 contracts."""

from dataclasses import asdict, replace
from hashlib import file_digest
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.backends.native_strategy_ir import NativeIRFold
from quantbt.backends.native_wfo import NativeTargetWfoRuntimeV2
from quantbt.backends.target_wfo_work import TargetWfoWorkCapture
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide, OrderType
from quantbt.diagnostics import APFPlan, AccessPolicy, AccessWitness, InMemoryEvidenceSource, QuantBTDiagnostics
from quantbt.diagnostics import QuickCloseV1, QuickEfficiencyRuleV1, QuickSourceAccessV1, bind_regime_evidence_source
from quantbt.diagnostics import build_quick_efficiency_tape
from quantbt.diagnostics.apf import DirectoryEvidenceSource, export_evidence
from quantbt.diagnostics.apf.contracts import EvidenceManifest
from quantbt.diagnostics.geometry import EffectiveGeometry
from quantbt.diagnostics.regime_capture import TargetCaptureRegistration, TargetCaptureTrial, qualify_target_capture
from quantbt.diagnostics.regime_native_mechanism import (
    NativeOpportunity, freeze_native_close_mechanism, native_close_account_bundle, register_native_opportunities,
)
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.meta_selection.common import wire

from examples.regime_intelligence_quick import completed_account
from tests.test_phase66_rust_target_vectorized import _target_fixture


STEP = 4 * 3_600_000_000_000
ROLE = "development"


def original_directory(default):
    value = os.environ.get("QUANTBT_RI_ORIGINAL_EVIDENCE")
    return Path(value) if value else default


def save(path, value):
    with path.open("x") as stream:
        if isinstance(value, Record):
            stream.write(value.payload)
        else:
            json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def native_module():
    native = pytest.importorskip("_quantbt_native")
    origin = os.environ.get("QUANTBT_RI_NATIVE_MANIFEST")
    if origin:
        import _quantbt_native._quantbt_native as binary
        artifact = json.loads(Path(origin).read_bytes())
        for file, expected in ((binary.__file__, artifact["elf_sha256"]), (artifact["wheel"], artifact["wheel_sha256"])):
            with Path(file).open("rb") as stream:
                assert file_digest(stream, "sha256").hexdigest() == expected
        assert Path(binary.__file__).resolve().is_relative_to(Path(artifact["target"]))
    return native


def account(tmp_path):
    idx = pd.date_range("2026-01-01", periods=6, freq="4h", tz="UTC")
    t = tuple(map(int, idx.asi8))
    roots = (NativeOpportunity("eligible-filled", t[1], t[1], t[2], ("enter",)),
             NativeOpportunity("eligible-rejected", t[2], t[2], t[3], ("reject",)),
             NativeOpportunity("eligible-skipped", t[3], t[3], t[4]))
    roster = register_native_opportunities(roots, lifecycle_only_ids=("exit",), published_ns=t[0],
        producer_id="ri-native-close-test", definition_revision="fixed eligibility v1", currency="USD")
    save(tmp_path / "ri05-opportunities.json", roster)
    prices = [100., 104., 108., 112., 116., 120.]
    funding = [0., 0., .01, 0., 0., 0.]
    data = pd.DataFrame({k: prices for k in ("open", "high", "low", "close")}, index=idx).assign(volume=1e6)
    commands = [OrderCommand(idx[i], symbol="X", side=side, order_type=OrderType.MARKET, qty=qty,
                             order_id=oid, reduce_only=side is OrderSide.SELL)
                for i, side, qty, oid in ((1, OrderSide.BUY, 1., "enter"),
                                         (2, OrderSide.BUY, 1000., "reject"),
                                         (4, OrderSide.SELL, 1., "exit"))]
    save(tmp_path / "ri05-native-inputs.json", dict(close_times_ns=t, prices=prices, funding=funding,
        initial_capital=1000., leverage=2., fee_rate=.001, opportunity_registration_id=roster.identity,
        orders=wire(tuple(commands))))
    owner = QuantBTEndpoint.event_driven_chronological(
        chronology=CloseIngressOHLCV1(tuple(x-STEP for x in t), "OHLC"), input_mode="orders", backend="rust",
        initial_capital=1000., leverage=2., fee_rate=.001, symbols=["X"], use_funding=True,
        funding_rate={"X": pd.Series(funding, index=idx)})
    result = owner.simulate(data=data, order_commands=commands)
    meta = result.metadata
    save(tmp_path / "ri05-original-native.json", dict(positions=result.positions.iloc[:, 0].tolist(),
        equity=result.equity.tolist(), fees=result.fees.tolist(), funding=result.funding.tolist(),
        clock=meta["event_clock_contract"], accounting=meta["accounting_invariants_v1"],
        fills=wire(result.fills), trace_id=meta["canonical_trace_fingerprint"],
        native_backend=meta["native_event_backend_resolved"], tables={
            k: json.loads(meta[k].to_json(orient="split", date_format="iso", date_unit="ns", double_precision=15))
            for k in ("command_report", "lifecycle_event_report_v1", "accounting_ledger_v1")}))
    manifest = completed_account().manifest.record.data
    del manifest["table_digest"]
    trace = meta["canonical_trace_fingerprint"]
    ready = t[-1] + STEP
    manifest["key"] = dict(source_namespace="native", producer_id="ri-native-close-test", run_id="account", revision="1")
    manifest["clock"].update(start_ns=t[0], end_ns=t[-1], available_at_ns=ready, watermark_ns=t[-1], frequency_ns=STEP)
    manifest["economics"].update(execution_profile="native_modeled_close_ingress", flow_attestation=roster.identity)
    manifest["source_revisions"][0]["revision"] = trace
    bundle = native_close_account_bundle(result, manifest=EvidenceManifest.from_dict(manifest))
    rule = QuickEfficiencyRuleV1(STEP, 2, .2, .8, 2*STEP)
    rule_witness = AccessWitness(rule.identity, ROLE, t[0]-5*STEP, t[0]-4*STEP, t[0]-4*STEP)
    bars = tuple(QuickCloseV1(when-STEP, when, when, when, 1, value,
                 AccessWitness(f"market-close-{i}", ROLE, when-STEP, when, when))
                 for i, value in enumerate((90., 95., 100., *prices[1:]))
                 for when in (t[0]+(i-2)*STEP,))
    grants = (rule.identity, *(bar.source.manifest_id for bar in bars))
    tape = build_quick_efficiency_tape(scope_id="native-modeled-market", bars=bars, rule=rule,
        rule_access=rule_witness, access=AccessPolicy("native-modeled-market", (ROLE,), grants, ready, "diagnostic"))
    context = tape.context
    dependency = QuickSourceAccessV1.bind(bundle.manifest.identity, "nav", trace, role=ROLE,
        start_ns=t[0], end_ns=t[-1], ready_ns=ready)
    source = freeze_native_close_mechanism(result, bundle=bundle, context=context, registration=roster)
    file = tmp_path / "ri05-native-mechanism-source.json"
    file.write_text(source.payload)
    witness = bind_regime_evidence_source(source.identity, role=ROLE, start_ns=t[0], end_ns=t[-1], ready_ns=ready)
    rights = AccessPolicy("native-ri-read", (ROLE,), (bundle.manifest.identity, dependency.witness.manifest_id,
        witness.manifest_id, *grants, *(context.witness(row).manifest_id for row in context.observations)), ready, "diagnostic")
    catalog = EvidenceCatalog((Source("owner", str(file), source.identity, file.stat().st_size, witness),), rights)
    request = dict(run=bundle.manifest.key, plan=APFPlan(asof_ns=ready, reporting_currency="USD",
        risk_numeraire="USD", calendar="UTC_24x7", frequency_ns=STEP, allowed_roles=("IS",)),
        access=rights, context=context, source_dependencies=(dependency,), catalog=catalog,
        evidence_ref=catalog.ref("owner"), path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION")
    save(tmp_path / "ri05-regime-read-request.json", dict(bundle_id=bundle.identity, access=asdict(rights),
        context=asdict(context), source_dependency=asdict(dependency), plan=asdict(request["plan"])))
    return bundle, request, result, roster


def test_original_native_account_to_existing_mechanism_reader(tmp_path):
    native_module()
    out = original_directory(tmp_path)
    bundle, request, result, roster = account(out)
    owner = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    findings = owner.analyze_regime_mechanism(**request)
    archive = export_evidence(bundle, out / "ri05-account")
    assert findings == QuantBTDiagnostics(DirectoryEvidenceSource(archive)).analyze_regime_mechanism(**request)
    save(out / "ri05-native-mechanism-report.json", findings)
    facts = findings.data
    assert facts["status"] == "COMPLETE", facts
    parts = facts["components"]
    assert parts["PARTICIPATION"]["account"]["mature_roots"] == 3
    assert parts["PARTICIPATION"]["account"]["attempted_mature_roots"] == 2
    assert parts["PARTICIPATION"]["account"]["any_fill_mature_roots"] == 1
    assert parts["PARTICIPATION"]["account"]["rejected_attempts"] == 1
    assert parts["REALIZED_EXPOSURE_TIME"]["account"]["active_ns"] == 3*STEP
    assert parts["REALIZED_EXPOSURE_TIME"]["account"]["covered_ns"] == 5*STEP
    assert parts["COST_ATTRIBUTION"]["account"]["observed_components"] == pytest.approx(
        dict(gross_before_fee_carry=12., fee=-.22, carry=-1.08, net_pnl=10.70))
    assert owner.work["financial_replays"] == 0
    with pytest.raises(PermissionError):
        owner.analyze_regime_mechanism(**(request | {"access": replace(request["access"], cutoff_ns=request["plan"].asof_ns-1)}))
    with pytest.raises(ValueError, match="command census"):
        rejected = roster.data
        rejected["opportunities"][1]["order_ids"] = []
        freeze_native_close_mechanism(result, bundle=bundle, context=request["context"], registration=Record.of(rejected))
    invalid = replace(result, positions=result.positions.assign(Position_X=0.))
    with pytest.raises(ValueError, match="original fill quantities"):
        freeze_native_close_mechanism(invalid, bundle=bundle, context=request["context"], registration=roster)


def test_original_target_capture_joins_explicit_uint64_coordinates(tmp_path):
    native = native_module()
    if not hasattr(native, "TARGET_WFO_ACTUAL_WORK_SCHEMA_VERSION"):
        pytest.skip("this native artifact predates target-WFO capture")
    out = original_directory(tmp_path)
    _, closes, _, _, _, _, cache, template = _target_fixture(symbols=1)
    folds = (NativeIRFold(10, 0, 0, 4, 4, 8), NativeIRFold(20, 0, 0, 8, 8, len(closes)))
    runtime = NativeTargetWfoRuntimeV2(template, folds)
    prepared = None
    try:
        geometry = EffectiveGeometry.from_ranges({"units": (-1, 1, 1)})
        ids = (2**64 - 1, 2**53+1, 2**53)
        unit_rows = (1, -1, 0)
        target = np.broadcast_to(np.asarray(unit_rows)[:, None, None], (len(ids), len(closes), 1)).copy()
        prepared = runtime.prepare_shared(target, candidate_ids=ids)
        mapping = tuple(TargetCaptureTrial(candidate, fold.fold_id, f"trial-{i}", "literal-target",
                                           Record.of({"units": unit_rows[i]}))
                        for fold in folds for i, candidate in enumerate(ids))
        reg = TargetCaptureRegistration(geometry, runtime.plan_fingerprint, prepared.intent_fingerprint,
                                        "final_equity", mapping, folds)
        save(out / "ri06-capture-registration.json", reg.record)
        save(out / "ri06-original-intents.json", dict(folds=[asdict(fold) for fold in folds],
             native_candidate_ids=list(map(str, ids)), target=target.tolist()))
        capture = TargetWfoWorkCapture(max_rows=6)
        unavailable = qualify_target_capture(reg, capture)
        assert unavailable.data["status"] == "CAPTURE_UNAVAILABLE"
        matrix = runtime.score_prepared_batch(prepared, work_capture=capture)
        assert capture.execution_crossings == 1 and capture.snapshot().capture_complete
        save(out / "ri06-original-capture.json", capture.snapshot().metadata())
        save(out / "ri06-original-score.json", dict(rows=[
            dict(native_candidate_id=str(int(c)), fold_id=int(f), status=int(s), final_equity=float(v),
                 request_id=q, result_id=r)
            for c, f, s, v, q, r in zip(matrix.candidate_id, matrix.fold_id, matrix.status,
                matrix.final_equity, matrix.request_fingerprint, matrix.terminal_fingerprint, strict=True)
        ], plan_id=matrix.plan_fingerprint, intent_id=matrix.intent_fingerprint))
        report = qualify_target_capture(reg, capture)
        assert report.data["status"] == "COMPLETE", report.data
        save(out / "ri06-capture-crosswalk.json", report)
        observed = report.data["rows"]
        assert [row["native_candidate_id"] for row in observed] == [str(i) for i in ids]*len(folds)
        assert [row["effective_candidate_id"] for row in observed] == [
            geometry.resolve({"units": n}).identity for n in unit_rows]*len(folds)
        assert {row["output_ordinal"] for row in observed} == set(range(6))
        assert all(row["objective"] == matrix.final_equity[row["output_ordinal"]] for row in observed)
        with pytest.raises(ValueError, match="roster differs"):
            qualify_target_capture(replace(reg, trials=(*mapping[1:3], mapping[0], *mapping[3:])), capture)
        with pytest.raises(ValueError, match="plan, intent"):
            qualify_target_capture(replace(reg, intent_fingerprint="a"*64), capture)
        with pytest.raises(ValueError, match="exact native uint64"):
            TargetCaptureTrial(float(ids[1]), 10, "trial", "branch", Record.of({"units": 1}))
    finally:
        if prepared is not None:
            prepared.close()
        runtime.close()
        cache.clear()
