"""Cold-report extraction parity against the exact preflight-entry facade."""

import ast
from copy import deepcopy
import inspect
import io
import os
import pickle
from pathlib import Path
import subprocess
import sys
import tarfile
import types

import numpy as np
import pandas as pd
import pytest

from quantbt.backends import native_portfolio, portfolio_reports
from quantbt.core.schema import AccountConfig

from tests.metrics.source_guard import committed_blob


ROOT = Path(__file__).resolve().parents[1]
BASELINE = "7cdaadbc573435186ea7901162b9499973ec82b5"
EXTRACTION = "77af917f4184e4061a908c68557420223434e2db"
FACADE = "src/quantbt/backends/native_portfolio.py"
REPORTS = "src/quantbt/backends/portfolio_reports.py"
ORIGINAL_SHA256 = "38d52eb87474f82fea742cdc640617763409ce47515d723cefba7f69dc02353a"
REPORTS_SHA256 = "df7ef7c31d818129d7c560caabdb14455c107ab8ca52f8ea04ca9be626e65940"
MOVED = ("_build_symbol_pnl_report", "_build_exposure_report", "_build_rebalance_report", "_build_reconciliation_report")
PROFILES = ("full", "standard", "minimal")
CASES = ("opposite_legs", "liquidation", "quantity_constraints", "heterogeneous_leverage")
FIELDS = ("equity", "returns", "positions", "closes", "fees", "funding", "margin", "diagnostics", "metadata",
          "liquidated", "liquidation_bar", "symbols", "initial_capital", "leverage")


@pytest.mark.parametrize("name", MOVED)
def test_moved_reports_keep_original_body_arguments_and_static_binding(name):
    original = committed_blob(BASELINE, FACADE, ORIGINAL_SHA256)
    extracted = committed_blob(EXTRACTION, REPORTS, REPORTS_SHA256)
    before = next(node for cls in ast.parse(original).body if isinstance(cls, ast.ClassDef) and cls.name == "NativePortfolioBackend"
                  for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == name)
    before = deepcopy(before)
    before.decorator_list = []
    after = next(node for node in ast.parse(extracted).body if isinstance(node, ast.FunctionDef) and node.name == name)
    assert ast.dump(before) == ast.dump(after)
    assert isinstance(native_portfolio.NativePortfolioBackend.__dict__[name], staticmethod)
    assert getattr(native_portfolio.NativePortfolioBackend, name) is getattr(portfolio_reports, name)


