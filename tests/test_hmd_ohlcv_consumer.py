"""HMD input authority and clock controls with synthetic bars only."""

from hashlib import sha256
import json
import sys
from types import ModuleType, SimpleNamespace

import pandas as pd
import pytest

from quantbt.benchmarks import _hmd_ohlcv as hmd
from quantbt.benchmarks.gamma_scalping_backtestsample import load_underlying_prices_for_chain


START = "2024-01-01T00:00:00Z"


def bars(times, symbol):
    return pd.DataFrame({
        "time": pd.to_datetime(times), "symbol": symbol,
        "open": 100., "high": 105., "low": 95., "close": 102., "volume": 2.,
    })


def minute_bars(start, count, symbol):
    return bars(pd.date_range(start, periods=count, freq="min"), symbol)


@pytest.fixture
def sdk(monkeypatch, tmp_path):
    manifest = tmp_path / "release_manifest.json"
    manifest.write_text(json.dumps({"status": "pass", "created_at": START}))
    monkeypatch.setenv("HISTORICAL_MARKET_DATA_ROOT", str(tmp_path))
    monkeypatch.setattr(hmd, "version", lambda _: "0.1.0rc13")
    primus = ModuleType("primus")
    primus.__path__ = []
    readers = ModuleType("primus.historical_market_data")
    primus.historical_market_data = readers
    fixture = SimpleNamespace(calls=[], frames={}, replace_manifest=False, manifest=manifest)

    class Reader:
        DATASET_ID = "okx_ohlcv_1m_v1"
        RELEASE_DATASET_ID = "binance_perpetual_spot_quarterly"

        def __init__(self, name):
            self.name = name

        def load(self, **kwargs):
            fixture.calls.append((self.name, kwargs))
            if fixture.replace_manifest:
                manifest.write_text(json.dumps({"status": "pass", "created_at": "2024-01-02"}))
            frame = fixture.frames[self.name].copy()
            if self.name.startswith("CryptoBinance") and not frame.empty:
                start, end = map(pd.Timestamp, (kwargs["start_date"], kwargs["end_date"]))
                frame = frame.loc[frame["time"].between(start, end)]
            return frame

        load_resampled = load

    for name in hmd._READERS.values():
        setattr(readers, name, lambda name=name: Reader(name))

    def accepted(value):
        if value["status"] != "pass":
            raise ValueError("release manifest is ineligible")
        return value

    monkeypatch.setitem(sys.modules, "primus", primus)
    monkeypatch.setitem(sys.modules, readers.__name__, readers)
    monkeypatch.setitem(sys.modules, "storage_manifest", SimpleNamespace(
        release_manifest_path=lambda root: manifest,
        validate_accepted_release_manifest=accepted,
    ))
    return fixture


def test_okx_minute_bounds_and_manifest_custody(sdk):
    sdk.frames["CryptoOKX1m"] = bars(["2024-01-01 00:01", "2024-01-01 00:00"], "ETH-USDT-SWAP")
    sdk.frames["CryptoOKX1m"].attrs["snapshot_id"] = "published-snapshot"
    frame = hmd.load_hmd_ohlcv("okx", "perpetual", "ETH-USDT-SWAP", start=START, end="2024-01-01T00:02Z")
    assert frame.index.equals(pd.date_range(START, periods=2, freq="min", name="datetime"))
    assert frame.attrs["hmd"]["snapshot_id"] == "published-snapshot"
    assert frame.attrs["hmd"]["manifest_sha256"] == sha256(sdk.manifest.read_bytes()).hexdigest()
    assert sdk.calls == [("CryptoOKX1m", {
        "symbols": "ETH-USDT-SWAP", "start_date": "2024-01-01 00:00:00",
        "end_date": "2024-01-01 00:01:59.999000", "check_val": True, "columns": ("time", "symbol", *hmd.OHLCV),
    })]


