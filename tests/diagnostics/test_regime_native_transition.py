"""Native V5 transition costs, competing loss and account recovery."""

from dataclasses import asdict, replace
import json

import pandas as pd
import pytest

from examples.regime_intelligence_quick import completed_account
from quantbt import CloseIngressOHLCV1, QuantBTEndpoint
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide, OrderType
from quantbt.diagnostics import (
    APFPlan, AccessPolicy, AccessWitness, InMemoryEvidenceSource, QuantBTDiagnostics,
    QuickContextV1, QuickSourceAccessV1, QuickStateV1, bind_regime_evidence_source,
)
from quantbt.diagnostics.apf import DirectoryEvidenceSource, export_evidence
from quantbt.diagnostics.apf.contracts import EvidenceManifest
from quantbt.diagnostics.regime_native_mechanism import (
    NativeOpportunity, freeze_native_close_mechanism, native_close_account_bundle, register_native_opportunities,
)
from quantbt.diagnostics.regime_transition import NativeTransition, _recovery, register_native_transitions
from quantbt.diagnostics.regime_transition_costs import POST_WINDOW_COST_BASIS, TRANSITION_COST_MODEL_SCHEMA
from quantbt.mode5.dossier.evidence import EvidenceCatalog, Source
from quantbt.mode5.dossier.records import Record
from quantbt.optimization.meta_selection.common import wire
from tests.diagnostics.test_regime_native_evidence import ROLE, STEP, native_module, original_directory, save


def _sources(path, sources, current):
    path.mkdir()
    registrations = []
    for name, record, clock in sources:
        file = path / f"{name}.json"
        file.write_text(record.payload)
        witness = bind_regime_evidence_source(record.identity, role=ROLE,
                                              start_ns=clock[0], end_ns=clock[1], ready_ns=clock[2])
        registrations.append(Source(name, str(file), record.identity, file.stat().st_size, witness))
    policy = replace(current, manifests=current.manifests + tuple(s.witness.manifest_id for s in registrations))
    catalog = EvidenceCatalog(tuple(registrations), policy)
    return dict(access=policy, catalog=catalog, evidence_ref=catalog.ref("native"),
                transition_plan_ref=catalog.ref("transition"))


