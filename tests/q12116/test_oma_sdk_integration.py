"""Bound the existing public research and fixed-fact scopes with actual calls."""
from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends import financial_replay_adapter
from quantbt.contracts import bundle, minute_resolution
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.diagnostics.apf.sources import DirectoryEvidenceSource
from tests.accounting_q12104.test_oma_fixed_valuation import BASIS, MINUTE, audited, execute, marks_request
from tests.apf_q12113.test_sources import _bundle, _directory
from tests.q12115.test_wfo_contracts import PERIODS, _assert_complete_work, _bars, _run_study


def forbid_minute_preparation(monkeypatch):
    calls = []

    def unexpected(*args, **kwargs):
        calls.append("lower-bar preparation")
        pytest.fail("the declared coarse run reached lower-bar preparation")

    monkeypatch.setattr(bundle, "read_mini_bundle", unexpected)
    monkeypatch.setattr(bundle, "_confirmed_minute_bars", unexpected)
    monkeypatch.setattr(minute_resolution, "_confirmed_minute_bars", unexpected)
    monkeypatch.setattr(minute_resolution, "resolve_minute_data", unexpected)
    return calls


@pytest.mark.parametrize("mode,schedule", (
    ("mode_1_decay", "global"),
    ("mode_4_is_only_robust", "per_fold_causal"),
    ("mode_5_full_robust", "global"),
))
def test_coarse_public_wfo_does_not_prepare_minute_data(mode, schedule, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "bars_1m.json").write_text("evidence of a nearby file, not a qualified input")
    calls = forbid_minute_preparation(monkeypatch)
    run = _run_study(_bars(periods=PERIODS), mode=mode, schedule=schedule, native_policy="require")
    _assert_complete_work(run, native_policy="require")
    assert calls == []


def test_explicit_fixed_fact_grid_reads_prepared_observations_without_replay(monkeypatch):
    base = marks_request()
    clocks = (MINUTE, 2 * MINUTE, 3 * MINUTE)
    marks = tuple(
        CarryEvent(i, "mark", (0, 10 * MINUTE), i * MINUTE, i * MINUTE, 71, i, reference=str(price))
        for i, price in enumerate((120, 108, 90, 110), start=1)
    )
    request = audited(replace(
        base, as_of=4 * MINUTE, carry_bundle=CarryBundle(marks),
        marks=(replace(base.marks[0], value=100.),),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),), opening_positions=((0, 0, 1, 100., 0),),
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=clocks, capture_events=False),
    ))
    result = execute(request)

    def unexpected(*args, **kwargs):
        pytest.fail("fixed-fact reporting opened another financial execution")

    monkeypatch.setattr(financial_replay_adapter, "run_financial_replay", unexpected)
    fine = result.fixed_fact_valuation(request, sample_times_ns=clocks, reporting=BASIS)
    coarse = result.fixed_fact_valuation(request, sample_times_ns=(), reporting=BASIS)
    assert fine.status == coarse.status == "VALID"
    assert fine.resolution == coarse.resolution == "VALUATION_ONLY"
    assert fine.economic_nav == fine.unit_nav == (100., 120., 108., 90., 110.)
    assert coarse.economic_nav == (100., 110.)
    assert fine.drawdown_depth == fine.unit_drawdown_depth == pytest.approx(.25)
    assert coarse.drawdown_depth == 0.
    assert fine.execution_identity == coarse.execution_identity and fine.fingerprint != coarse.fingerprint
    assert result.native.posting_count == 0


def test_existing_archive_reader_preserves_identity_with_zero_engine_or_minute_calls(tmp_path, monkeypatch):
    original = _bundle()
    root = tmp_path / "archive"
    _directory(root, original)
    minute_calls = forbid_minute_preparation(monkeypatch)
    native_calls = []

    def unexpected(*args, **kwargs):
        native_calls.append("execution")
        pytest.fail("archive read reached the execution owner")

    monkeypatch.setattr(QuantBTEndpoint, "backtest", unexpected)
    monkeypatch.setattr(financial_replay_adapter, "run_financial_replay", unexpected)
    retained, = DirectoryEvidenceSource(root).catalog(20).snapshot((original.manifest.key,))
    assert retained.identity == original.identity
    assert minute_calls == native_calls == []