@pytest.mark.parametrize("state, message", (
    ("bad-manifest", "ineligible"), ("manifest-drift", "manifest changed"),
    ("foreign-symbol", "mismatched symbol"), ("missing-symbol", "mismatched symbol"),
    ("duplicate", "mismatched symbol"),
    ("out-of-range", "mismatched symbol"), ("partial", "incomplete OKX bar"),
))
def test_refuse_invalid_authority_or_bars(sdk, state, message):
    frame = bars(["2024-01-01 00:00", "2024-01-01 00:01"], "ETH-USDT-SWAP")
    timeframe, end = "1min", "2024-01-01T00:02Z"
    if state == "bad-manifest":
        sdk.manifest.write_text(json.dumps({"status": "fail"}))
    elif state == "manifest-drift":
        sdk.replace_manifest = True
    elif state == "foreign-symbol":
        frame.loc[1, "symbol"] = "BTC-USDT-SWAP"
    elif state == "missing-symbol":
        frame["symbol"] = frame["symbol"].astype("string")
        frame.loc[1, "symbol"] = pd.NA
    elif state == "duplicate":
        frame.loc[1, "time"] = frame.loc[0, "time"]
    elif state == "out-of-range":
        frame.loc[1, "time"] = pd.Timestamp(end).tz_localize(None)
    else:
        timeframe, end = "1h", "2024-01-01T01:00Z"
        frame["observed_bars"] = 59
    sdk.frames["CryptoOKX1m"] = frame
    with pytest.raises((ValueError, RuntimeError), match=message):
        hmd.load_hmd_ohlcv("okx", "perpetual", "ETH-USDT-SWAP", start=START, end=end, timeframe=timeframe)
    if state == "bad-manifest":
        assert sdk.calls == []


@pytest.mark.parametrize("market,reader", (("spot", "CryptoBinanceSpot1m"), ("perpetual", "CryptoBinance1m")))
@pytest.mark.parametrize("missing_minute", (17, 59))
def test_binance_rejects_an_incomplete_hour(sdk, market, reader, missing_minute):
    sdk.frames[reader] = minute_bars("2024-01-01", 60, "BTCUSDT").drop(missing_minute)
    with pytest.raises(ValueError, match="incomplete Binance bar.*59 of 60 minutes"):
        hmd.load_hmd_ohlcv("binance", market, "BTCUSDT", start=START, end="2024-01-01T01:00Z", timeframe="1h")


def test_binance_duplicate_minute_cannot_satisfy_coverage(sdk):
    frame = minute_bars("2024-01-01", 60, "BTCUSDT")
    frame.loc[59, "time"] = frame.loc[17, "time"]
    sdk.frames["CryptoBinance1m"] = frame
    with pytest.raises(ValueError, match="mismatched symbol or UTC bar calendar"):
        hmd.load_hmd_ohlcv("binance", "perpetual", "BTCUSDT", start=START, end="2024-01-01T01:00Z", timeframe="1h")


def test_complete_binance_bar_can_span_monthly_reads(sdk):
    boundary = pd.Timestamp("2024-04-01")
    width = pd.Timedelta(minutes=7)
    start = boundary.floor(width)
    assert start < boundary < start + width
    minutes = minute_bars(start, 14, "BTCUSDT")
    for field in ("open", "high", "low", "close"):
        minutes[field] = range(100, 114)
    sdk.frames["CryptoBinance1m"] = minutes.iloc[::-1]
    result = hmd.load_hmd_ohlcv("binance", "perpetual", "BTCUSDT", start=start, end=start + 2 * width, timeframe="7min")
    expected_clock = pd.date_range(start, periods=2, freq=width, tz="UTC", name="datetime")
    assert result.index.equals(expected_clock)
    assert result.loc[:, list(hmd.OHLCV)].values.tolist() == [
        [100., 106., 100., 106., 14.], [107., 113., 107., 113., 14.]
    ]
    assert sdk.calls[0][1]["end_date"] == "2024-03-31 23:59:59.999000"
    assert sdk.calls[1][1]["start_date"] == "2024-04-01 00:00:00"


