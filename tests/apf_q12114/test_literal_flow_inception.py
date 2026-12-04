"""Finite APF compositions; archived NAV is input, never a trading simulation."""
from copy import deepcopy
import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt.diagnostics.apf.dependence import pair_diagnostics, pearson
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.normalization import normalize
from quantbt.diagnostics.apf.recipes import APFRecipe
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource

from tests.apf_q12113.fixtures import DAY, bundle, flow, flow_manifest, manifest, plan, reseal


def retain(name, data):
    root = os.environ.get("Q121_EVIDENCE_DIR")
    if root is not None:
        with (Path(root) / (name + ".json")).open("x") as stream:
            json.dump(data, stream, sort_keys=True, allow_nan=False)
            stream.write("\n")


def investment_path(returns, day, amount):
    value = 1000.
    values, event = [value], None
    if day == 0:
        event = flow(0, abs(amount), value, value + amount, sequence=3,
                     source="investor" if amount > 0 else "account",
                     target="account" if amount > 0 else "investor",
                     kind="DEPOSIT" if amount > 0 else "WITHDRAWAL")
        value += amount
    for index, change in enumerate(returns, 1):
        value *= 1. + change
        if index == day:
            event = flow(index * DAY, abs(amount), value, value + amount,
                         source="investor" if amount > 0 else "account",
                         target="account" if amount > 0 else "investor",
                         kind="DEPOSIT" if amount > 0 else "WITHDRAWAL")
            value += amount
        values.append(value)
    return values, event


@pytest.mark.parametrize("day", [0, 16, 32])
@pytest.mark.parametrize("amount", [100., -100.])
def test_investor_flow_timing_cannot_create_return_correlation(day, amount):
    indices = np.arange(32)
    returns = ((indices * 7) % 37 - 18) * .001
    reference = ((indices * 11) % 41 - 20) * .001
    times = tuple(index * DAY for index in range(33))
    plain_values, _ = investment_path(returns, None, 0.)
    flow_values, event = investment_path(returns, day, amount)
    control = bundle(plain_values, times=times, meta=manifest(end=times[-1]))
    changed = bundle(flow_values, times=times, meta=flow_manifest(end=times[-1]), cashflows=[event])
    options = plan(asof_ns=times[-1], frequency_ns=DAY)
    left, right = normalize(control, options).data, normalize(changed, options).data
    x = [row["simple_net_return"] for row in left["rows"][1:]]
    y = [row["simple_net_return"] for row in right["rows"][1:]]
    recipe = APFRecipe(0, times[-1], "flow-correlation-literal-v1", min_pair=16)
    a, b = pair_diagnostics(x, reference, recipe), pair_diagnostics(y, reference, recipe)
    retain("flow-" + str(day) + "-" + ("deposit" if amount > 0 else "withdrawal"),
           dict(input_control=control.record.data, input_changed=changed.record.data,
                control=left, changed=right, reference=reference.tolist(),
                dependence_control=a, dependence_changed=b))
    assert left["status"] == right["status"] == "SUPPORTED_RETURN"
    np.testing.assert_allclose(x, returns, rtol=0, atol=1e-14)
    np.testing.assert_allclose(y, returns, rtol=0, atol=1e-14)
    assert a["unconditional"]["pearson_simple"]["value"] == pytest.approx(
        b["unconditional"]["pearson_simple"]["value"], abs=1e-14)
    assert a["unconditional"]["spearman"] == b["unconditional"]["spearman"]
    assert right["metrics"]["total_return"]["value"] == pytest.approx(
        float(np.prod(1. + returns) - 1.), abs=1e-14)
    assert left["metrics"]["physical_funds_growth"]["value"] != pytest.approx(
        right["metrics"]["physical_funds_growth"]["value"])
    assert sum(row["external_flow"] for row in right["rows"]) == amount


@pytest.mark.parametrize("bad", ["MISSING", "STALE", "UNVALUED"])
def test_before_inception_is_absent_not_flat_and_missing_is_not_zero(bad):
    meta = manifest(end=4 * DAY)
    meta["clock"].update(start_ns=2 * DAY, frequency_ns=DAY)
    good = bundle((100., 100., 100.), times=(2 * DAY, 3 * DAY, 4 * DAY), meta=meta)
    data = good.record.data
    data["tables"]["economic_path"][1]["status"] = bad
    changed = reseal(data)
    options = plan(asof_ns=4 * DAY, frequency_ns=DAY)
    flat, missing = normalize(good, options).data, normalize(changed, options).data
    constant = pearson([0., 0.], [1., -1.], min_n=2)
    retain("inception-" + bad, dict(input_flat=good.record.data, input_missing=changed.record.data,
                                   flat=flat, missing=missing, constant=constant))
    assert [row["period_end_ns"] for row in flat["rows"]] == [2 * DAY, 3 * DAY, 4 * DAY]
    assert all(row["period_start_ns"] >= 2 * DAY for row in flat["rows"])
    assert flat["rows"][0]["simple_net_return"] is None
    assert [row["simple_net_return"] for row in flat["rows"][1:]] == [0., 0.]
    assert flat["status"] == "SUPPORTED_RETURN" and flat["qualified_intervals"] == 2
    assert missing["rows"][1]["simple_net_return"] is None
    assert "VALUATION_" + bad in missing["rows"][1]["reasons"]
    assert missing["qualified_intervals"] == 0
    assert constant["value"] is None and constant["reason"] == "CONSTANT_SERIES"


