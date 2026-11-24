"""A121-14 source integration; main supplies the no-native namespace bootstrap."""

from dataclasses import asdict
from functools import wraps
import json

import numpy as np

from quantbt.diagnostics.apf.contracts import APFPlan, EvidenceBudget, EvidenceBundle
from quantbt.diagnostics.apf.models import fit_research as source_fit_research
from quantbt.diagnostics.apf.recipes import APFRecipe
import quantbt.diagnostics.apf.research as research
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource


DAY = 86_400_000_000_000
CUTOFF = 32
END = 64
LATE_START = 8


def _bundle(run, returns, *, start, end, prefix=False):
    revision = "prefix-1" if prefix else "full-2"
    manifest = dict(
        schema="quantbt.run_evidence.v1",
        key=dict(source_namespace="synthetic", producer_id="a12114-refit",
                 run_id=run, revision=revision),
        alpha=dict(family_id=run, version_id="v1", lineage_id=run,
                   code_digest="a" * 64,
                   parameter_binding=dict(kind="STATIC", digest="b" * 64)),
        scope=dict(scope_id=run, kind="ACCOUNT", members=[], attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=start * DAY, end_ns=end * DAY,
                   available_at_ns=end * DAY, watermark_ns=end * DAY,
                   calendar="UTC_24x7", frequency_ns=DAY),
        stage="research", execution_environment="simulated", promotion_stage="research",
        evidence_role="strict_OOS", observation_status="modeled",
        status="SEALED_PREFIX" if prefix else "COMMITTED",
        economics=dict(native_currency="USD", risk_numeraire="USD",
                       capital_basis="FULL_ACCOUNT", valuation_basis="FULL_ECONOMIC_NAV",
                       flow_contract="ATTESTED_NONE", flow_attestation="c" * 64,
                       execution_profile="synthetic", account_profile="netting",
                       fee_profile="already_net", funding_profile="explicit"),
        reconciliation="RECONCILED",
        source_revisions=[dict(source_id="nav", revision=revision, kind="valuation",
                               depends_on=[], independent=True)],
        supersedes=None, worker_attempt="literal-completion-01",
        research_attempt="a12114-" + run,
    )
    equity = 10_000. * np.r_[1., np.cumprod(1. + returns[start:end])]
    marks = [dict(time_ns=day * DAY, sequence=2, available_at_ns=day * DAY,
                  equity=float(value), status="VALID", segment_id="s1",
                  active_exposure=1., event_refs=[])
             for day, value in zip(range(start, end + 1), equity)]
    return EvidenceBundle.from_frames(manifest, economic_path=marks)


def _plan(end):
    return APFPlan(end * DAY, "USD", "USD", "UTC_24x7", DAY, min_overlap=16)


def _series(result):
    return {s["manifest"]["key"]["run_id"]: s for s in result.record.data["series"]}


def _assert_fit(fit, keys, start, training, returns, recipe):
    intervals = [(day * DAY, (day + 1) * DAY) for day in range(start, CUTOFF)]
    prior = _series(training)
    assert fit["status"] == "FITTED_TRAIN_ONLY"
    assert fit["interval"] == [start * DAY, CUTOFF * DAY]
    assert fit["intervals"] == [list(interval) for interval in intervals]
    assert fit["observations"] == CUTOFF - start >= recipe.min_pair
    assert fit["fit_available_at_ns"] == recipe.evaluation_start_ns == CUTOFF * DAY
    assert fit["snapshot_id"] == training.record.data["snapshot_id"]
    assert fit["run_keys"] == [asdict(key) for key in keys]
    assert fit["train_run_keys"] == [prior[key.run_id]["manifest"]["key"] for key in keys]
    assert fit["selection"] == "NO_EVALUATION_OUTCOMES_CONSUMED"

    # Assemble the oracle independently of production alignment/covariance helpers.
    columns = []
    for key in keys:
        rows = {(r["period_start_ns"], r["period_end_ns"]): r
                for r in prior[key.run_id]["panel"]["rows"]}
        selected = [rows[interval] for interval in intervals]
        assert all(not row["reasons"] and row["available_at_ns"] <= CUTOFF * DAY
                   and row["data_role"] == "strict_OOS" for row in selected)
        columns.append([row["simple_net_return"] for row in selected])
    values = np.asarray(columns, dtype=float).T
    declared = np.column_stack([returns[key.run_id][start:CUTOFF] for key in keys])
    np.testing.assert_allclose(values, declared, rtol=0., atol=1e-14)
    sample = np.atleast_2d(np.cov(values, rowvar=False, ddof=1))
    expected = ((1. - recipe.shrinkage) * sample
                + recipe.shrinkage * np.diag(np.diag(sample)))
    covariance = fit["covariance"]
    assert covariance["observations"] == CUTOFF - start
    assert covariance["estimator"] == "sample_ddof1_shrink_diagonal_v1"
    assert covariance["shrinkage"] == recipe.shrinkage
    np.testing.assert_allclose(covariance["matrix"], expected, rtol=2e-13, atol=1e-18)
    inverse_vol = 1. / np.std(values, axis=0, ddof=1)
    np.testing.assert_allclose(fit["weights"]["weights"], inverse_vol / inverse_vol.sum(),
                               rtol=2e-13, atol=1e-15)