@pytest.mark.parametrize("market", ("perpetual", "spot"))
def test_binance_refuses_a_quarterly_symbol_before_reader_access(sdk, market):
    with pytest.raises(ValueError, match=f"quarterly symbol.*{market} HMD route"):
        hmd.load_hmd_ohlcv("binance", market, "BTCUSDT_240329", start=START, end="2024-01-01T01:00Z")
    assert sdk.calls == []


def test_gamma_uses_the_last_completed_hedge_bar(sdk):
    frame = minute_bars("2023-12-31 23:00", 120, "BTCUSDT")
    frame.loc[:59, "close"] = 100.
    frame.loc[60:, "close"] = 105.
    sdk.frames["CryptoBinanceSpot1m"] = frame
    ticks = pd.to_datetime(["2024-01-01T00:15Z", "2024-01-01T01:00Z"]).as_unit("ns").asi8
    chain = pd.DataFrame({"timestamp_ns": ticks, "index_price": [99., 103.]})
    prices, source = load_underlying_prices_for_chain(chain, source="spot", timeframe="1h")
    assert source == "binance_spot_1m"
    assert prices.reindex(ticks, method="ffill").tolist() == [100., 105.]
    assert prices.attrs["hmd"]["price_available_at"] == "bar_close_utc"
    assert sdk.calls[0][1]["columns"] == ("time", "symbol", *hmd.OHLCV)
    sdk.frames["CryptoBinanceSpot1m"] = frame.iloc[:-1]
    with pytest.raises(ValueError, match="incomplete Binance bar"):
        load_underlying_prices_for_chain(chain, source="spot", timeframe="1h")
    sdk.frames["CryptoBinanceSpot1m"] = frame.iloc[60:]
    prices, source = load_underlying_prices_for_chain(chain, source="spot", timeframe="1h")
    assert source == "option_chain_index_price_fallback:no_initial_hmd_price"
    assert prices.tolist() == [99., 103.]
    sdk.manifest.write_text(json.dumps({"status": "fail"}))
    with pytest.raises(ValueError, match="ineligible"):
        load_underlying_prices_for_chain(chain, source="spot", timeframe="1h")


@pytest.mark.parametrize("source,reader", (("spot", "CryptoBinanceSpot1m"), ("perp", "CryptoBinance1m")))
def test_gamma_rejects_missing_hedge_hour_after_first_price(sdk, source, reader):
    from quantbt import GammaScalpingConfig, OptionHedgeConfig, QuantBTEndpoint, build_gamma_scalping_strategy_run
    from tests.options.test_strategy_adapter_contract import _gamma_chain_and_registry

    chain, registry = _gamma_chain_and_registry()
    snapshots = pd.date_range("2026-01-01T01:00Z", periods=3, freq="h")
    timestamp_map = dict(zip(sorted(chain["timestamp_ns"].unique()), snapshots.as_unit("ns").asi8))
    chain["timestamp_ns"] = chain["timestamp_ns"].map(timestamp_map)
    chain = chain.sort_values(["timestamp_ns", "instrument_id"])
    minute_frame = minute_bars("2026-01-01T00:00", 180, "BTCUSDT")
    for field in ("open", "high", "low", "close"):
        minute_frame[field] = [100_000.] * 60 + [120_000.] * 60 + [110_000.] * 60

    sdk.frames[reader] = minute_frame
    underlying, _ = load_underlying_prices_for_chain(chain, source=source, timeframe="1h")
    run = build_gamma_scalping_strategy_run(
        chain, registry, GammaScalpingConfig(hedge_policy=OptionHedgeConfig(policy="fixed_threshold", threshold=.01)),
    )
    endpoint = QuantBTEndpoint.options(
        initial_capital=100_000., reporting_currency="USD", initial_balances={"USD": 100_000.}, fee_rate=0.,
    )
    result = endpoint.backtest(
        chain=chain, instruments=registry, strategy_run=run, underlying=underlying,
        net_option_delta=pd.Series([.1, .2, 0.], index=snapshots),
    )
    assert result.hedge_report["underlying_price"].tolist() == [100_000., 120_000., 110_000.]
    assert result.equity.iloc[-1] == pytest.approx(100_080.)

    sdk.frames[reader] = minute_frame.drop(index=range(60, 120))
    with pytest.raises(ValueError, match=r"missing the completed hedge bar at 2026-01-01T02:00:00\+00:00"):
        load_underlying_prices_for_chain(chain, source=source, timeframe="1h")


