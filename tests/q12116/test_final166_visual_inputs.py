"""Finite page census and immutable actual-record projections, no Figures."""
import json

import pandas as pd
import pytest

from quantbt.core.results import BacktestResultV2,OptionBacktestResult
from tools.q121_runtime import final166_visual_inputs as inputs


def source(role):
    index = pd.date_range("2025-01-01",periods=3,freq="h",tz="UTC")
    cls = OptionBacktestResult if role == "options" else BacktestResultV2
    value = cls(equity=pd.Series([100.,101.,99.],index=index),returns=pd.Series([0.,.01,-2/101],index=index),
        positions=pd.DataFrame({"Position_X":[0.,1.,0.]},index=index),closes=pd.DataFrame({"Close_X":[1.,1.,1.]},index=index),
        symbols=["X"],initial_capital=100.)
    return dict(result=value,preset=role,manifest_sha256="1"*64,scope="HAND_BUILT_NOT_ACTUAL")


def test_full_frozen_eight_request_census_preserves_views_and_dimensions():
    sources = {role:source(role) for role in inputs.ROLES}
    value = inputs.plan(sources)
    assert value["logical_requests"] == 8 and value["financial_invocations"] == 0
    assert value["figure_instances"] == sum(j["pages"] for j in value["jobs"])
    assert value["expected_export_files"] == 2*value["figure_instances"]+8
    assert set((j["role"],j["theme"],j["width"],j["height"]) for j in value["jobs"]) == {
        (r,t,w,h) for r in inputs.ROLES for t in ("light","dark") for w,h in ((1440,1000),(720,1100))}
    assert json.loads(json.dumps(value)) == value
    assert [name for batch in value["batches"] for name in batch] == [j["id"] for j in value["jobs"]]
    for batch in value["batches"]:
        assert sum(next(j["pages"] for j in value["jobs"] if j["id"] == name) for name in batch) <= 32
    assert list(sources["intrabar"]["result"].equity) == [100.,101.,99.]


@pytest.mark.parametrize("fault",("missing","extra"))
def test_exact_two_result_roster_required(fault):
    sources = {role:source(role) for role in inputs.ROLES}
    if fault == "missing": sources.pop("options")
    else: sources["fake-reactive"] = source("intrabar")
    with pytest.raises(ValueError,match="exact two"): inputs.plan(sources)


def test_no_pages_can_be_dropped_to_fit_per_request_budget(monkeypatch):
    from quantbt.viz import domain_layout
    monkeypatch.setattr(domain_layout,"plan_pages",lambda *a:[None]*33)
    with pytest.raises(ValueError,match="exceeds32"): inputs.plan({r:source(r) for r in inputs.ROLES})


def test_two_actual_packet_identities_are_literal_and_distinct():
    assert set(inputs.HASHES) == set(inputs.ROLES) and len(set(inputs.HASHES.values())) == 2
    assert all(len(h) == 64 for h in inputs.HASHES.values())


def test_known_pdf_arguments_still_bounded_to_existing_export(tmp_path):
    from tools.q121_runtime.domains166_render import pdf_argv
    from tools.q121_runtime.visual166_runtime import PDFINFO
    path = tmp_path/"plot.pdf"; path.write_bytes(b"%PDF fixture")
    good = [str(PDFINFO),"-box","-f","1","-l","32",str(path)]
    assert pdf_argv(good,tmp_path)
    good[5] = "33"
    assert not pdf_argv(good,tmp_path)