def test_actual_prefix_refit_cache_and_future_invariance(monkeypatch):
    days = np.arange(END, dtype=float)
    left = ((days % 7) - 3.) * .001 + .00015 * days
    right = (((3. * days) % 11) - 5.) * .0007 - .00004 * days
    left[:LATE_START] += np.array([-.025, .018, -.014, .030, -.022, .026, -.019, .021])
    right[:LATE_START] += np.array([.020, -.015, .024, -.018, .028, -.021, .016, -.025])
    candidate = .35 * left - .2 * right + (((5. * days) % 13) - 6.) * .0006
    returns = dict(a=left, b=right, c=candidate)
    starts = dict(a=0, b=0, c=LATE_START)
    prefix = tuple(_bundle(run, values, start=starts[run], end=CUTOFF, prefix=True)
                   for run, values in returns.items())
    full = tuple(_bundle(run, values, start=starts[run], end=END)
                 for run, values in returns.items())
    budget = EvidenceBudget(max_runs=3, max_rows=256, max_scan_entries=3,
                            max_manifest_bytes=16 * 1024, max_artifact_bytes=128 * 1024,
                            max_total_bytes=2 * 1024**2, cache_bytes=4 * 1024**2)
    training_owner = QuantBTDiagnostics(InMemoryEvidenceSource(prefix, budget=budget), budget=budget)
    training = training_owner.prepare_returns(runs=tuple(b.manifest.key for b in prefix),
                                               plan=_plan(CUTOFF))
    print("A12114_TRAIN " + json.dumps(dict(
        result=training.identity, work=dict(training_owner.work),
        coverage={run: [series["manifest"]["clock"]["start_ns"],
                        series["manifest"]["clock"]["end_ns"]]
                  for run, series in _series(training).items()}), separators=(",", ":")), flush=True)
    owner = QuantBTDiagnostics(InMemoryEvidenceSource(full, budget=budget), budget=budget)
    runs = tuple(bundle.manifest.key for bundle in full)
    recipe = APFRecipe(CUTOFF * DAY, END * DAY, "a12114-common-prefix-v1",
                       min_pair=16, rolling_window=32, lags=(0,), tail_mass=.25,
                       min_tail_mass=4., block_size=2, min_blocks=16, draws=8,
                       shrinkage=.25, allocator="inverse_vol")
    plan = _plan(END)
    fits, calls, active = [], {}, {"label": None}
    original_fit = research.fit_research

    @wraps(source_fit_research)
    def observe_fit(*args, **kwargs):
        if len(fits) >= 8:
            raise AssertionError("A121-14 refuses a ninth actual fit")
        fitted = original_fit(*args, **kwargs)
        fit = fitted.data
        fits.append(dict(label=active["label"], fit=fit))
        print("A12114_FIT " + json.dumps(dict(
            call=len(fits), label=active["label"], status=fit["status"],
            runs=[key["run_id"] for key in fit.get("run_keys", [])],
            interval=fit.get("interval"), observations=fit.get("observations"),
            first=fit.get("intervals", [None])[0], last=fit.get("intervals", [None])[-1],
            covariance=fit.get("covariance")), separators=(",", ":")), flush=True)
        return fitted

    # Preserve the real estimator and any passive counters installed by main.
    monkeypatch.setattr(research, "fit_research", observe_fit)

    def analyze(label, service, roster):
        active["label"] = label
        before, fit_count = dict(service.work), len(fits)
        result = service.apf(runs=roster, plan=plan, analysis_recipe=recipe,
                             candidate=roster[-1], training=training)
        calls[label] = dict(before=before, after=dict(service.work),
                            fit_delta=len(fits) - fit_count, result=result.identity)
        print("A12114_CACHE " + json.dumps(dict(label=label, **calls[label]),
                                            separators=(",", ":")), flush=True)
        return result

    base = analyze("base", owner, runs[:2])
    warm_base = analyze("warm_base", owner, runs[:2])
    expanded = analyze("expanded", owner, runs)
    warm_expanded = analyze("warm_expanded", owner, runs)
    fresh_owner = QuantBTDiagnostics(owner.source, budget=budget)
    fresh = analyze("fresh_expanded", fresh_owner, runs)

    future_returns = candidate.copy()
    future_returns[CUTOFF:] += .02
    changed_bundle = _bundle("c", future_returns, start=LATE_START, end=END)
    owner.source = InMemoryEvidenceSource((*full[:2], changed_bundle), budget=budget)
    future = analyze("future_only", owner, runs)
    total_normalizations = sum(service.work["normalizations"]
                               for service in (training_owner, owner, fresh_owner))
    total_analyses = sum(service.work.get("analysis_runs", 0)
                        for service in (training_owner, owner, fresh_owner))
    print("A12114_TOTAL " + json.dumps(dict(
        apf_calls=len(calls), prepare_returns_calls=1, analysis_runs=total_analyses,
        normalizations=total_normalizations, actual_fit_research_calls=len(fits)),
        separators=(",", ":")), flush=True)

    assert len(calls) == 6 and len(fits) == 8
    assert total_analyses == 4 and total_normalizations == 10
    assert training_owner.work["normalizations"] == 3
    assert owner.work["normalizations"] == 4 and fresh_owner.work["normalizations"] == 3
    assert training.record.data["status"] == "QUALIFIED_LEVEL_R"
    assert training.record.data["plan"]["asof_ns"] == CUTOFF * DAY
    assert training.record.data["plan"]["purpose"] == plan.purpose == "POSITIONING"
    for bundle in prefix:
        data = bundle.record.data
        clock = data["manifest"]["clock"]
        assert data["manifest"]["status"] == "SEALED_PREFIX"
        assert clock["available_at_ns"] == clock["end_ns"] == clock["watermark_ns"] == CUTOFF * DAY
        assert all(row["time_ns"] <= CUTOFF * DAY and row["available_at_ns"] <= CUTOFF * DAY
                   for row in data["tables"]["economic_path"])
    assert [len(_series(training)[run]["panel"]["rows"]) - 1 for run in ("a", "b", "c")] == [32, 32, 24]

    for label in ("base", "expanded", "fresh_expanded", "future_only"):
        call = calls[label]
        assert call["fit_delta"] == 2
        assert call["after"].get("analysis_runs", 0) == call["before"].get("analysis_runs", 0) + 1
        assert call["after"].get("analysis_cache_hits", 0) == call["before"].get("analysis_cache_hits", 0)
    for label in ("warm_base", "warm_expanded"):
        call = calls[label]
        assert call["fit_delta"] == 0
        assert call["after"]["normalizations"] == call["before"]["normalizations"]
        assert call["after"]["analysis_runs"] == call["before"]["analysis_runs"]
        assert call["after"].get("analysis_cache_hits", 0) == call["before"].get("analysis_cache_hits", 0) + 1
    assert calls["expanded"]["after"]["normalizations"] == calls["expanded"]["before"]["normalizations"] + 1
    assert calls["future_only"]["after"]["normalizations"] == calls["future_only"]["before"]["normalizations"] + 1
    assert owner.work["analysis_runs"] == 3 and owner.work["analysis_cache_hits"] == 2
    for service in (training_owner, owner, fresh_owner):
        assert service.work["financial_replays"] == service.work["cache_evictions"] == 0
        assert 0 < service.retained_cache_bytes <= service.budget.cache_bytes

    expected_calls = [("base", runs[:2], 0), ("base", runs[:1], 0),
                      ("expanded", runs, LATE_START), ("expanded", runs[:2], 0),
                      ("fresh_expanded", runs, LATE_START), ("fresh_expanded", runs[:2], 0),
                      ("future_only", runs, LATE_START), ("future_only", runs[:2], 0)]
    for observed, (label, keys, start) in zip(fits, expected_calls):
        assert observed["label"] == label
        _assert_fit(observed["fit"], keys, start, training, returns, recipe)
    for index, result in enumerate((base, expanded, fresh, future)):
        allocator = result.record.data["analysis"]["allocator"]
        assert fits[2 * index]["fit"] == allocator["fit"]
        assert fits[2 * index + 1]["fit"] == allocator["same_allocator_without_candidate"]["fit"]

    assert base.to_json() == warm_base.to_json()
    assert expanded.to_json() == warm_expanded.to_json() == fresh.to_json()
    assert base.identity != expanded.identity != future.identity
    assert base.record.data["snapshot_id"] != expanded.record.data["snapshot_id"]
    assert expanded.record.data["snapshot_id"] != future.record.data["snapshot_id"]
    base_analysis = base.record.data["analysis"]
    expanded_analysis = expanded.record.data["analysis"]
    future_analysis = future.record.data["analysis"]
    old_fit = base_analysis["allocator"]["fit"]
    new_fit = expanded_analysis["allocator"]["fit"]
    assert old_fit["intervals"] == [list((day * DAY, (day + 1) * DAY)) for day in range(CUTOFF)]
    assert new_fit["intervals"] == old_fit["intervals"][LATE_START:]
    assert old_fit == expanded_analysis["allocator"]["same_allocator_without_candidate"]["fit"]
    assert not np.allclose(np.asarray(new_fit["covariance"]["matrix"])[:2, :2],
                           old_fit["covariance"]["matrix"], rtol=1e-6, atol=1e-15)

    for result in (base, expanded, warm_base, warm_expanded, fresh, future):
        data = result.record.data
        analysis = data["analysis"]
        assert data["status"] == "QUALIFIED_LEVEL_R"
        assert analysis["contribution"] == dict(status="NOT_REQUESTED", surface=[])
        assert analysis["support"]["joint_observations"] == END - CUTOFF == 32
        assert analysis["support"]["complete_calendar"] is True
        assert analysis["support"]["temporal_blocks"] == recipe.min_blocks == 16
        assert analysis["allocator"]["status"] == "FROZEN_TRAIN_ONLY_RESEARCH_NOT_DEPLOYABLE"
        assert analysis["allocator"]["evaluation"]["status"] == "SUPPORTED_RETURN_SCREEN"
        assert analysis["factor_replication"]["status"] == "TRAIN_FITTED_DESCRIPTIVE_NOT_ALPHA_EDGE"
        assert analysis["score_or_capital_mutation"] is False

    # Same RunKey/metadata, a new semantic table digest, and only future c values differ.
    original_data, changed_data = full[-1].record.data, changed_bundle.record.data
    original_manifest, changed_manifest = original_data["manifest"], changed_data["manifest"]
    assert original_manifest.pop("table_digest") != changed_manifest.pop("table_digest")
    assert original_manifest == changed_manifest
    original_marks = original_data["tables"]["economic_path"]
    changed_marks = changed_data["tables"]["economic_path"]
    assert [r for r in original_marks if r["time_ns"] <= CUTOFF * DAY] == [
        r for r in changed_marks if r["time_ns"] <= CUTOFF * DAY]
    assert original_marks[-1]["equity"] != changed_marks[-1]["equity"]
    before_series, after_series = _series(expanded), _series(future)
    for run in ("a", "b"):
        assert before_series[run] == after_series[run]
    prior_c, future_c = before_series["c"]["panel"]["rows"], after_series["c"]["panel"]["rows"]
    assert [r for r in prior_c if r["period_end_ns"] <= CUTOFF * DAY] == [
        r for r in future_c if r["period_end_ns"] <= CUTOFF * DAY]
    prior_returns = [r["simple_net_return"] for r in prior_c if r["period_start_ns"] >= CUTOFF * DAY]
    changed_returns = [r["simple_net_return"] for r in future_c if r["period_start_ns"] >= CUTOFF * DAY]
    assert len(prior_returns) == len(changed_returns) == 32
    np.testing.assert_allclose(np.asarray(changed_returns) - prior_returns, .02, rtol=0., atol=1e-14)
    np.testing.assert_array_equal(new_fit["covariance"]["matrix"],
                                  future_analysis["allocator"]["fit"]["covariance"]["matrix"])
    assert new_fit == future_analysis["allocator"]["fit"]
    assert expanded_analysis["allocator"]["same_allocator_without_candidate"] == future_analysis["allocator"]["same_allocator_without_candidate"]
    assert expanded_analysis["factor_replication"]["coefficients"] == future_analysis["factor_replication"]["coefficients"]
    assert expanded_analysis["allocator"]["evaluation"]["path"] != future_analysis["allocator"]["evaluation"]["path"]
