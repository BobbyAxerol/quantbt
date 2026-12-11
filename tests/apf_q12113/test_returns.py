from copy import deepcopy
from decimal import Decimal
import math
import pickle
import random

import pytest

from quantbt.diagnostics.apf import (
    APFResult, DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics, export_evidence,
)
from quantbt.diagnostics.apf.contracts import EvidenceBundle, EvidenceManifest
from quantbt.diagnostics.apf.normalization import normalize
from quantbt.metrics.reporting.flow_units import exact_interval
from quantbt.mode5.dossier.records import Record

from .fixtures import DAY, YEAR, bundle, flow, flow_manifest, manifest, mark, plan, reseal


def test_no_flow_and_canonical_metrics():
    p = normalize(bundle(), plan()).data
    assert p["status"] == "SUPPORTED_RETURN"
    assert p["rows"][0]["simple_net_return"] is None
    assert p["rows"][1]["simple_net_return"] == pytest.approx(.1)
    assert p["rows"][1]["log_net_return"] == pytest.approx(math.log(1.1))
    assert p["metrics"]["total_return"]["value"] == pytest.approx(.1)
    assert p["metrics"]["cagr"]["value"] == pytest.approx(.1)
    assert p["metrics"]["closed_trade_profit_factor"]["value"] is None


