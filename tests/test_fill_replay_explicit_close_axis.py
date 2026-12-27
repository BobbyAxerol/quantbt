"""The supplied close axis fixes label convention without moving event rows."""
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.market_tape import prepare_market_tape


OPEN = pd.to_datetime(["2026-01-01T00:00Z", "2026-01-01T00:01Z", "2026-01-01T00:04Z"])
CLOSE = OPEN + pd.Timedelta(minutes=1)


def market(index):
    prices = [100., 100., 101.]
    return pd.DataFrame(dict(open=prices, high=prices, low=prices, close=prices), index=index)


def endpoint(semantics, *, report_level="audit"):
    return QuantBTEndpoint.fill_replay(accounting_backend="rust_v2", bar_timestamp_semantics=semantics,
                                      initial_capital=1000., leverage=5., report_level=report_level)


def replay(owner, data, *, datetime_index=None):
    return owner.backtest(
        data=data, symbols=["X"], datetime_index=datetime_index,
        fill_replay=pd.DataFrame(dict(bar_index=[1, 2], sequence=[1, 3], event_id=[9, 10],
                                      signed_qty=[2., -1.], price=[100., 101.], fee=[.4, .2])),
        funding_replay=pd.DataFrame(dict(bar_index=[2], sequence=[2], event_id=[11], rate=[.01])),
    )


@pytest.mark.parametrize("prepared", [False, True])
@pytest.mark.parametrize("report_level", ["audit", "minimal"])
def test_open_labeled_replay_accepts_only_an_explicit_paired_close_axis(prepared, report_level):
    pytest.importorskip("_quantbt_native")
    opened = market(OPEN)
    if prepared:
        opened = prepare_market_tape(data=opened, symbols=["X"], use_funding=False,
                                     bar_timestamp_semantics="open")
    actual = replay(endpoint("open", report_level=report_level), opened, datetime_index=CLOSE)
    canonical = replay(endpoint("close", report_level=report_level), market(CLOSE))
    pd.testing.assert_series_equal(actual.equity, canonical.equity)
    pd.testing.assert_frame_equal(actual.positions, canonical.positions)
    pd.testing.assert_series_equal(actual.fees, canonical.fees)
    pd.testing.assert_series_equal(actual.funding, canonical.funding)
    assert actual.equity.index.equals(CLOSE)
    assert actual.equity.tolist() == pytest.approx([1000., 999.6, 1000.39])
    assert actual.positions["Position_X"].tolist() == [0., 2., 1.]
    assert actual.funding.tolist() == [0., 0., 1.01]
    for key in ("data_signature", "account_fingerprint", "trace_fingerprint"):
        assert actual.metadata[key] == canonical.metadata[key]
    assert actual.metadata["fill_replay_clock_normalization_v1"]["source_bar_timestamp_semantics"] == "open"
    assert actual.metadata["causality_certified"] is False


@pytest.mark.parametrize(("axis", "reason"), [
    (CLOSE[:-1], "one close per source open"),
    (CLOSE.tz_localize(None), "timezone-naive"),
    (OPEN, "overlap or do not have positive duration"),
    (pd.DatetimeIndex([CLOSE[0]+pd.Timedelta(seconds=1), *CLOSE[1:]]), "overlap"),
    (pd.DatetimeIndex([*CLOSE[:2], CLOSE[1]]), "duplicate"),
])
def test_open_labeled_replay_rejects_unproven_intervals_before_running(axis, reason):
    owner = endpoint("open")
    with pytest.raises(ValueError, match=reason):
        replay(owner, market(OPEN), datetime_index=axis)
    assert owner.engine is None and owner.result is None


def test_open_labeled_replay_without_an_explicit_close_axis_keeps_its_refusal():
    owner = endpoint("open")
    with pytest.raises(NotImplementedError, match="explicit close datetime_index"):
        replay(owner, market(OPEN))
    assert owner.engine is None and owner.result is None


def test_open_prepared_candle_funding_cannot_shadow_the_replay_funding_tape():
    owner = endpoint("open")
    source = prepare_market_tape(
        data=market(OPEN), symbols=["X"], bar_timestamp_semantics="open",
        funding_event_timestamps=OPEN[1:2], funding_event_rates=[.002],
    )
    with pytest.raises(ValueError, match="funding_replay"):
        replay(owner, source, datetime_index=CLOSE)
    assert owner.engine is None
