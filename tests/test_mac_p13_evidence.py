"""Actual joint owner evidence through existing APF and RI consumers."""

from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import ComponentRegistry
from quantbt.alpha_portfolio._allocation import StaticAllocation
from quantbt.alpha_portfolio._research_evidence import account_evidence, account_observation_digest
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialOperation
from quantbt.diagnostics.apf import DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics, export_evidence
from quantbt.diagnostics.apf.contracts import APFPlan, EvidenceManifest
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.normalization import normalize
from quantbt.diagnostics.apf.recipes import APFMandate, APFRecipe
from quantbt.diagnostics.apf.replay_contracts import APFJointReplayCase, APFJointReplayPlan
from quantbt.diagnostics.quick_context import QuickContextV1, QuickSourceAccessV1, QuickStateV1
from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.diagnostics.identity import digest
from tests.apf_q12113.fixtures import manifest as apf_manifest
from tests.test_mac_p09_native_reference import _limit
from tests.test_mac_p11_joint import A_ENTRY, A_OPEN, CLOCKS, ClockedAlpha, _inputs, _qualified_request, joint_request


DAY = 86_400_000_000_000
END = 2 * DAY
READY = END + 7
FLOW_AT = DAY + 19
RECEIPT_DELAY = 3
FLOW = FinancialOperation(701, 1701, "capital", (-1, 0, 0, 500), FLOW_AT, FLOW_AT)
ROLE = "diagnostic_development"


def _market(*, deposit, capture_events, flow_at, fee_count, fill_at):
    replay = joint_request().financial
    orders = replay.order_bundle
    age = END + 20
    fx = tuple(replace(row, maximum_age_ns=age) for row in replay.fx)
    marks = tuple(replace(row, maximum_age_ns=age) for row in replay.marks)
    risk = orders.initial_risk
    risk = replace(risk, frame=replace(risk.frame, marks=marks, fx=fx),
                   profiles=tuple(replace(row, maximum_age_ns=age) for row in risk.profiles))
    orders = replace(
        orders, initial_risk=risk,
        instruments=tuple(replace(row, upper_price_ticks=150) for row in orders.instruments),
        opportunities=tuple(sorted((
            replace(row, lots=10, economic_at=fill_at, available_at=fill_at, received_at=fill_at)
            if row.symbol == 0 else row for row in orders.opportunities
        ), key=lambda row: row.available_at)),
    )
    carry = CarryBundle((
        CarryEvent(401, "mark", (0, age), DAY - 12, DAY - 10, 501, 0, reference="110"),
        CarryEvent(402, "mark", (0, age), END - 12, END - 10, 502, 0, reference="126"),
    ))
    qualified = _qualified_request(replace(
        replay, as_of=END, fx=fx, marks=marks, order_bundle=orders, carry_bundle=carry,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=END)),
        operations=(replace(FLOW, economic_at=flow_at, available_at=flow_at,
                            fees=((0, fee_count, 2711),) if fee_count else ()),) if deposit else (),
    ))
    plan = FinancialObservationPlan(opening_at=0, grid_times=(DAY, END), capture_events=capture_events)
    return replace(qualified, financial=replace(qualified.financial, observation_plan=plan))


def _run(*, lots=10, deposit=False, capture_events=True, flow_at=FLOW_AT, fee_count=0, fill_at=A_OPEN + 5):
    def trader(params):
        command = _limit(A_ENTRY, side=1, lots=params["lots"], price=100)
        return ClockedAlpha(0, {A_OPEN: command})

    def idle(params):
        return ClockedAlpha(1, {})

    def policy(params):
        return StaticAllocation({"a": "1", "b": "0"})

    request = _market(deposit=deposit, capture_events=capture_events, flow_at=flow_at,
                      fee_count=fee_count, fill_at=fill_at)
    spec, registry, market = _inputs(request, CLOCKS, trader, idle, policy)
    first, second = spec.alphas
    registration = registry.resolve(first.strategy, "strategy").registration
    registry = ComponentRegistry((
        replace(registration, parameter_schema={"lots": int}),
        registry.resolve(second.strategy, "strategy").registration,
        registry.resolve(spec.capital_policy, "capital").registration,
    ))
    first = replace(first, strategy=replace(first.strategy, params={"lots": lots}))
    spec = replace(spec, alphas=(first, second))
    market = replace(market, capital_events=request.financial.operations)
    return spec, market, QuantBTEndpoint.alpha_portfolio(spec=spec, registry=registry, market=market).backtest()