@pytest.mark.parametrize("time,pre,post,terminal", [(0,100.,150.,165.), (YEAR//2,100.,150.,165.), (YEAR,110.,160.,160.)])
def test_begin_mid_end_deposit(time, pre, post, terminal):
    event = flow(time, 50., pre, post)
    if time == 0:
        event["sequence"] = 3  # Opening observation at sequence2 is pre-flow.
    p = normalize(bundle((100., terminal), meta=flow_manifest(), cashflows=[event]), plan()).data
    assert p["status"] == "SUPPORTED_RETURN"
    assert p["metrics"]["total_return"]["value"] == pytest.approx(.1)
    assert p["metrics"]["cagr"]["value"] == pytest.approx(.1)
    if terminal == 165:
        assert p["metrics"]["physical_funds_growth"]["value"] == pytest.approx(.65)
        assert p["rows"][-1]["units"] == 150


def test_withdrawal_does_not_create_investment_drawdown():
    m = flow_manifest()
    f = flow(YEAR//2, 50., 100., 50., source="account", target="investor", kind="WITHDRAWAL")
    p = normalize(bundle((100.,50.), meta=m, cashflows=[f]), plan()).data
    assert p["metrics"]["total_return"]["value"] == 0
    assert p["metrics"]["investment_max_drawdown"]["value"] == 0
    assert p["metrics"]["physical_funds_max_drawdown"]["value"] == .5


@pytest.mark.parametrize(("flow_receipt", "close_receipt", "cutoff", "depth"), (
    (12, 10, 10, None),
    (12, 10, 12, None),
    (5, 10, 10, .5),
    (12, 12, 12, .5),
), ids=("pending-boundary", "after-mark-vintage", "timely", "qualified-late-close"))
def test_physical_drawdown_requires_boundary_coverage_through_archive(
        tmp_path, flow_receipt, close_receipt, cutoff, depth):
    deposit = dict(flow(5, 10., 50., 60.), available_at_ns=flow_receipt)
    data = bundle((100., 100.), times=(0, 10), meta=flow_manifest(end=10), cashflows=[deposit]).record.data
    data["tables"]["economic_path"][-1]["available_at_ns"] = close_receipt
    evidence = reseal(data)
    archive = export_evidence(evidence, tmp_path / "inputs")
    request = dict(runs=(evidence.manifest.key,), plan=plan(asof_ns=cutoff))
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).prepare_returns(**request)
    restored = QuantBTDiagnostics(DirectoryEvidenceSource(archive)).prepare_returns(**request)
    assert restored.identity == memory.identity

    panel = restored.to_dict()["series"][0]["panel"]
    metrics = panel["metrics"]
    if depth is None:
        assert "FLOW_NOT_AVAILABLE_AT_VALUATION" in panel["reasons"]
        assert [row["physical_equity"] for row in panel["physical_path"]] == [100., 100.]
        expected = dict(value=None, status="UNAVAILABLE", reason="FULL_VALUED_PHYSICAL_PATH_REQUIRED", unit="ratio")
    else:
        assert [row["physical_equity"] for row in panel["physical_path"]] == [100., 50., 60., 100.]
        expected = dict(value=depth, status="VALID", reason=None, unit="ratio")
    assert metrics["physical_funds_max_drawdown"] == expected
    assert metrics["physical_funds_growth"] == dict(value=0., status="VALID", reason=None, unit="ratio")
    assert restored.to_dict(public=True)["panels"][0]["metrics"] == metrics
    report = restored.export(tmp_path / "report")
    assert APFResult(Record((report / "report.json").read_text(encoding="utf-8"))).identity == restored.identity


def test_physical_growth_uses_endpoints_when_an_intermediate_mark_is_missing():
    data = bundle((100., 90., 120.), times=(0, 10, 20)).record.data
    data["tables"]["economic_path"][1].update(status="MISSING", equity=None)
    evidence = reseal(data)
    result = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).prepare_returns(
        runs=(evidence.manifest.key,), plan=plan(asof_ns=20))
    metrics = result.to_dict(public=True)["panels"][0]["metrics"]
    assert metrics["physical_funds_growth"]["status"] == "VALID"
    assert metrics["physical_funds_growth"]["value"] == pytest.approx(.2)
    assert metrics["physical_funds_max_drawdown"]["status"] == "UNAVAILABLE"


@pytest.mark.parametrize(("field", "basis", "issue"), (
    ("valuation_basis", "CASH_ONLY", "FULL_ECONOMIC_NAV_REQUIRED"),
    ("capital_basis", "GROSS_NOTIONAL", "INCOMPATIBLE_CAPITAL_BASIS"),
))
def test_physical_metrics_require_economic_nav_authority_after_archive(tmp_path, field, basis, issue):
    inputs = (100., 50., 90.)
    control = normalize(bundle(inputs, times=(0, 10, 20)), plan(asof_ns=20)).data["metrics"]
    assert control["physical_funds_growth"]["value"] == pytest.approx(-.1)
    assert control["physical_funds_max_drawdown"]["value"] == .5
    meta = manifest(end=20)
    meta["economics"][field] = basis
    evidence = bundle(inputs, times=(0, 10, 20), meta=meta)
    archive = export_evidence(evidence, tmp_path / "inputs")
    request = dict(runs=(evidence.manifest.key,), plan=plan(asof_ns=20))
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))).prepare_returns(**request)
    restored = QuantBTDiagnostics(DirectoryEvidenceSource(archive)).prepare_returns(**request)
    assert restored.identity == memory.identity
    panel = restored.to_dict(public=True)["panels"][0]
    assert panel["status"] == "BLOCKED" and issue in panel["reasons"]
    for metric in ("physical_funds_growth", "physical_funds_max_drawdown"):
        assert panel["metrics"][metric] == dict(value=None, status="UNAVAILABLE", reason=issue, unit="ratio")


