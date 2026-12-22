from tests.q12116.test_fill_replay_basis_precision import _replay
import pytest


@pytest.mark.parametrize("lots", [3, 5, 7, 9, 10, 11, 13, 17, 23, 29, 31])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("split", ["all", "one_by_one", "two", "alternate"])
def test_offsetting_exit_partition(lots, side, split):
    chunks = {
        "all": [lots],
        "one_by_one": [1] * lots,
        "two": [lots // 2, lots - lots // 2],
        "alternate": [1, 1, lots - 2],
    }[split]
    # Alternate moves two early sales in opposite directions, no change in turnover.
    prices = [101.0] * len(chunks)
    if split == "alternate":
        prices[:2] = [117.0, 85.0]
    fills = [(side, 101.0 - side, 1.0), (side * (lots - 1), 101.0, 0.0)]
    fills.extend((-side * q, p, 0.0) for q, p in zip(chunks, prices))
    (record,), _ = _replay(fills)
    assert record.gross_pnl == 1.0 and record.net_pnl == 0.0
