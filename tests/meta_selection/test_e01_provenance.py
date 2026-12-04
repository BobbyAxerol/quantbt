"""E01-T01/T02: actual selection roles, including fixed and SBB selectors."""

from dataclasses import replace
from hashlib import sha256
import json

import pytest

from quantbt import QuantBTEndpoint
from tests.meta_selection.current_source_assertions import current_source_rejects_historical_certificate
from tests.metrics.source_guard import committed_blob
from tools import qms01_baseline as baseline
from tools.mode5_accepted_source_guard import MANIFEST as ACCEPTED_SOURCE_MANIFEST
from tools.qms_e01_source_guard import NAME, ROOT, without_e01_provenance, verify
from tools.qms_e02_source_guard import without_e02_adapter


@pytest.mark.parametrize("mode", ["mode_1_decay", "mode_2_sbb", "mode_3_flat_minima"])
@pytest.mark.parametrize("metric,uses_oos", [
    ("robust_decay", True), ("mean_oos_sharpe", True),
    ("mean_is_sharpe", False), ("is_plateau_robust", False),
])
def test_e01_t01_global_provenance_follows_actual_reranker(mode, metric, uses_oos):
    endpoint = baseline.endpoint(mode, "global")
    config = replace(endpoint.config.walkforward_config, candidate_selection_metric=metric)
    endpoint = QuantBTEndpoint(replace(endpoint.config, walkforward_config=config))
    result = endpoint.backtest(data=baseline.market(), param_ranges={"fast": (4, 8), "slow": (12, 20)})
    wf = result.metadata["walk_forward"]
    selected = wf["best_trial"]["selection_metadata"]
    assert selected["stage"] == "oos_candidate_selection"
    assert selected["selected_by"] == metric
    assert selected["oos_seen_by_optuna"] is False
    assert wf["oos_used_for_selection"] is uses_oos
    assert wf["chronological_validation_claim"] == "not_causal_multi_fold_global_calibration"


@pytest.mark.parametrize("mode", ["mode_1_decay", "mode_2_sbb", "mode_3_flat_minima"])
def test_e01_t01_fixed_params_diagnostics_are_not_selection(mode):
    result = baseline.endpoint(mode, "global").backtest(data=baseline.market(), params={"fast": 6, "slow": 16})
    wf = result.metadata["walk_forward"]
    assert wf["n_studies"] == 0
    assert wf["oos_used_for_selection"] is False
    assert wf["best_trial"]["params"] == {"fast": 6, "slow": 16}
    assert not wf["best_trial"].get("selection_metadata", {}).get("candidate_selection_complete", False)


def test_e01_t02_exact_reporting_allowance_rejects_other_source_changes():
    current_source_rejects_historical_certificate(verify)
    receipt = ROOT / "benchmarks/optimization/meta_selection/qms_e01_gate_receipt.json"
    guard = json.loads(receipt.read_bytes())["source_guard"]
    accepted = json.loads(ACCEPTED_SOURCE_MANIFEST.read_bytes())
    source = committed_blob(
        accepted["owner_disposition"]["commit"], NAME, accepted["sources"][NAME]["accepted_sha256"],
    )
    assert sha256(without_e02_adapter(source, NAME)).hexdigest() == guard["after_sha256"]
    assert sha256(without_e01_provenance(source, NAME)).hexdigest() == guard["before_sha256"]
    expression = b'"mean_oos_sharpe"}'
    assert source.count(expression) == 1
    for tampered in (
        source + b"\n# unrelated arithmetic\n",
        source.replace(expression, b'"mean_is_sharpe"}', 1),
    ):
        assert tampered != source
        with pytest.raises(AssertionError, match="unapproved E01"):
            without_e01_provenance(tampered, NAME)
