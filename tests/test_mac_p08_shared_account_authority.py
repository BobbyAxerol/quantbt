"""Gate P controls for conditional targets and shared-account authority."""

import numpy as np
import pandas as pd
import pytest

from quantbt import AccountConfig, ChronologicalOHLCV1, LiquidationCloseoutV1, QuantBTEndpoint
from quantbt.backends import run_shared_portfolio_target_market
from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1


INDEX = pd.date_range("2026-01-01", periods=4, freq="h", tz="UTC").as_unit("ns")
OPENING = tuple(map(int, (INDEX - pd.Timedelta(hours=1)).asi8))
FLAT = (100., 100., 100., 100.)


def _bars(*rows):
    return pd.DataFrame(rows, index=INDEX, columns=("open", "high", "low", "close")).assign(volume=100.)


def _conditional_endpoint(backend, *, path="OHLC", closeout=None):
    return QuantBTEndpoint.portfolio(
        backend="native_event",
        native_backend=backend,
        portfolio_execution=PortfolioConditionalV1(
            ChronologicalOHLCV1(OPENING, path),
            OwnedProtectionV2(.995, .995, adopt_inventory=True, allow_reversal=True),
        ),
        account=AccountConfig(200., leverage=10., maintenance_ratio=.01, liquidation_execution=closeout),
        fee_rate=0.,
        slippage_bps=0.,
        use_funding=False,
        report_level="audit",
    )


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize(
    "invalid_target",
    (True, np.bool_(True), "1"),
    ids=("bool", "numpy-bool", "string"),
)
@pytest.mark.parametrize("row", (0, -1), ids=("first-submitted", "terminal-observation"))
def test_public_conditional_rejects_malformed_target_before_account(backend, invalid_target, row):
    targets = pd.DataFrame({"A": [1, 0, 0, 0]}, index=INDEX, dtype=object)
    targets.iloc[row, 0] = invalid_target
    endpoint = _conditional_endpoint(backend)
    with pytest.raises((TypeError, ValueError), match="(?i)target"):
        endpoint.simulate(data={"A": _bars(*([FLAT] * len(INDEX)))}, positions=targets)
    assert endpoint.result is None


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_public_conditional_accepts_numpy_integer_targets_at_next_open(backend):
    targets = pd.DataFrame({"A": np.array([1, 0, 0, 0], dtype=np.int64)}, index=INDEX)
    market = {"A": _bars(FLAT, FLAT, (110., 110., 110., 110.), FLAT)}
    result = _conditional_endpoint(backend).simulate(data=market, positions=targets)
    assert result.metadata["native_event_backend_resolved"] == backend
    assert [(fill.timestamp, fill.signed_qty, fill.price, fill.metadata["phase"]) for fill in result.fills] == [
        (INDEX[1], 1., 100., "OPEN"),
        (INDEX[2], -1., 110., "OPEN"),
    ]
    assert result.positions["Position_A"].tolist() == [0., 1., 0., 0.]
    assert result.equity.tolist() == [200., 200., 210., 210.]


def _raw_shared_run(*, funding_mask=None, **masks):
    prices = np.full((len(INDEX), 1), 100.)
    return run_shared_portfolio_target_market(
        timestamps_ns=INDEX.asi8,
        opens=prices,
        highs=prices,
        lows=prices,
        closes=prices,
        volumes=np.full_like(prices, 100.),
        funding=np.zeros_like(prices),
        funding_mask=np.zeros(len(INDEX), dtype=bool) if funding_mask is None else funding_mask,
        symbols=("A",),
        contract_sizes=[1.],
        leverages=[10.],
        fee_rates=[0.],
        initial_capital=200.,
        maintenance_ratio=.01,
        slippage_rate=0.,
        use_funding=False,
        targets=np.array([[0.], [1.], [0.], [0.]]),
        report_level="audit",
        **masks,
    )


@pytest.mark.parametrize("field", ("tradable", "stale"))
@pytest.mark.parametrize("invalid_mask", (np.nan, "0"), ids=("nan", "numeric-string"))
def test_raw_shared_rust_rejects_malformed_permission_mask(field, invalid_mask):
    default = field == "tradable"
    mask = np.full((len(INDEX), 1), default, dtype=object)
    mask[1, 0] = invalid_mask
    with pytest.raises((TypeError, ValueError), match=field):
        _raw_shared_run(**{field: mask})


