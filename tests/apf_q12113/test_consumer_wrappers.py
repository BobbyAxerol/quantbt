"""Actual APF example/service/CLI parity; no simulation or private inputs."""
from contextlib import redirect_stdout
from copy import deepcopy
import importlib.util
import io
import json
from pathlib import Path

import pytest

from quantbt import QuantBTDiagnostics
from quantbt.diagnostics.apf import APFPlan, EvidenceBundle, InMemoryEvidenceSource, export_evidence
from quantbt.diagnostics.apf.__main__ import main as cli_main

ROOT = Path(__file__).resolve().parents[2]


def wrapper_module():
    spec = importlib.util.spec_from_file_location('_apf_consumer_example', ROOT / 'examples/apf_consumers.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize('case_id', ['deposit', 'plain', 'negative'])
def test_example_wrappers_and_cli_use_identical_canonical_result(tmp_path, case_id):
    fixture = json.loads((Path(__file__).parent / 'data/consumer_wrappers_v1.json').read_text())
    case = next(row for row in fixture['cases'] if row['id'] == case_id)
    original = deepcopy(case['evidence'])
    bundle = EvidenceBundle.from_frames(original['manifest'], **original['tables'])
    options = dict(fixture['plan'])
    options['allowed_roles'] = tuple(options['allowed_roles'])
    plan = APFPlan(**options)
    runs = (bundle.manifest.key,)
    archive = export_evidence(bundle, tmp_path / 'archive')
    wrappers = wrapper_module()

    service = QuantBTDiagnostics(InMemoryEvidenceSource((bundle,)))
    canonical = service.prepare_returns(runs=runs, plan=plan)
    notebook = wrappers.notebook_returns(bundles=(bundle,), runs=runs, plan=plan)
    portal = wrappers.portal_returns(roots=(archive,), runs=runs, plan=plan)
    assert notebook.identity == portal.identity == canonical.identity
    assert notebook.to_dict() == portal.to_dict() == canonical.to_dict()
    assert notebook.to_json(public=True) == portal.to_json(public=True) == canonical.to_json(public=True)

    plan_file = tmp_path / 'plan.json'
    plan_file.write_text(json.dumps(fixture['plan']), encoding='utf-8')
    output = io.StringIO()
    with redirect_stdout(output):
        code = cli_main(['--root', str(archive), '--plan', str(plan_file),
            '--run', json.dumps(original['manifest']['key'])])
    assert code == 0 and json.loads(output.getvalue()) == canonical.to_dict()
    assert service.work['financial_replays'] == 0
    assert original == case['evidence']

    panel = canonical.to_dict()['series'][0]['panel']
    expected = case['expected']
    assert panel['metrics']['total_return']['value'] == pytest.approx(expected['total_return'], rel=0, abs=1e-12)
    assert panel['metrics']['physical_funds_growth']['value'] == pytest.approx(
        expected['physical_funds_growth'], rel=0, abs=1e-12)
    if expected['log_return_unavailable']:
        assert panel['rows'][-1]['simple_net_return'] == -1.5
        assert panel['rows'][-1]['log_net_return'] is None
        assert panel['rows'][-1]['log_reason'] == 'NONPOSITIVE_GROSS_RETURN'
        assert panel['metrics']['cagr']['value'] is None