@pytest.fixture(scope="module")
def historical(tmp_path_factory):
    snapshot = tmp_path_factory.mktemp("m512-archive")
    archive = subprocess.check_output(["git", "archive", EXTRACTION, "src/quantbt"], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        tree.extractall(snapshot, filter="data")
    source = committed_blob(BASELINE, FACADE, ORIGINAL_SHA256)
    original_path = snapshot / "original_facade.py"
    original_path.write_bytes(source)
    output = snapshot / "reports.pkl"
    launcher = (
        "import runpy, sys; "
        "sys.path[:0] = [sys.argv[1], sys.argv[2]]; "
        "ns = runpy.run_path(sys.argv[3]); "
        "ns['_historical_variants'](sys.argv[1], sys.argv[4], sys.argv[5])"
    )
    env = dict(os.environ, NUMBA_DISABLE_JIT="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    subprocess.run(
        [sys.executable, "-I", "-B", "-c", launcher, str(snapshot / "src"), str(ROOT),
         str(Path(__file__).resolve()), str(original_path), str(output)],
        cwd=snapshot, env=env, timeout=45, check=True,
    )
    return pickle.loads(output.read_bytes())


def _equal(actual, expected):
    if isinstance(expected, pd.DataFrame):
        pd.testing.assert_frame_equal(actual, expected, check_exact=True)
    elif isinstance(expected, pd.Series):
        pd.testing.assert_series_equal(actual, expected, check_exact=True)
    elif isinstance(expected, dict):
        assert actual.keys() == expected.keys()
        for key in expected:
            _equal(actual[key], expected[key])
    elif isinstance(expected, (tuple, list)):
        assert type(actual) is type(expected) and len(actual) == len(expected)
        for left,right in zip(actual, expected):
            _equal(left, right)
    elif isinstance(expected, np.ndarray):
        np.testing.assert_array_equal(actual, expected)
    elif isinstance(expected, (float, np.floating)) and np.isnan(expected):
        assert np.isnan(actual)
    else:
        assert actual == expected


def _run(namespace, profile, case):
    idx = pd.date_range("2024-01-01", periods=12, freq="8h", tz="UTC")
    prices = np.array([100, 100, 101, 99, 103, 98, 100, 104, 102, 96, 100, 101], dtype=float)
    closes = {"A": pd.Series(prices, index=idx), "B": pd.Series(200-prices, index=idx)}
    signals = {"A": pd.Series([0, 1, 1, 0, -1, -1, 0, 1, 1, 0, 0, 0], index=idx, dtype=float),
               "B": pd.Series([0, -1, -1, 0, 1, 1, 0, -1, -1, 0, 0, 0], index=idx, dtype=float)}
    extra = {}
    if case == "liquidation":
        closes["A"].iloc[2:] = 1.0
        signals["B"].iloc[:] = 0.0
    if case == "quantity_constraints":
        extra.update(qty_step={"A": 0.3, "B": 0.2}, min_qty=0.5, min_notional=20.0)
    if case == "heterogeneous_leverage":
        extra["leverage"] = {"A": 1.0, "B": 3.0}
    backend = namespace.NativePortfolioBackend(namespace.NativePortfolioConfig(
        account=AccountConfig(initial_capital=1000.0, leverage=2.0),
        fee_rate=0.0004, use_funding=True, report_level=profile))
    return backend.run_signals(positions=signals, closes=closes, highs=closes, lows=closes,
                               datetime_index=idx, symbols=["A", "B"], hedge_type="notional",
                               alloc_per_trade=1500.0 if case == "liquidation" else 750.0,
                               contract_size={"A": 10.0, "B": 1.0},
                               funding_rate={"A": 0.0001, "B": -0.0002}, **extra)


def _historical_variants(package_path, original_path, output):
    """Run both facade versions with the extraction commit's shared dependencies."""
    import quantbt
    assert Path(quantbt.__file__).is_relative_to(package_path)
    # Only the cold facade/report extraction changes between the two portfolio versions.
    module = types.ModuleType("quantbt.backends._pre_m512_portfolio_oracle")
    module.__package__ = "quantbt.backends"
    module.__file__ = original_path
    sys.modules[module.__name__] = module
    exec(compile(Path(original_path).read_bytes(), original_path, "exec"), module.__dict__)
    for name in MOVED:
        assert isinstance(native_portfolio.NativePortfolioBackend.__dict__[name], staticmethod)
        assert getattr(native_portfolio.NativePortfolioBackend, name) is getattr(portfolio_reports, name)
        assert inspect.signature(getattr(module.NativePortfolioBackend, name)) == inspect.signature(getattr(portfolio_reports, name))
    variants = {}
    for profile in PROFILES:
        for case in CASES:
            results = (_run(module, profile, case), _run(native_portfolio, profile, case))
            variants[profile, case] = tuple({field: getattr(result, field) for field in FIELDS} for result in results)
    Path(output).write_bytes(pickle.dumps(variants))


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("case", CASES)
def test_original_account_and_all_requested_report_fields_remain_exact(historical, profile, case):
    before, extracted = historical[profile, case]
    _equal(extracted, before)

    actual = _run(native_portfolio, profile, case)
    metadata = actual.metadata.copy()
    assert metadata.pop("return_contract") == "positive_capital_prefix_v1"
    for field in FIELDS:
        if field not in ("returns", "metadata"):
            _equal(getattr(actual, field), extracted[field])
    expected_returns = extracted["returns"].copy()
    expected_metadata = extracted["metadata"].copy()
    if case == "liquidation":
        assert actual.liquidated and actual.liquidation_bar == 2
        np.testing.assert_array_equal(actual.equity, [1000.0, 999.4, *([0.0] * 10)])
        np.testing.assert_array_equal(actual.positions.iloc[2:].to_numpy(), np.zeros((10, 2)))
        expected_returns.iloc[3:] = np.nan
        assert actual.returns.iloc[2] == -1.0
        if profile in ("full", "standard"):
            exposure = expected_metadata["exposure_report"].copy()
            exposure.loc[actual.equity == 0.0, ["gross_leverage", "net_exposure_pct"]] = np.nan
            expected_metadata["exposure_report"] = exposure
        if profile == "full":
            rebalance = expected_metadata["rebalance_report"].copy()
            rebalance.loc[rebalance["timestamp"] >= actual.equity.index[2], "reason"] = "LIQUIDATED"
            expected_metadata["rebalance_report"] = rebalance
    _equal(actual.returns, expected_returns)
    _equal(metadata, expected_metadata)


def test_facade_is_below_review_trigger_without_registry_exception():
    assert len(inspect.getsource(native_portfolio).splitlines()) < 1000