@pytest.mark.parametrize(("native_middle", "rate", "expected", "reason"), (
    (0., math.ldexp(1., -50), 0., None),
    (math.ldexp(1., -1040), math.ldexp(1., -20), math.ldexp(1., -1060), None),
    (math.ldexp(1., -1040), math.ldexp(1., -50), None, "FX_CONVERSION_UNDERFLOW"),
))
def test_positive_conversions_cannot_fabricate_a_zero_nav(native_middle, rate, expected, reason):
    meta = manifest(end=20, currency="EUR")
    meta["source_revisions"].append(dict(
        source_id="fx", revision="1", kind="fx", depends_on=[], independent=True,
    ))
    times = (0, 10, 20)
    fx = [dict(time_ns=time, available_at_ns=time, native_currency="EUR",
               reporting_currency="USD", rate=value, max_age_ns=0, source_id="fx", revision="1")
          for time, value in zip(times, (1., rate, 1.), strict=True)]
    nav = math.ldexp(1., -1040)
    panel = normalize(bundle((nav, native_middle, nav), times=times, meta=meta, fx=fx),
                      plan(asof_ns=20)).data
    middle = panel["rows"][1]
    assert middle["physical_equity"] == expected
    if reason is not None:
        assert reason in middle["reasons"]
        assert middle["simple_net_return"] is None
        assert panel["metrics"]["physical_funds_max_drawdown"]["status"] == "UNAVAILABLE"
    elif expected == 0.:
        assert middle["simple_net_return"] == -1
        assert panel["metrics"]["physical_funds_max_drawdown"]["value"] == 1.
    else:
        assert middle["log_net_return"] == pytest.approx(math.log(rate))
        assert panel["rows"][2]["simple_net_return"] == math.ldexp(1., 20) - 1


@pytest.mark.parametrize("value,expected", [(0.,1.),(-50.,1.5)])
def test_bankruptcy_retains_crossing_loss(value, expected):
    p = normalize(bundle((100.,value)), plan()).data
    assert p["rows"][-1]["native_equity"] == value
    assert p["rows"][-1]["simple_net_return"] == -expected
    assert p["rows"][-1]["log_net_return"] is None
    assert p["rows"][-1]["log_reason"] == "NONPOSITIVE_GROSS_RETURN"
    assert p["metrics"]["investment_max_drawdown"]["value"] == expected
    assert p["metrics"]["cagr"]["value"] is None


def test_no_negative_denominator_continuation_and_explicit_recap():
    p = normalize(bundle((100.,-50.,10.), times=(0,DAY,YEAR)), plan()).data
    assert p["rows"][-1]["simple_net_return"] is None
    assert "NONPOSITIVE_CAPITAL_CONTINUATION" in p["rows"][-1]["reasons"]
    d = bundle((100.,-50.,10.), times=(0,DAY,YEAR)).record.data
    d["tables"]["economic_path"][-1]["segment_id"] = "recap2"
    p = normalize(reseal(d), plan()).data
    assert p["rows"][-1]["unit_nav"] == 1
    assert p["metrics"]["total_return"]["value"] is None
    assert "EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING" in p["reasons"]


def test_unknown_flows_and_missing_boundary_never_infer_zero():
    m = manifest(flow="UNKNOWN")
    p = normalize(bundle(meta=m), plan()).data
    assert p["status"] == "BLOCKED" and "FLOW_HISTORY_UNKNOWN" in p["reasons"]
    m = flow_manifest()
    f = flow(DAY,50.,100.,150.)
    f["pre_equity"] = None
    p = normalize(bundle((100.,165.),meta=m,cashflows=[f]),plan()).data
    assert p["metrics"]["total_return"]["value"] is None


@pytest.mark.parametrize("kind", ["FUNDING","FEE","INTEREST","REWARD","PNL","BORROW_PRINCIPAL"])
def test_investment_economics_are_not_investor_flows(kind):
    m = flow_manifest()
    p = normalize(bundle((100.,110.),meta=m,cashflows=[flow(DAY,10.,100.,110.,kind=kind)]),plan()).data
    assert p["rows"][-1]["external_flow"] == 0
    assert p["metrics"]["total_return"]["value"] == pytest.approx(.1)
    # Borrow principal itself must already be offset by debt in authoritative NAV.
    if kind == "BORROW_PRINCIPAL":
        p = normalize(bundle((100.,100.),meta=m,cashflows=[flow(DAY,10.,100.,100.,kind=kind)]),plan()).data
        assert p["metrics"]["total_return"]["value"] == 0