def _manifest(spec, result, *, deposit):
    observation = account_observation_digest(result)
    flow = "EXPLICIT_EVENTS" if deposit else "ATTESTED_NONE"
    data = apf_manifest(run=result.manifest.run_sha256, end=END, flow=flow, evidence_role="retrospective")
    data["scope"]["scope_id"] = spec.accounts[0].id
    data["alpha"]["code_digest"] = spec.alphas[0].strategy.code_sha256
    data["alpha"]["parameter_binding"]["digest"] = spec.economic_fingerprint
    data["clock"].update(available_at_ns=READY, frequency_ns=DAY)
    data["economics"].update(execution_profile=spec.accounts[0].contract, account_profile=spec.accounts[0].mode,
                             fee_profile="zero", funding_profile="no_funding_events",
                             flow_attestation=observation if not deposit else None)
    data["source_revisions"][0]["revision"] = observation
    if deposit:
        data["source_revisions"].append(dict(source_id="capital", revision=observation, kind="flow",
                                             depends_on=[], independent=True))
    return EvidenceManifest.from_dict(data)


def _plan(asof=READY):
    return APFPlan(asof, "USD", "USD", "UTC_24x7", DAY, allowed_roles=("retrospective",))


def test_native_v03_32_twr_uses_native_pre_post_and_archive(tmp_path, monkeypatch):
    spec, _, result = _run(deposit=True)
    assert result.nav == 1760.
    manifest = _manifest(spec, result, deposit=True)
    bundle = account_evidence(result, spec=spec, manifest=manifest)
    points = bundle.record.data["tables"]["economic_path"]
    assert [(row["time_ns"], row["equity"], row["active_exposure"]) for row in points] == [
        (0, 1000., None), (DAY, 1100., None), (END, 1760., None),
    ]
    [flow] = bundle.record.data["tables"]["cashflows"]
    assert (flow["flow_id"], flow["time_ns"], flow["available_at_ns"], flow["kind"],
            flow["pre_equity"], flow["post_equity"], flow["quantity"]) == (
        "701", FLOW_AT, FLOW_AT + RECEIPT_DELAY, "DEPOSIT", 1100., 1600., 500.,
    )
    with pytest.raises(EvidenceError, match="explicit flow contract"):
        account_evidence(result, spec=spec, manifest=_manifest(spec, result, deposit=False))
    with pytest.raises(EvidenceError, match="actual quote account"):
        account_evidence(result, spec=replace(spec, portfolio_id="different"), manifest=manifest)

    def forbidden(*args, **kwargs):
        pytest.fail("archive read attempted native execution")

    monkeypatch.setattr(QuantBTEndpoint, "alpha_portfolio", forbidden)
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    cold = QuantBTDiagnostics(DirectoryEvidenceSource(export_evidence(bundle, tmp_path / "account")))
    assert not cold.catalog(asof_ns=READY - 1).manifests
    assert tuple(item.key for item in cold.catalog(asof_ns=READY).manifests) == (bundle.manifest.key,)
    options = dict(runs=(bundle.manifest.key,), plan=_plan())
    assert cold.apf(**options).identity == memory.apf(**options).identity
    panel = cold.apf(**options).record.data["series"][0]["panel"]
    assert panel["status"] == "SUPPORTED_RETURN"
    assert panel["metrics"]["total_return"]["value"] == pytest.approx(.21)
    assert panel["metrics"]["physical_funds_growth"]["value"] == pytest.approx(.76)
    assert panel["rows"][1]["external_flow"] == 0. and panel["rows"][2]["external_flow"] == 500.
    assert cold.work["financial_replays"] == 0


