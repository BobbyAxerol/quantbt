"""Cold account projection; no engine, data download or empirical claims."""
from copy import deepcopy
from dataclasses import replace

import pytest

from tools.q121_runtime import joint166_apf_inputs as module
from quantbt.diagnostics.apf.service import QuantBTDiagnostics
from quantbt.diagnostics.apf.sources import InMemoryEvidenceSource


def daily():
    return dict(schema="quantbt.joint166.actual_daily_nav.v1", numeraire="USDT", calendar="UTC",
        opening_at=module.OPENING, closing_at=module.CLOSING, opening_valid=True, opening_nav=20_000.,
        external_flow_count=0, periods=[dict(period_start=module.OPENING+i*module.DAY,
            period_end=module.OPENING+(i+1)*module.DAY, valid=True, nav=20_000.) for i in range(730)])


def setup():
    known = module.CLOSING+100
    bundles = tuple(module.bundle(n, daily(), known_at=known, code_digest="a"*64,
        parameter_digest=f"{i+1:064x}", flow_attestation="f"*64, receipt_digest="b"*64)
        for i, n in enumerate(module.CASES))
    bindings = {n:dict(request_sha256=f"{i+1:064x}", artifact_ref="synthetic:"+n)
                for i, n in enumerate(module.CASES)}
    options = module.comparison_options(bundles, known_at=known, bindings=bindings,
        common=dict(opening="c"*64, market="d"*64, coordinator="e"*64))
    return bundles, options


def test_exact_opening_plus_grid_and_detached_ownership():
    source = daily()
    rows = module.daily_rows(source)
    assert len(rows) == 731 and rows[0]["time_ns"] == module.OPENING
    assert rows[-1]["time_ns"] == module.CLOSING
    rows[-1]["equity"] = 0
    assert source["periods"][-1]["nav"] == 20_000


@pytest.mark.parametrize("field,value", (("external_flow_count", 1), ("opening_nav", 40_000),
    ("numeraire", "USD"), ("opening_valid", False), ("closing_at", module.CLOSING+1)))
def test_wrong_capital_flow_currency_or_boundary_rejects(field, value):
    source = daily(); source[field] = value
    with pytest.raises(ValueError, match="account contract"):
        module.daily_rows(source)


@pytest.mark.parametrize("change", ("missing", "duplicate", "overlap", "nonfinite", "false-value", "mask-type"))
def test_calendar_and_invalidity_are_never_filled(change):
    source = daily(); row = source["periods"][10]
    if change == "missing": source["periods"].pop(10)
    elif change == "duplicate": row["period_end"] = source["periods"][9]["period_end"]
    elif change == "overlap": row["period_start"] -= 1
    elif change == "nonfinite": row["nav"] = float("nan")
    elif change == "false-value": row["valid"] = False
    else: row["valid"] = 1
    with pytest.raises(ValueError): module.daily_rows(source)


def test_unavailable_remains_null_without_row_deletion():
    source = daily(); source["periods"][10].update(valid=False, nav=None)
    rows = module.daily_rows(source)
    assert len(rows) == 731 and rows[11]["equity"] is None and rows[11]["status"] == "UNVALUED"


def test_frozen_protocol_and_retrospective_availability():
    bundles, options = setup()
    assert options["recipe"].draws == 16384 and options["recipe"].block_size == 8
    assert options["recipe"].seed == 731 and options["recipe"].confidence == .95
    assert options["mandate"].materiality == .00005
    assert options["mandate"].dd_noninferiority == .02 and options["mandate"].es_noninferiority == .002
    assert all(b.manifest.record.data["clock"]["available_at_ns"] == module.CLOSING+100 for b in bundles)
    assert options["replay_plan"].resolve("Preplace10") == "Pnew10"


def test_canonical_comparison_no_finance_or_constant_sharpe_invention():
    bundles, options = setup()
    options["recipe"] = replace(options["recipe"], draws=2)
    service = QuantBTDiagnostics(InMemoryEvidenceSource(bundles))
    result = service.compare_joint_replays(**options)
    data = result.record.data["joint_replay"]
    assert data["status"] == "SUPPLIED_JOINT_PATH_COMPARISON" and data["family_size"] == 9
    assert not data["execution_verified"] and not service.work["financial_replays"]
    assert all(row["verdict"]["status"] == "INCONCLUSIVE" for row in data["contrasts"])
    assert data["summaries"]["P0"]["metrics"]["period.sharpe"]["value"] is None
    periods = module.calendar_metrics(result)["P0"]
    assert periods["whole"]["observations"] == 730
    assert periods["2022"]["observations"] == periods["2023"]["observations"] == 365
    assert periods["2022-Q1"]["observations"] == 90
    assert periods["2023-02"]["observations"] == 28


def test_bundle_invalidity_blocks_whole_calendar_not_just_bad_day():
    bundles, options = setup()
    daily_bad = daily(); daily_bad["periods"][400].update(valid=False, nav=None)
    bad = module.bundle("Pnew5", daily_bad, known_at=module.CLOSING+100, code_digest="a"*64,
        parameter_digest=f"{3:064x}", flow_attestation="f"*64, receipt_digest="b"*64)
    bundles = (*bundles[:2], bad, *bundles[3:])
    old = options["replays"][2]
    options["replays"] = (*options["replays"][:2], replace(old, manifest_digest=module.digest(bad.manifest.record.data)),
                          *options["replays"][3:])
    options["recipe"] = replace(options["recipe"], draws=2)
    result = QuantBTDiagnostics(InMemoryEvidenceSource(bundles)).compare_joint_replays(**options)
    data = result.record.data["joint_replay"]
    assert data["status"] == "BLOCKED" and data["contrasts"] == []
    calendar = module.calendar_metrics(result)["Pnew5"]
    assert not calendar["2023"]["complete"]
    assert calendar["2023"]["reduction"]["status"] == "UNAVAILABLE"
    assert calendar["whole"]["reduction"]["metrics"] == {}


def test_unknown_or_historical_archive_time_rejects():
    with pytest.raises(ValueError, match="archive availability"):
        module.bundle("P0", daily(), known_at=module.OPENING, code_digest="a"*64,
            parameter_digest="b"*64, flow_attestation="c"*64, receipt_digest="d"*64)
