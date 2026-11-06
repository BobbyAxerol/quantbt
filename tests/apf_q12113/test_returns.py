from copy import deepcopy
from decimal import Decimal
import math
import pickle
import random

import pytest

from quantbt.diagnostics.apf.contracts import EvidenceBundle, EvidenceManifest
from quantbt.diagnostics.apf.normalization import normalize
from quantbt.metrics.reporting.flow_units import exact_interval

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