def test_new_candidate_discovered_after_cutoff_is_not_in_asof_pool():
    end = 4 * DAY
    known = bundle((100., 110.), times=(0, end), meta=manifest(run="known", end=end))
    meta = manifest(run="new-family", end=end)
    meta["clock"]["available_at_ns"] = end + DAY
    snapshots, results, full_keys = [], [], None
    for terminal in (80., -1000.):
        future = bundle((100., terminal), times=(0, end), meta=meta)
        owner = QuantBTDiagnostics(InMemoryEvidenceSource((known, future)))
        earlier = owner.catalog(asof_ns=end)
        later = owner.catalog(asof_ns=end + DAY)
        result = owner.prepare_returns(runs=(known.manifest.key,), plan=plan(asof_ns=end))
        snapshots.append(earlier.identity)
        results.append(result.identity)
        full_keys = [dict(run_id=m.key.run_id, revision=m.key.revision) for m in later.manifests]
        retain("discovery-" + ("ordinary" if terminal == 80. else "adversarial"),
               dict(input_known=known.record.data, input_future=future.record.data,
                    earlier_keys=[m.record.data["key"] for m in earlier.manifests],
                    later_keys=full_keys, earlier_catalog=earlier.identity, result=result.to_dict()))
        assert tuple(m.key for m in earlier.manifests) == (known.manifest.key,)
        with pytest.raises(EvidenceError, match="absent or unavailable at the catalog cutoff"):
            earlier.snapshot((future.manifest.key,))
        assert set(m.key for m in later.manifests) == {known.manifest.key, future.manifest.key}
    assert snapshots[0] == snapshots[1] and results[0] == results[1]
    assert {row["run_id"] for row in full_keys} == {"known", "new-family"}


@pytest.mark.parametrize("boundary", ["valid", "missing", "stale", "future"])
def test_cross_currency_flow_uses_causal_fx_at_both_boundary_marks(boundary):
    end = 2 * DAY
    meta = flow_manifest(end=end)
    meta["economics"].update(native_currency="USDT", risk_numeraire="USD")
    meta["source_revisions"].append(dict(source_id="fx", revision="1", kind="fx", depends_on=[], independent=True))
    event = flow(DAY, 50., 100., 150.)
    event["currency"] = "USDT"
    fx = [dict(time_ns=t, available_at_ns=t, native_currency="USDT", reporting_currency="USD",
               rate=rate, max_age_ns=0, source_id="fx", revision="1")
          for t, rate in ((0, 1.), (DAY, .8), (end, .9))]
    if boundary == "missing":
        del fx[1]
    elif boundary == "stale":
        fx[1].update(time_ns=DAY - 1, available_at_ns=DAY - 1)
    elif boundary == "future":
        fx[1]["available_at_ns"] = DAY + 1
    original = bundle((100., 165.), times=(0, end), meta=meta, cashflows=[event], fx=fx)
    frozen = deepcopy(original.record.data)
    panel = normalize(original, plan(asof_ns=end)).data
    retain("fx-boundary-" + boundary, dict(input=frozen, result=panel))
    assert original.record.data == frozen
    if boundary == "valid":
        assert panel["status"] == "SUPPORTED_RETURN"
        assert panel["rows"][-1]["physical_equity"] == pytest.approx(148.5)
        assert panel["rows"][-1]["external_flow"] == pytest.approx(40.)
        assert panel["rows"][-1]["units"] == pytest.approx(150.)
        assert panel["metrics"]["total_return"]["value"] == pytest.approx(-.01)
        assert panel["metrics"]["physical_funds_growth"]["value"] == pytest.approx(.485)
        assert [row["unit_nav"] for row in panel["unit_path"]] == pytest.approx([1., .8, .8, .99])
    else:
        assert panel["rows"][-1]["simple_net_return"] is None
        assert panel["metrics"]["total_return"]["value"] is None
        assert "FX_MISSING_OR_STALE" in panel["reasons"]
