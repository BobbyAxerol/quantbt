"""CLI regression for declared endpoint priorities, with no financial replay."""
from dataclasses import asdict, replace
import json

import pytest

from quantbt.diagnostics.apf import APFEndpointWeights, export_evidence
from quantbt.diagnostics.apf.__main__ import main
from .test_registration import registration, request, run


@pytest.mark.parametrize("changed", [False, True], ids=["matching", "post-outcome-revision"])
def test_cli_uses_same_explicit_endpoint_choice_audit_as_api(tmp_path, capsys, changed):
    options, bundles = request()
    original = APFEndpointWeights(mean_return=.6, max_drawdown=.2, loss_es=.2)
    current = APFEndpointWeights(mean_return=.2, max_drawdown=.4, loss_es=.4) if changed else original
    frozen = registration(options, endpoint_weights=original,
        prior_result_identity="7" * 64, revision_reason="declared priority revision")
    expected = run(dict(options, research_registration=frozen, endpoint_weights=current), bundles)
    source = tmp_path / "evidence"
    source.mkdir()
    for number, value in enumerate(bundles):
        export_evidence(value, source / str(number))
    configs = dict(plan=asdict(options["plan"]), recipe=asdict(options["analysis_recipe"]),
                   registration=frozen.to_dict(), weights=current.to_dict())
    paths = {}
    for name, value in configs.items():
        paths[name] = tmp_path / (name + ".json")
        paths[name].write_text(json.dumps(value))
    args = ["--root", str(source), "--plan", str(paths["plan"]),
            "--analysis-recipe", str(paths["recipe"]),
            "--candidate", json.dumps(asdict(options["candidate"])),
            "--research-registration", str(paths["registration"]),
            "--endpoint-weights", str(paths["weights"])]
    for key in options["runs"]:
        args += ["--run", json.dumps(asdict(key))]
    assert main(args) == 0
    actual = json.loads(capsys.readouterr().out)
    assert actual == expected.to_dict()
    review = actual["analysis"]["research_registration"]
    assert review["status"] == ("EXPLORATORY_POST_OUTCOME_REVISION" if changed
                                 else "REGISTERED_CHOICES_MATCH_NOT_CONFIRMATORY")
    assert review["changed_components"] == (["endpoint_weights"] if changed else [])
    assert review["endpoint_weight_review"]["registered"] == original.to_dict()
    assert review["endpoint_weight_review"]["current"] == current.to_dict()
    assert review["endpoint_weight_review"]["applied_to_canonical_verdict"] is False
    assert review["automatic_approval"] is False