def test_native_flow_receipt_gates_same_time_nav_before_and_at_knowledge_cutoff():
    spec, _, result = _run(deposit=True, flow_at=DAY)
    orders = result.native_result.native.order_execution
    assert orders.account_report_times.tolist() == [DAY, DAY, DAY + RECEIPT_DELAY]
    assert int(orders.account_report_ids.reshape(-1, 2)[0, 1]) == FLOW.operation_id != FLOW.source_event_id
    assert orders.account_operation_ids.tolist() == [701]
    assert orders.account_report_delivered.tolist() == [True]
    bundle = account_evidence(result, spec=spec, manifest=_manifest(spec, result, deposit=True))
    tables = bundle.record.data["tables"]
    mark = tables["economic_path"][1]
    [flow] = tables["cashflows"]
    assert mark["time_ns"] == flow["time_ns"] == DAY
    assert mark["available_at_ns"] == flow["available_at_ns"] == DAY + RECEIPT_DELAY
    before = normalize(bundle, _plan(DAY + RECEIPT_DELAY - 1)).data["rows"][1]
    at_receipt = normalize(bundle, _plan(DAY + RECEIPT_DELAY)).data["rows"][1]
    assert before["native_equity"] is None and before["external_flow"] is None
    assert before["valuation_status"] == "NOT_AVAILABLE"
    assert at_receipt["native_equity"] == 1600. and at_receipt["external_flow"] == 500.
    assert at_receipt["simple_net_return"] == pytest.approx(.10)


def test_apf_requires_event_receipt_witness_for_research():
    spec, _, result = _run(capture_events=False)
    assert result.nav == 1260.
    with pytest.raises(EvidenceError, match="native event clock witness"):
        account_evidence(result, spec=spec, manifest=_manifest(spec, result, deposit=False))


def test_native_fill_receipt_gates_same_time_valuation():
    spec, _, result = _run(fill_at=DAY)
    bundle = result.to_account_evidence(spec=spec, manifest=_manifest(spec, result, deposit=False))
    assert result.account_observation_digest == account_observation_digest(result)
    mark = bundle.record.data["tables"]["economic_path"][1]
    assert mark["time_ns"] == DAY and mark["equity"] == 1100.
    assert mark["available_at_ns"] == DAY + RECEIPT_DELAY
    before = normalize(bundle, _plan(DAY + RECEIPT_DELAY - 1)).data["rows"][1]
    after = normalize(bundle, _plan(DAY + RECEIPT_DELAY)).data["rows"][1]
    assert before["valuation_status"] == "NOT_AVAILABLE"
    assert after["native_equity"] == 1100.


def test_attached_native_capital_fee_remains_investment_pnl():
    spec, _, result = _run(deposit=True, fee_count=1)
    assert result.nav == 1759.
    manifest = _manifest(spec, result, deposit=True)
    data = manifest.record.data
    data["economics"]["fee_profile"] = "quote_fee"
    bundle = result.to_account_evidence(spec=spec, manifest=EvidenceManifest.from_dict(data))
    cashflows = bundle.record.data["tables"]["cashflows"]
    assert [(row["kind"], row["pre_equity"], row["post_equity"], row["quantity"]) for row in cashflows] == [
        ("DEPOSIT", 1100., 1600., 500.), ("FEE", 1600., 1599., 1.),
    ]
    panel = normalize(bundle, _plan()).data
    assert panel["rows"][-1]["external_flow"] == 500.
    assert panel["metrics"]["total_return"]["value"] == pytest.approx(1.10 * 1759 / 1600 - 1)