def test_internal_transfer_has_linked_legs_and_scope_is_not_a_label():
    m = flow_manifest()
    m["scope"]["members"] = ["a","b"]
    f = flow(DAY,50.,100.,100.,source="a",target="b",kind="TRANSFER")
    p = normalize(bundle((100.,100.),meta=m,cashflows=[f]),plan()).data
    assert "INTERNAL_TRANSFER_LINKAGE_MISSING" in p["reasons"]
    f["legs"] = [dict(scope_id="a",amount=-50.,link_id="transfer1"),dict(scope_id="b",amount=50.,link_id="transfer1")]
    p = normalize(bundle((100.,100.),meta=m,cashflows=[f]),plan()).data
    assert p["metrics"]["total_return"]["value"] == 0
    m["scope"] = dict(scope_id="b",kind="SLEEVE",members=[],attribution="RECONCILED_SLEEVE")
    f["pre_equity"],f["post_equity"] = 100.,150.
    p = normalize(bundle((100.,150.),meta=m,cashflows=[f]),plan()).data
    assert p["rows"][-1]["external_flow"] == 50
    assert p["metrics"]["total_return"]["value"] == 0


@pytest.mark.parametrize("bad", ["MISSING","STALE","UNVALUED"])
def test_missing_not_flat_zero(bad):
    d = bundle().record.data
    d["tables"]["economic_path"][-1]["status"] = bad
    p = normalize(reseal(d),plan()).data
    assert p["rows"][-1]["simple_net_return"] is None
    assert p["metrics"]["total_return"]["value"] is None
    good = normalize(bundle((100.,100.)),plan()).data
    assert good["rows"][-1]["simple_net_return"] == 0


def test_no_fill_still_has_held_asset_mark_to_market():
    p = normalize(bundle((1000.,1010.)),plan()).data
    assert p["rows"][-1]["simple_net_return"] == pytest.approx(.01)
    assert p["rows"][-1]["net_pnl"] == 10


def test_late_opening_mark_gates_archived_return_and_pnl(tmp_path):
    from .test_sources import _directory

    data = bundle((100., 110.), times=(0, 10)).record.data
    data["tables"]["economic_path"][0]["available_at_ns"] = 20
    evidence = reseal(data)
    archive = tmp_path / "archive"
    _directory(archive, evidence)
    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))

    def read(service, cutoff):
        return service.prepare_returns(
            runs=(evidence.manifest.key,), plan=plan(asof_ns=cutoff),
        ).to_dict()["series"][0]["panel"]

    for cutoff in (10, 19, 20):
        panel = read(QuantBTDiagnostics(DirectoryEvidenceSource(archive)), cutoff)
        assert panel == read(memory, cutoff)
        row = panel["rows"][-1]
        assert (row["available_at_ns"], row["valuation_available_at_ns"]) == (20, 10)
        assert row["native_equity"] == row["physical_equity"] == 110.
        assert panel["physical_path"][-1]["available_at_ns"] == 10
        if cutoff < 20:
            assert "UNIT_PATH_CONTINUITY_UNAVAILABLE" in row["reasons"]
            assert row["simple_net_return"] is row["net_pnl"] is row["unit_nav"] is None
        else:
            assert row["simple_net_return"] == pytest.approx(.1)
            assert row["net_pnl"] == 10.
            assert panel["unit_path"][-1]["available_at_ns"] == 20

    original = normalize(bundle((100., 110.), times=(0, 10)), plan(asof_ns=10)).data
    assert (original["rows"][1]["available_at_ns"], original["rows"][1]["valuation_available_at_ns"]) == (10, 10)
    assert original["rows"][1]["net_pnl"] == 10.


