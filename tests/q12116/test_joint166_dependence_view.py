"""Directional reference and retained activity controls on synthetic panels."""
from dataclasses import asdict

import numpy as np
import pytest

from quantbt.diagnostics.apf.contracts import RunKey
from quantbt.diagnostics.apf.recipes import APFRecipe
from quantbt.diagnostics.apf.results import APFResult
from quantbt.mode5.dossier.records import Record
from tools.q121_runtime import joint166_dependence_view as module


def setup(monkeypatch):
    n = 32
    keys = {name:RunKey("synthetic", "projection", name, "1") for name in ("cash", "new")}
    recipe = APFRecipe(0, n, "synthetic-only", min_pair=2, rolling_window=8, block_size=2, min_blocks=2, draws=2)
    result = APFResult(Record.of(dict(schema="quantbt.apf_result.v1",
        series=[dict(manifest=dict(key=asdict(k))) for k in keys.values()],
        joint_replay=dict(contrasts=[dict(name="insert", resolved_left="new", resolved_right="cash")]))))
    x = np.sin(np.arange(n))*.001
    values = np.column_stack((x, x*.5+np.cos(np.arange(n))*.0005))
    seen = []
    def aligned(result, requested, start, end):
        seen.append((tuple(k.run_id for k in requested), start, end))
        return dict(complete=True, intervals=[(i, i+1) for i in range(n)], values=values,
                    rows=[[dict(log_net_return=float(v)) for v in np.log1p(column)] for column in values.T])
    monkeypatch.setattr(module, "aligned", aligned)
    footprints = {name:dict(grid_footprint=[dict(time_ns=i+1, active=i % 2 == 0) for i in range(n)]) for name in keys}
    return result, footprints, recipe, seen


def test_baseline_is_reference_right_and_candidate_is_contrast_left(monkeypatch):
    result, footprints, recipe, seen = setup(monkeypatch)
    row = module.dependence_view(result, footprints, recipe)["insert"]
    assert seen == [(('cash', 'new'), 0, 32)]
    assert row["baseline"] == "cash" and row["candidate"] == "new"
    assert row["diagnostics"]["active_only"]["n"] == 16
    assert row["diagnostics"]["unconditional"]["pearson_log"]["status"] == "VALID"
    assert row["diagnostics"]["unconditional"]["mutual_information"]["value"] is None


@pytest.mark.parametrize("change", ("duplicate", "missing", "mask-type"))
def test_activity_is_not_intersected_or_filled(change):
    rows = [dict(time_ns=i, active=True) for i in range(4)]
    if change == "duplicate": rows.append(rows[0])
    elif change == "missing": rows.pop(1)
    else: rows[0]["active"] = 1
    with pytest.raises(ValueError): module.activity(rows, [0, 1, 2, 3])


def test_gapped_paired_panel_rejects_before_statistics(monkeypatch):
    result, footprints, recipe, _ = setup(monkeypatch)
    monkeypatch.setattr(module, "aligned", lambda *a:dict(complete=False))
    with pytest.raises(ValueError, match="complete canonical"):
        module.dependence_view(result, footprints, recipe)