def test_joint_comparison_and_ri_read_only_same_capital(tmp_path, monkeypatch):
    runs = (_run(lots=5), _run(lots=10))
    bundles = tuple(account_evidence(result, spec=spec, manifest=_manifest(spec, result, deposit=False))
                    for spec, _, result in runs)
    assert tuple(result.nav for _, _, result in runs) == (1130., 1260.)
    bound_market = runs[0][1].request.financial
    assert runs[1][1].request.financial == bound_market
    snapshots = tuple(result.manifest.financial_binding_sha256 for _, _, result in runs)
    assert snapshots[0] == snapshots[1]
    opening = digest(bound_market.opening_balances)
    coordinator = digest(dict(contract="native_currency_order_events_v1", clocks=CLOCKS))
    names = ("five_lots", "ten_lots")
    cases = tuple(APFJointReplayCase(name, bundle.manifest.key, digest(bundle.manifest.record.data),
                                   result.manifest.run_sha256, opening, snapshot, coordinator, bundle.identity)
                  for name, bundle, (_, _, result), snapshot in zip(names, bundles, runs, snapshots, strict=True))
    replay_plan = APFJointReplayPlan("mac-joint-readback", names, (("candidate", *names),), (),
                                    1000., "USD", "USD", READY)
    recipe = APFRecipe(0, END, "mac-daily", min_pair=2, block_size=2, min_blocks=2, draws=2)
    mandate = APFMandate("return_enhancer", "cash", 1000., (.25,), 0., 0., 0., 0., 0.)
    root = tmp_path / "replays"
    root.mkdir()
    for case, bundle in zip(cases, bundles, strict=True):
        export_evidence(bundle, root / case.name)

    def forbidden(*args, **kwargs):
        pytest.fail("APF/RI unexpectedly replayed the account")

    monkeypatch.setattr(QuantBTEndpoint, "alpha_portfolio", forbidden)
    cold = QuantBTDiagnostics(DirectoryEvidenceSource(root))
    controls = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    options = dict(replays=cases, replay_plan=replay_plan, plan=_plan(), recipe=recipe, mandate=mandate)
    report = cold.compare_joint_replays(**options)
    assert report.identity == controls.compare_joint_replays(**options).identity
    compare = report.record.data["joint_replay"]
    assert compare["status"] == "SUPPLIED_JOINT_PATH_COMPARISON"
    assert compare["execution_verified"] is False
    assert [compare["summaries"][name]["physical_marks"][-1]["physical_equity"] for name in names] == [1130., 1260.]

    bundle = bundles[0]
    account = bundle.manifest
    source = account.record.data["source_revisions"][0]
    access_source = QuickSourceAccessV1.bind(account.identity, source["source_id"], source["revision"],
                                             role=ROLE, start_ns=0, end_ns=END, ready_ns=READY)
    feature = AccessWitness("mac-test-late-market-state", ROLE, -DAY, 0, 1)
    state = QuickStateV1(-DAY, 0, 0, 1, 0, END, "v1", "TREND", ROLE, (feature,))
    context = QuickContextV1("mac-test-axis", "main", (state,))
    access = AccessPolicy("mac-local-diagnostic", (ROLE,),
                          (account.identity, access_source.witness.manifest_id,
                           feature.manifest_id, context.witness(state).manifest_id), READY, "diagnostic")
    quick = dict(run=account.key, plan=_plan(), access=access, source_dependencies=(access_source,),
                 context=context, path_kind="CONTINUOUS_ACCOUNT_ATTRIBUTION", outputs=("STATE_PERIOD_RETURNS",))
    m = controls.analyze_quick(**quick)
    r = cold.analyze_quick(**quick)
    assert r.identity == m.identity
    assert r.data["canonical"]["status"] == "SUPPORTED_RETURN"
    assert r.data["canonical"]["closing_physical_equity"] == 1130.
    assert [period["label"] for period in r.data["qualification"]["binding"]["periods"]] == ["UNKNOWN", "TREND"]
    assert cold.work["financial_replays"] == 0