def test_v5_actual_transition_recovery_and_cost(tmp_path):
    native_module()
    out = original_directory(tmp_path)
    index = pd.date_range("2026-01-01 04:00", periods=16, freq="4h", tz="UTC")
    t = tuple(map(int, index.as_unit("ns").asi8))
    key = dict(source_namespace="native", producer_id="ri-native-v5-transition", run_id="root", revision="1")
    prices = [100., 98., 94., 96., 105., 104., 99., 95., 94., 93., 92., 91., 91., 90., 89., 90.]
    funding = [0.] * len(t)
    funding[3] = .01
    ready = t[-1]+STEP
    snapshots = ((0, "a", 1), (2, "b", 1), (3, "c", 1), (6, "d", 1), (10, "e", 2), (14, "f", 1))
    states = tuple(QuickStateV1(t[i]-STEP, t[i], t[i], t[i], sequence, t[i]+6*STEP, f"state-{label}",
                    label, ROLE, (AccessWitness(f"underlying-{label}", ROLE, t[i]-STEP, t[i], t[i]),))
                   for i, label, sequence in snapshots)
    context = QuickContextV1("declared-axis", "modeled-X-causal-fixture", states)
    roster = tuple(NativeTransition(identifier, before, after, f"state-{after}", t[i]-STEP, t[i], t[i], t[i])
                   for identifier, before, after, i in (
                       ("recovery", "a", "b", 2), ("overlap", "b", "c", 3), ("competing", "c", "d", 6),
                       ("late", "d", "e", 10), ("censored", "e", "f", 14)))
    published = t[0]-STEP
    registration = register_native_transitions(roster, account_key=key, scope_id=context.scope_id, axis_id=context.axis_id,
        published_ns=published, lookback_ns=STEP, followup_ns=3*STEP)
    opportunities = register_native_opportunities((NativeOpportunity("entry", t[1], t[1], t[2], ("enter",)),),
        lifecycle_only_ids=("trim", "exit"), producer_id=key["producer_id"], definition_revision="registered close eligibility",
        currency="USD", published_ns=published)
    commands = [OrderCommand(index[i], symbol="X", side=side, order_type=OrderType.MARKET,
                qty=quantity, order_id=identifier, reduce_only=side == OrderSide.SELL)
                for i, side, quantity, identifier in ((1, OrderSide.BUY, 1., "enter"), (3, OrderSide.SELL, .5, "trim"),
                                                       (7, OrderSide.SELL, .5, "exit"))]
    save(out/"transition-plan-original.json", registration)
    save(out/"native-inputs.json", dict(close_times_ns=t, prices=prices, funding=funding, opportunity_roster=opportunities.data,
        transition_registration_id=registration.identity, orders=wire(tuple(commands)), initial_capital=1000., fee=.001,
        leverage=2., context=asdict(context)))
    data = pd.DataFrame({name: prices for name in ("open", "high", "low", "close")}, index=index).assign(volume=1e6)
    owner = QuantBTEndpoint.event_driven_chronological(chronology=CloseIngressOHLCV1(tuple(time-STEP for time in t), "OHLC"),
        input_mode="orders", backend="rust", initial_capital=1000., leverage=2., fee_rate=.001, symbols=["X"],
        use_funding=True, funding_rate={"X": pd.Series(funding, index=index)})
    account = owner.simulate(data=data, order_commands=commands)
    meta = account.metadata
    trace = meta["canonical_trace_fingerprint"]
    save(out/"native-account-original.json", dict(trace=trace, equity=account.equity.tolist(),
        positions=account.positions.iloc[:, 0].tolist(), fees=account.fees.tolist(), funding=account.funding.tolist(),
        fills=wire(account.fills), clock=meta["event_clock_contract"],
        accounting=meta["accounting_invariants_v1"], tables={
            name: json.loads(meta[name].to_json(orient="split", date_format="iso", date_unit="ns", double_precision=15))
            for name in ("command_report", "lifecycle_event_report_v1", "accounting_ledger_v1")}))
    manifest = completed_account().manifest.record.data
    del manifest["table_digest"]
    manifest["key"] = key
    manifest["clock"].update(start_ns=t[0], end_ns=t[-1], watermark_ns=t[-1], available_at_ns=ready, frequency_ns=STEP)
    manifest["economics"].update(execution_profile="native_modeled_close_ingress", flow_attestation=opportunities.identity)
    manifest["source_revisions"][0]["revision"] = trace
    bundle = native_close_account_bundle(account, manifest=EvidenceManifest.from_dict(manifest))
    facts = freeze_native_close_mechanism(account, bundle=bundle, context=context, registration=opportunities,
                                          include_transition_facts=True)
    dependency = QuickSourceAccessV1.bind(bundle.manifest.identity, "nav", trace, role=ROLE,
        start_ns=t[0], end_ns=t[-1], ready_ns=ready)
    grants = (bundle.manifest.identity, dependency.witness.manifest_id,
        *(row.dependencies[0].manifest_id for row in states), *(context.witness(row).manifest_id for row in states))
    policy = AccessPolicy("native-transition-development", (ROLE,), grants, ready, "diagnostic")
    plan = APFPlan(asof_ns=ready, reporting_currency="USD", risk_numeraire="USD",
        calendar="UTC_24x7", frequency_ns=STEP, allowed_roles=("IS",))
    base = dict(run=bundle.manifest.key, plan=plan, context=context, source_dependencies=(dependency,),
                path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION")
    facts_clock = t[0], t[-1], ready
    plan_clock = published-STEP, published, published
    sources = (("native", facts, facts_clock), ("transition", registration, plan_clock))
    request = base | _sources(out/"grants", sources, policy)
    save(out/"reader-input.json", dict(context=asdict(context), plan=asdict(plan), access=asdict(request["access"]),
         dependency=asdict(dependency), bundle_id=bundle.identity, mechanism_id=facts.identity))
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    archive = QuantBTDiagnostics(DirectoryEvidenceSource(export_evidence(bundle, out/"account")))
    report = memory.analyze_regime_mechanism(**request)
    assert report == archive.analyze_regime_mechanism(**request)
    save(out/"transition-readback.json", report)
    assert memory.work["financial_replays"] == archive.work["financial_replays"] == 0
    fields = report.data
    events = fields["transitions"]
    assert events["status"] == "OBSERVED", events
    assert events["registered_transitions"] == 5 and events["eligible_recovery_roster"] == 3
    assert events["recovery_fraction_bounds"] == pytest.approx([1/3, 2/3])
    recovered, overlap, exit, late, censored = events["events"]
    assert [row["disposition"] for row in events["events"]] == [
        "RECOVERED", "OVERLAP_EXCLUDED", "COMPETING_NATIVE_EXIT", "STATE_NOT_CONFIRMED_AT_BOUNDARY", "RIGHT_CENSORED"]
    assert fields["state_periods"][10]["label"] == "d" and fields["state_periods"][11]["label"] == "e"
    assert fields["state_periods"][2]["label"] == "b"
    assert account.equity.tolist() == pytest.approx(
        [1000., 999.902, 995.902, 996.894, 1001.394, 1000.894, 998.394] + [996.3465] * 9)
    assert recovered["recovery_ns"] == t[4] and recovered["duration_ns"] == 2*STEP
    assert recovered["target_equity_index"] == 1.
    assert recovered["pre"]["net_simple_return"] == pytest.approx(995.902 / 999.902 - 1.)
    assert recovered["pre"]["observed_drawdown"] == pytest.approx(1. - 995.902 / 999.902)
    assert recovered["post"]["actual_open_ns"] == 3*STEP
    assert recovered["post"]["net_simple_return"] == pytest.approx(1000.894 / 995.902 - 1.)
    assert recovered["post"]["recognized"] == pytest.approx(
        dict(gross_before_fee_carry=6., fee=-.048, carry=-.96, net_pnl=4.992))
    assert [fill["order_id"] for fill in recovered["fills"]] == ["trim"]
    assert recovered["post"]["fee_ids"] == [recovered["fills"][0]["fee_id"]]
    assert recovered["post"]["carry_ids"] == ["native-carry-3"]
    assert exit["terminal_ns"] == t[7] and exit["terminal_fill_id"] == exit["fills"][0]["id"]
    assert exit["post"]["recognized"] == pytest.approx(
        dict(gross_before_fee_carry=-2., fee=-.0475, carry=0., net_pnl=-2.0475))
    assert censored["post"]["coverage"] == "OBSERVED_ONLY"
    assert censored["observed_followup_ns"] == STEP and censored["post"]["actual_open_ns"] == 0
    assert overlap["pre"] is None and late["post"] is None
    assert events["interpretation"]["reason"] == "NO_REGISTERED_COUNTERFACTUAL"
    assert "transitions" not in memory.analyze_regime_mechanism(
        **{name: value for name, value in request.items() if name != "transition_plan_ref"}).data

    model = dict(
        schema=TRANSITION_COST_MODEL_SCHEMA, transition_plan_id=registration.identity,
        currency="USD", basis=POST_WINDOW_COST_BASIS, model_id="independent-fixed-fee-and-carry-fixture",
        rows=[dict(transition_id=event.transition_id, starts_ns=event.anchor_ns,
                   ends_ns=event.anchor_ns + 3 * STEP, available_ns=published, expected_cost=expected)
              for event, expected in zip(roster, (.90, None, None, None, .02), strict=True)],
    )

    def with_model(name, payload, clock=plan_clock):
        options = _sources(out / name, (*sources, ("model", Record.of(payload), clock)), policy)
        return base | options | {"transition_cost_model_ref": options["catalog"].ref("model")}

    modeled_request = with_model("modeled-cost-grants", model)
    modeled = memory.analyze_regime_mechanism(**modeled_request)
    assert modeled == archive.analyze_regime_mechanism(**modeled_request)
    modeled_data = modeled.data
    costs = modeled_data["transitions"].pop("cost_comparison")
    same_grant = {key: value for key, value in modeled_request.items() if key != "transition_cost_model_ref"}
    assert modeled_data == memory.analyze_regime_mechanism(**same_grant).data
    assert modeled_data["transitions"] == fields["transitions"]
    assert modeled_data["usage_id"] != fields["usage_id"]
    assert costs["registered"] == 5 and costs["matched"] == 1
    first, overlap_cost, exit_cost, late_cost, censored_cost = costs["rows"]
    assert first["status"] == "MATCHED_COST_COMPONENTS"
    assert first["observed_fee"] == -.048 and first["observed_carry"] == -.96
    assert first["observed_cost"] == pytest.approx(1.008)
    assert first["modeled_cost"] == .90 and first["observed_minus_modeled"] == pytest.approx(.108)
    assert first["fee_ids"] == recovered["post"]["fee_ids"] and first["carry_ids"] == ["native-carry-3"]
    assert exit_cost["status"] == "MODELED_COST_UNAVAILABLE" and exit_cost["observed_cost"] == pytest.approx(.0475)
    assert [row["observed_disposition"] for row in (overlap_cost, late_cost, censored_cost)] == [
        "OVERLAP_EXCLUDED", "STATE_NOT_CONFIRMED_AT_BOUNDARY", "RIGHT_CENSORED",
    ]
    assert all(row["observed_minus_modeled"] is None for row in costs["rows"][1:])
    save(out/"transition-modeled-cost-review.json", modeled)
    with pytest.raises(PermissionError, match="before the registered"):
        memory.analyze_regime_mechanism(**with_model("late-cost", model, (published, published + STEP, published + STEP)))
    with pytest.raises(ValueError, match="currency and recognized cost basis"):
        memory.analyze_regime_mechanism(**with_model("wrong-cost-currency", model | {"currency": "EUR"}))
    with pytest.raises(ValueError, match="for every registered transition"):
        memory.analyze_regime_mechanism(**with_model("missing-cost-origin", model | {"rows": model["rows"][:-1]}))
    model_access = modeled_request["access"]
    with pytest.raises(PermissionError, match="not authorized"):
        memory.analyze_regime_mechanism(
            **(modeled_request | {"access": replace(model_access, manifests=model_access.manifests[:-1])}),
        )

    for fault, error, message in (
        ("future-fill", PermissionError, "unavailable at the evidence cutoff"),
        ("fill-clock", ValueError, "modeled account or lifecycle clock"),
        ("fee", ValueError, "recognized posting roster"),
        ("roster", ValueError, "original native close fill"),
    ):
        changed = facts.data
        fill = changed["native"]["transition_fills"][1]
        if fault == "future-fill":
            fill["available_ns"] = ready+STEP
        elif fault == "fill-clock":
            fill["decision_ns"] -= STEP
        elif fault == "fee":
            fill["fee"] += .001
        else:
            del changed["native"]["transition_fills"]
        invalid = base | _sources(tmp_path/fault,
            (("native", Record.of(changed), facts_clock), sources[1]), policy)
        with pytest.raises(error, match=message):
            memory.analyze_regime_mechanism(**invalid)
    with pytest.raises(PermissionError, match="not authorized"):
        memory.analyze_regime_mechanism(**(request | {"access": replace(request["access"],
                                               manifests=request["access"].manifests[:-1])}))


def test_recovery_preserves_terminal_precedence_and_unobserved_mark():
    path = [dict(period_end_ns=time, unit_nav=value, simple_net_return=.1)
            for time, value in enumerate((1., .9, 1., 1.1))]
    terminal = dict(time_ns=2, id="native-fill-1")
    assert _recovery(1, 3, peak=1., times=range(4), marks=path, terminal=terminal, horizon=3)[
        "disposition"] == "COMPETING_NATIVE_EXIT"
    path[2]["unit_nav"] = None
    assert _recovery(1, 3, peak=1., times=range(4), marks=path, terminal=None, horizon=3)[
        "disposition"] == "MISSING_ACCOUNT_MARK"