def test_pending_valuation_status_is_masked_through_cold_archive_and_export(tmp_path):
    from .test_sources import _directory

    early = []
    for disposition in ("VALID", "MISSING"):
        data = bundle((100., 110.), times=(0, 20)).record.data
        mark = data["tables"]["economic_path"][-1]
        mark.update(available_at_ns=21, status=disposition, active_exposure=1.,
                    event_refs=[disposition])
        evidence = reseal(data)
        archive = tmp_path / ("inputs-" + disposition)
        _directory(archive, evidence)
        for cutoff in (20, 21):
            reader = QuantBTDiagnostics(DirectoryEvidenceSource(archive))
            result = reader.prepare_returns(runs=(evidence.manifest.key,), plan=plan(asof_ns=cutoff))
            exported = result.export(tmp_path / f"report-{disposition}-{cutoff}")
            restored = APFResult(Record((exported / "report.json").read_text(encoding="utf-8")))
            assert result.identity == restored.identity
            panel = restored.to_dict()["series"][0]["panel"]
            row = panel["rows"][-1]
            if cutoff == 20:
                assert row["valuation_status"] == "NOT_AVAILABLE"
                assert row["reasons"] == ["VALUATION_NOT_AVAILABLE"]
                assert row["native_equity"] is row["simple_net_return"] is row["active_exposure"] is None
                assert row["event_refs"] == []
                early.append((row, panel["invalidity"]))
            else:
                assert row["valuation_status"] == disposition
                assert row["event_refs"] == [disposition]
                if disposition == "VALID":
                    assert row["simple_net_return"] == pytest.approx(.1)
                    assert panel["invalidity"] == []
                else:
                    assert row["simple_net_return"] is None
                    assert panel["invalidity"][0]["reasons"] == ["VALUATION_MISSING"]
    assert early[0] == early[1]


def test_fx_and_flow_keep_source_clocks_through_the_unit_prefix_and_recap():
    m = flow_manifest(end=13)
    m["economics"]["native_currency"] = "EUR"
    m["source_revisions"].append(dict(source_id="fx", revision="1", kind="fx", depends_on=[], independent=True))
    deposit = dict(flow(5, 50., 100., 150.), currency="EUR", available_at_ns=12)
    rates = [dict(time_ns=t, available_at_ns=ready, native_currency="EUR", reporting_currency="USD",
                  rate=1.25, max_age_ns=0, source_id="fx", revision="1")
             for t, ready in ((0, 18), (5, 11), (10, 12), (11, 14), (12, 16), (13, 17))]
    data = bundle((100., 165., 150., 200., 230.), times=(0, 10, 11, 12, 13),
                  meta=m, cashflows=[deposit], fx=rates).record.data
    for row, ready in zip(data["tables"]["economic_path"], (20, 13, 15, 16, 17), strict=True):
        row["available_at_ns"] = ready
        if row["time_ns"] >= 12:
            row["segment_id"] = "recap"
    panel = normalize(reseal(data), plan(asof_ns=20)).data
    _, paid, drawdown, recap, post_recap = panel["rows"]
    assert paid["external_flow"] == 62.5 and paid["net_pnl"] == 18.75
    assert paid["simple_net_return"] == pytest.approx(.1)
    assert drawdown["investment_drawdown"] == pytest.approx(1. - 150. / 165.)
    assert [r["available_at_ns"] for r in panel["rows"]] == [20, 20, 20, 16, 17]
    assert [r["valuation_available_at_ns"] for r in panel["rows"]] == [20, 13, 15, 16, 17]
    assert recap["unit_nav"] == 1. and post_recap["simple_net_return"] == pytest.approx(.15)
    flow_physical = [r for r in panel["physical_path"] if r["time_ns"] == 5]
    assert [(r["physical_equity"], r["available_at_ns"]) for r in flow_physical] == [(125., 12), (187.5, 12)]
    assert [r["available_at_ns"] for r in panel["unit_path"] if r["time_ns"] == 5] == [20, 20]

    data["tables"]["fx"][1]["available_at_ns"] = 13
    blocked = normalize(reseal(data), plan(asof_ns=20)).data["rows"][1]
    assert "FX_MISSING_OR_STALE" in blocked["reasons"]
    assert blocked["simple_net_return"] is None and blocked["physical_equity"] == 206.25


def test_revision_graph_mismatch_and_independent_carry():
    m = manifest()
    m["source_revisions"] += [dict(source_id="fill",revision="2",kind="fill",depends_on=[],independent=True),
        dict(source_id="carry",revision="1",kind="carry",depends_on=[dict(source_id="fill",revision="1")],independent=False)]
    p = normalize(bundle(meta=m),plan()).data
    assert "DEPENDENCY_REVISION_MISMATCH:carry" in p["reasons"]
    m["source_revisions"][-1].update(independent=True,depends_on=[])
    assert normalize(bundle(meta=m),plan()).data["status"] == "SUPPORTED_RETURN"