def test_qms_registrations_bind_both_historical_symbols(sdk, monkeypatch, tmp_path):
    from tools import qms_e04_study, qms_e05_source_guard, qms_real_review

    sdk.frames["CryptoBinance1m"] = minute_bars("2020-01-01", 120, "ETHUSDT")
    sdk.frames["CryptoBinance1m"]["volume"] = 0.
    sdk.frames["CryptoBinance1m"].loc[0, "volume"] = 100.00000000000001
    original = tmp_path / "eth-registration"
    notebook = tmp_path / "fixture.ipynb"
    notebook.write_text("synthetic input")
    monkeypatch.setattr(qms_real_review, "PRIVATE_ROOT", tmp_path)
    monkeypatch.setattr(qms_e04_study, "PRIVATE_ROOT", original)
    monkeypatch.setattr(qms_real_review, "extract_alpha", lambda _: ("def strategy(): pass\n", {}))
    monkeypatch.setattr(qms_e05_source_guard, "verify", lambda: {"schema": "synthetic_source_control"})
    qms_real_review.prepare(original, notebook=notebook)
    original_registration = (original / "registration.json").read_bytes()
    assert json.loads(original_registration)["market_source"]["symbol"] == "ETHUSDT"
    with pytest.raises(FileExistsError):
        qms_real_review.prepare(original, notebook=notebook)
    sdk.frames["CryptoBinance1m"] = minute_bars("2020-01-01", 120, "BTCUSDT")
    sdk.frames["CryptoBinance1m"]["volume"] = 0.
    sdk.frames["CryptoBinance1m"].loc[0, "volume"] = 100.00000000000001
    paired = qms_e04_study.register(tmp_path / "btc-registration")
    assert (original / "registration.json").read_bytes() == original_registration
    assert {symbol: source["symbol"] for symbol, source in paired["market_source"].items()} == {
        "ETHUSDT": "ETHUSDT", "BTCUSDT": "BTCUSDT",
    }
    assert paired["input_registration_sha256"] == sha256(original_registration).hexdigest()
    btc_path = tmp_path / "btc-registration" / "btc.csv.gz"
    restored = qms_real_review.read_market_file(btc_path, paired["market_source"]["BTCUSDT"])
    assert qms_real_review.validate_market(restored) == paired["market"]["BTCUSDT"]
    historical = qms_real_review.read_market_file(btc_path, None)
    assert historical["volume"].iloc[0] == 100.
    assert {request["symbols"] for _, request in sdk.calls} == {"ETHUSDT", "BTCUSDT"}


def test_real_demo_routes_okx_and_the_registered_binance_control(monkeypatch):
    from tests import test_real, test_real_endpoints

    observed = []

    def source(venue, market, symbol, **bounds):
        observed.append((venue, market, symbol, bounds))
        times = pd.date_range(START, periods=140, freq="h")
        return bars(times, symbol).set_index("time")

    monkeypatch.setattr(hmd, "load_hmd_ohlcv", source)
    monkeypatch.setattr(test_real, "backtest_scalping_forex", lambda frame, params: frame)
    test_real.load_real_signals(venue="okx", start=START, end="2024-01-08")
    test_real_endpoints.load_real_df(start=START, end="2024-01-08")
    assert [row[:3] for row in observed] == [
        ("okx", "perpetual", "ETH-USDT-SWAP"), ("binance", "perpetual", "ETHUSDT"),
    ]