@pytest.mark.parametrize("invalid_mask", (np.nan, "0"))
def test_raw_shared_rust_rejects_malformed_funding_mask(invalid_mask):
    with pytest.raises(ValueError, match="funding_mask"):
        _raw_shared_run(funding_mask=np.array([False, invalid_mask, False, False], dtype=object))


@pytest.mark.parametrize("tradable, expected", ((True, 1.), (False, 0.)))
@pytest.mark.parametrize("dtype", (bool, np.int64, object))
def test_raw_shared_rust_uses_boolean_permission_at_target_close(tradable, expected, dtype):
    mask = np.ones((len(INDEX), 1), dtype=dtype)
    mask[1, 0] = tradable
    execution = _raw_shared_run(tradable=mask, stale=np.zeros_like(mask))
    positions = np.asarray(execution.payload["positions"]).reshape(len(INDEX), 1)
    assert positions[:, 0].tolist() == [0., expected, 0., 0.]
    assert execution.final_equity == 200.


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_public_conditional_joint_risk_actual_closeout(path):
    targets = pd.DataFrame({"A": 4., "B": -4.}, index=INDEX)
    shared = (100., 130., 70., 100.)
    safe = {"A": _bars(FLAT, FLAT, shared, FLAT), "B": _bars(FLAT, FLAT, shared, FLAT)}
    adverse = {
        "A": _bars(FLAT, FLAT, (70., 70., 70., 70.), FLAT),
        "B": _bars(FLAT, FLAT, (130., 130., 130., 130.), FLAT),
    }
    retained = _conditional_endpoint("rust", path=path, closeout=LiquidationCloseoutV1()).simulate(
        data=safe, positions=targets,
    )
    closed = _conditional_endpoint("rust", path=path, closeout=LiquidationCloseoutV1()).simulate(
        data=adverse, positions=targets,
    )

    for result in (retained, closed):
        assert result.metadata["native_event_backend_resolved"] == "rust"
        assert result.metadata["chronological_profile_v1"]["path"] == path
        assert result.fees.sum() == 0.
        assert [(fill.symbol, fill.signed_qty, fill.price) for fill in result.fills[:2]] == [
            ("A", 4., 100.), ("B", -4., 100.),
        ]
        assert result.positions.iloc[1].tolist() == [4., -4.]

    assert not retained.liquidated
    assert retained.equity.tolist() == [200.] * len(INDEX)
    assert retained.positions.iloc[-1].tolist() == [4., -4.]
    assert len(retained.fills) == 2

    # A and B gap against their inventory together at the next Open:
    # 200 + 4*(70-100) - 4*(130-100) = -40; gross 800 times 1% = 8.
    assert closed.liquidated and closed.liquidation_bar == 2
    assert closed.equity.tolist() == [200., 200., 0., 0.]
    assert closed.positions.iloc[2:].to_numpy().tolist() == [[0., 0.], [0., 0.]]
    forced = closed.fills[2:]
    assert [(fill.symbol, fill.signed_qty, fill.price) for fill in forced] == [
        ("A", -4., 70.), ("B", 4., 130.),
    ]
    assert all(fill.timestamp == INDEX[2] and fill.metadata["phase"] == "OPEN" for fill in forced)
    assert all(fill.metadata["system_execution"] == "liquidation_closeout_v1" for fill in forced)
    witness = closed.metadata["chronological_liquidation_v1"]
    assert witness["pre_liquidation_equity"] == pytest.approx(-40.)
    assert witness["maintenance_margin"] == pytest.approx(8.)
    assert witness["pre_liquidation_equity"] - witness["maintenance_margin"] == pytest.approx(-48.)
    assert witness["actual_closeout_fills"] == 2
    assert witness["equity_after_fills"] == pytest.approx(-40.)
    assert witness["insolvency_writeoff"] == pytest.approx(40.)
    audit = build_native_accounting_audit(closed)
    assert audit.invariants["passed"]
    assert audit.ledger["insolvency_writeoff"].sum() == pytest.approx(40.)
    assert audit.ledger["liquidation_cost"].sum() == 0.
