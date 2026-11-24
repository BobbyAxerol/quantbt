"""Joint synthetic discovery/prefix-fit lineage, not a deployment or edge study."""
from dataclasses import asdict, replace
import json

import numpy as np
import pytest

from quantbt.diagnostics.apf.contracts import APFPlan, EvidenceBundle
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.recipes import APFRecipe
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource
from quantbt.mode5.dossier.records import Record
from tests.apf_q12113.fixtures import DAY, manifest, mark


RECORDER = None
CUTOFF, END = 32, 64
NAMES = ('joint-a', 'joint-b', 'joint-c')


def record(name, **values):
    if RECORDER is not None:
        RECORDER(dict(name=name, **values))


def bundle(run, returns, *, end, prefix=False):
    meta = manifest(run=run, end=end * DAY)
    meta['key'].update(producer_id='cau15-joint-discovery', revision='prefix' if prefix else 'full')
    meta['scope']['scope_id'] = run
    meta['clock']['frequency_ns'] = DAY
    meta['status'] = 'SEALED_PREFIX' if prefix else 'COMMITTED'
    meta['source_revisions'][0]['revision'] = meta['key']['revision']
    meta['worker_attempt'] = 'joint-discovery-fit-v1'
    equity = 10000 * np.r_[1.0, np.cumprod(1 + returns[:end])]
    return EvidenceBundle.from_frames(meta, economic_path=[
        dict(mark(i * DAY, float(value)), active_exposure=1.0)
        for i, value in enumerate(equity)
    ])


def specifications():
    d = np.arange(END, dtype=float)
    values = (((d % 7) - 3) * .001 + .0001,
              (((3 * d) % 11) - 5) * .0007 - .00004 * d,
              (((5 * d) % 13) - 6) * .0006 + .0003)
    recipe = APFRecipe(CUTOFF * DAY, END * DAY, 'cau15-joint-discovery-v1',
        min_pair=16, rolling_window=16, lags=(0,), tail_mass=.25, min_tail_mass=4,
        block_size=2, min_blocks=16, draws=8, seed=731, shrinkage=.25,
        allocator='inverse_vol')
    cases = []
    for adversarial in (False, True):
        current = [v.copy() for v in values]
        if adversarial:
            for value, change in zip(current, (.025, -.02, .04), strict=True):
                value[CUTOFF:] += change
        prefix = tuple(bundle(run, value, end=CUTOFF, prefix=True)
                       for run, value in zip(NAMES, current, strict=True))
        full = tuple(bundle(run, value, end=END)
                     for run, value in zip(NAMES, current, strict=True))
        late = bundle('joint-future', np.full(40, .03 if adversarial else -.001), end=40)
        cases.append(dict(name='future' if adversarial else 'base', prefix=prefix, full=full,
                          late=late, recipe=recipe, raw_returns=current))
    return tuple(cases)


