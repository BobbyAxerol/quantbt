"""Cash crosses a canonical state-hash bucket when fees round per posting."""

from fractions import Fraction

from tests.test_phase59_linear_accounting_fill_replay import (
    LinearReplaySpecV2,
    ReplayFillV2,
    _assert_oracle_matches_rust,
    _index,
    _run_rust_v2,
    run_fill_replay_v2,
)


def test_seed_546_cash_rounds_after_both_fees():
    fees = (0.03746161940786268, 0.02756412807885186)
    symbols = ("X", "Y")
    marks = [[100.0, 100.0], [100.0, 100.0]]
    fills = [
        ReplayFillV2(i, 0, i + 1, i, 1.0, 100.0, fee) for i, fee in enumerate(fees)
    ]
    expected = float(1_000_000 - sum(map(Fraction, fees)))
    assert 1_000_000.0 - fees[0] - fees[1] != expected
    oracle = run_fill_replay_v2(
        timestamps_ns=tuple(_index(2).view("int64")),
        marks=marks,
        fills=fills,
        funding=[],
        spec=LinearReplaySpecV2(1_000_000.0, 0.005, (1.0, 1.0), (5.0, 5.0)),
    )
    result = _run_rust_v2(
        marks=marks,
        symbols=symbols,
        fills=fills,
        funding=[],
        initial_capital=1_000_000.0,
        leverage=5.0,
        maintenance_ratio=0.005,
        contract_sizes=(1.0, 1.0),
    )
    assert oracle.account.cash == result.equity.iloc[-1] == expected
    _assert_oracle_matches_rust(result, oracle)