def test_fx_depeg_and_no_future_join():
    m = manifest(currency="USDT")
    m["source_revisions"].append(dict(source_id="fx",revision="1",kind="fx",depends_on=[],independent=True))
    fx = [dict(time_ns=t,available_at_ns=t,native_currency="USDT",reporting_currency="USD",rate=r,max_age_ns=0,source_id="fx",revision="1") for t,r in ((0,1.),(YEAR,.9))]
    p = normalize(bundle((100.,100.),meta=m,fx=fx),plan()).data
    assert p["metrics"]["total_return"]["value"] == pytest.approx(-.1)
    fx[0]["time_ns"],fx[0]["available_at_ns"] = 1,1
    p = normalize(bundle((100.,100.),meta=m,fx=fx),plan()).data
    assert p["metrics"]["total_return"]["value"] is None
    assert "FX_MISSING_OR_STALE" in p["reasons"]


def test_immutable_after_copy_pickle_and_caller_mutation():
    original = bundle()
    for cloned in (deepcopy(original),pickle.loads(pickle.dumps(original))):
        d = cloned.record.data
        d["tables"]["economic_path"][-1]["equity"] = -200
        assert cloned == original
        assert normalize(cloned,plan()) == normalize(original,plan())


def test_decimal_independent_unitization_oracle_100_seeds():
    rng = random.Random(731)
    for _ in range(100):
        initial = Decimal(rng.randint(100,10000))
        gross1 = Decimal(rng.randint(80,120))/100
        deposit = Decimal(rng.randint(1,100))
        gross2 = Decimal(rng.randint(80,120))/100
        pre, post = initial*gross1, initial*gross1+deposit
        terminal = post*gross2
        expected = gross1*gross2-1
        actual = exact_interval(float(initial),1.,float(terminal),((float(pre),float(post),float(deposit)),))
        assert actual.simple_return == pytest.approx(float(expected),abs=2e-14)


def test_boundary_reconciliation_has_no_absolute_currency_epsilon():
    with pytest.raises(ValueError,match="RECONCILIATION"):
        exact_interval(1e-13,1.,3e-13,((1e-13,3e-13,1e-13),))
    base = exact_interval(100.,1.,165.,((100.,150.,50.),))
    tiny = exact_interval(1e-13,1.,1.65e-13,((1e-13,1.5e-13,5e-14),))
    assert tiny.simple_return == pytest.approx(base.simple_return,abs=2e-14)


def test_positive_tiny_nav_is_not_mislabeled_bankrupt_by_rounded_simple_return():
    p = normalize(bundle((100.,1e-18)),plan()).data
    assert p["unit_path"][-1]["unit_nav"] > 0
    assert p["unit_path"][-1]["log_net_return"] == pytest.approx(math.log(1e-20))
    assert p["unit_path"][-1]["log_reason"] is None


def test_constant_scale_log_and_simple_invariance():
    a = normalize(bundle((100.,80.,110.),times=(0,DAY,YEAR)),plan()).data
    b = normalize(bundle((10000.,8000.,11000.),times=(0,DAY,YEAR)),plan()).data
    assert [r["simple_net_return"] for r in a["rows"]] == [r["simple_net_return"] for r in b["rows"]]
    assert [r["log_net_return"] for r in a["rows"]] == [r["log_net_return"] for r in b["rows"]]


def test_old_no_flow_reporting_contract_still_rejects_flows():
    from quantbt.metrics.report_contracts import ReportingContractV1
    with pytest.raises(NotImplementedError):
        ReportingContractV1(scope="full",unit="account_period",currency="USD",baseline_equity=100,
            baseline_time_ns=0,scope_end_ns=YEAR,sampling="observed_bar",annual_periods=365,
            equity_clock="recorded_event",cashflows="twr")