def test_joint_discovery_inputs_no_fit(monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError('prospective input gate forbids analysis and fitting')

    monkeypatch.setattr(QuantBTDiagnostics, 'apf', denied)
    base, future = specifications()
    assert base['recipe'] == future['recipe']
    assert base['recipe'].allocator == 'inverse_vol'
    for left, right in zip(base['prefix'], future['prefix'], strict=True):
        assert left.record.payload == right.record.payload
        assert left.manifest.record.data['clock']['available_at_ns'] == CUTOFF * DAY
    for left, right in zip(base['full'], future['full'], strict=True):
        assert left.record.payload != right.record.payload
        assert left.manifest.record.data['clock']['available_at_ns'] == END * DAY
    assert base['late'].manifest.record.data['clock']['available_at_ns'] == 40 * DAY > CUTOFF * DAY
    assert base['late'].record.payload != future['late'].record.payload
    assert all(np.all(value > -1) for case in (base, future) for value in case['raw_returns'])


def exercise(monkeypatch):
    import quantbt.diagnostics.apf.research as research
    import quantbt.diagnostics.apf.models as models

    fit_calls, covariance_calls, replications, solves, results = [], [], [], [], []
    originals = (research.fit_research, research.replication, np.linalg.lstsq, models.covariance)

    def fit(training, evaluation, keys, recipe):
        assert len(fit_calls) < 4, 'refuse a fifth fit'
        record('fit-input', ordinal=len(fit_calls), training=training.to_dict(),
               evaluation_identity=evaluation.identity, keys=tuple(asdict(k) for k in keys),
               recipe=asdict(recipe), recipe_id=recipe.identity)
        result = originals[0](training, evaluation, keys, recipe)
        fit_calls.append(result.data)
        record('fit-output', ordinal=len(fit_calls), data=result.data)
        return result

    def replication(*args, **kwargs):
        assert len(replications) < 2, 'refuse a third replication'
        replications.append(True)
        result = originals[1](*args, **kwargs)
        record('replication-output', ordinal=len(replications), data=result)
        return result

    def solve(*args, **kwargs):
        assert len(solves) < 6, 'refuse a seventh OLS solve'
        record('ols-input', ordinal=len(solves), args=args, kwargs=kwargs)
        result = originals[2](*args, **kwargs)
        solves.append(True)
        record('ols-output', ordinal=len(solves), data=result)
        return result

    def covariance(values, shrinkage):
        assert len(covariance_calls) < 4, 'refuse a fifth covariance fit'
        record('covariance-input', ordinal=len(covariance_calls), values=values, shrinkage=shrinkage)
        result = originals[3](values, shrinkage)
        covariance_calls.append(result)
        record('covariance-output', ordinal=len(covariance_calls), data=result)
        return result

    monkeypatch.setattr(research, 'fit_research', fit)
    monkeypatch.setattr(research, 'replication', replication)
    monkeypatch.setattr(np.linalg, 'lstsq', solve)
    monkeypatch.setattr(models, 'covariance', covariance)
    for case in specifications():
        owner = QuantBTDiagnostics(InMemoryEvidenceSource((*case['prefix'], *case['full'], case['late'])))
        cutoff_plan = APFPlan(CUTOFF * DAY, 'USD', 'USD', 'UTC_24x7', DAY, min_overlap=16)
        evaluation_plan = replace(cutoff_plan, asof_ns=END * DAY)
        catalog = owner.catalog(asof_ns=CUTOFF * DAY)
        keys = tuple(m.key for m in catalog.manifests)
        registry = Record.of(dict(schema='synthetic.cau15.fixed_registry.v1',
            cutoff_ns=CUTOFF * DAY, catalog_id=catalog.identity,
            keys=[asdict(k) for k in keys], selection='ALL_ELIGIBLE_PREFIX_RUNS_NO_OUTCOME_RANKING'))
        record('registry', case=case['name'], data=registry.data, identity=registry.identity,
               catalog=[m.record.data for m in catalog.manifests])
        assert {k.run_id for k in keys} == set(NAMES) and len(keys) == 3
        with pytest.raises(EvidenceError, match='absent or unavailable'):
            catalog.snapshot((case['late'].manifest.key,))
        training = owner.prepare_returns(runs=keys, plan=cutoff_plan)
        later_catalog = owner.catalog(asof_ns=END * DAY)
        evaluation_keys = tuple(next(m.key for m in later_catalog.manifests
            if m.key.run_id == key.run_id and m.key.revision == 'full') for key in keys)
        record('analysis-input', case=case['name'], registry=registry.data,
               training=training.to_dict(), training_identity=training.identity,
               evaluation_keys=tuple(asdict(k) for k in evaluation_keys),
               source_bundles=[b.record.data for b in (*case['prefix'], *case['full'], case['late'])],
               later_catalog=[m.record.data for m in later_catalog.manifests],
               recipe=asdict(case['recipe']), recipe_id=case['recipe'].identity,
               plan=asdict(evaluation_plan), work=dict(owner.work))
        result = owner.apf(runs=evaluation_keys, plan=evaluation_plan,
            analysis_recipe=case['recipe'], candidate=evaluation_keys[-1], training=training)
        payload = dict(case=case['name'], data=result.to_dict(), json=result.to_json(),
            public_json=result.to_json(public=True), markdown=result.markdown(), identity=result.identity,
            registry=registry.data, registry_identity=registry.identity, training=training.to_dict(),
            training_identity=training.identity, work=dict(owner.work))
        record('analysis-output', **payload)
        results.append(payload)
    base, future = results
    assert base['registry'] == future['registry'] and base['registry_identity'] == future['registry_identity']
    assert base['training'] == future['training'] and base['training_identity'] == future['training_identity']
    assert base['identity'] != future['identity']
    a, b = (row['data']['analysis']['allocator'] for row in results)
    assert a['fit'] == b['fit']
    assert a['same_allocator_without_candidate']['fit'] == b['same_allocator_without_candidate']['fit']
    assert a['evaluation'] != b['evaluation']
    for row in results:
        data = row['data']; analysis = data['analysis']; fitted = analysis['allocator']['fit']
        assert json.loads(row['json']) == data
        assert data['plan']['asof_ns'] == END * DAY
        assert analysis['contribution'] == dict(status='NOT_REQUESTED', surface=[])
        assert analysis['allocator']['status'] == 'FROZEN_TRAIN_ONLY_RESEARCH_NOT_DEPLOYABLE'
        assert fitted['fit_available_at_ns'] == fitted['interval'][1] == CUTOFF * DAY
        assert fitted['snapshot_id'] == row['training']['snapshot_id']
        assert fitted['train_run_keys'] == row['registry']['keys']
        assert {key['run_id'] for key in fitted['run_keys']} == set(NAMES)
        assert fitted['recipe_id'] == analysis['recipe_id']
        assert fitted['selection'] == 'NO_EVALUATION_OUTCOMES_CONSUMED'
        assert row['work']['financial_replays'] == 0 and row['work']['normalizations'] == 6
    assert len(fit_calls) == len(covariance_calls) == 4 and len(replications) == 2 and len(solves) == 6
    # Independent training algebra, not the production alignment helper.
    values = np.column_stack(specifications()[0]['raw_returns'])[:CUTOFF]
    sample = np.cov(values, rowvar=False, ddof=1)
    expected = .75 * sample + .25 * np.diag(np.diag(sample))
    np.testing.assert_allclose(a['fit']['covariance']['matrix'], expected, rtol=2e-13, atol=1e-18)
    inverse = 1 / np.std(values, axis=0, ddof=1)
    np.testing.assert_allclose(a['fit']['weights']['weights'], inverse / inverse.sum(), rtol=2e-13, atol=1e-15)
    record('joint-proof', registry=base['registry'], fit=a['fit'], counterpart_fit=b['fit'],
        fit_calls=4, covariance_calls=4, replication_procedures=2, ols_solves=6, normalizations=12,
        financial_replays=0, scope='FIXED_CALLER_REGISTRY_RESEARCH_WEIGHTS_NOT_LIVE_ALLOCATION_OR_EDGE')
    return results


def test_joint_catalog_prefix_fit_and_future_pool_invariance(monkeypatch):
    exercise(monkeypatch)
