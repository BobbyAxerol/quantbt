"""Check turnover and fee denomination even when the reported end cash is unchanged."""

import pytest

from tests.q12116.test_universe_reentry_packed_ledger import _reopen, _replay


def _check(snapshot, trades, turnover, wallet, lots, upl):
    assert sum(abs(q) * price for _, q, price in snapshot["trades"]) == turnover, (
        "turnover"
    )
    assert snapshot["trades"] == trades
    assert snapshot["fees"] == [(t, 0, 2) for t, _, _ in trades], (
        "fee denomination or attribution"
    )
    assert snapshot["funding"] == [(11, 0, -3)]
    assert snapshot["lots"] == [lots]
    assert snapshot["wallet"] == [wallet, 0, 0, 0, 0, 0, 0]
    assert snapshot["nav"] == wallet + upl


@pytest.mark.parametrize(
    "parts,reversals",
    [((), 0)]
    + [(parts, n) for parts in ((-5,), (-2, -3), (-1, -2, -2)) for n in (1, 2)],
)
def test_replayed_prefix_archive_turnover_and_fee_denomination(
    tmp_path, parts, reversals
):
    # Each tape is finalized at t30, after funding three lots at t11. Only
    # the executed trade prefix changes. Fees are explicit replay inputs.
    trades = [(7, 2, 100), (8, 1, 101)]
    if reversals:
        trades.extend((12, q, 103) for q in parts)
    if reversals == 2:
        trades.append((22, 6, 101))
    saved = _reopen(_replay(trades), tmp_path / "reversal")
    # The first reversal closes 3 lots with cost 301 at 309. The second
    # closes two shorts for 4 more. Remaining inventory is marked at 100.
    turnover, realized, lots, upl = (
        (301, 0, 3, -1),
        (816, 8, -2, 6),
        (1422, 12, 4, -4),
    )[reversals]
    wallet = 1000 - 3 - 2 * len(trades) + realized
    args = trades, turnover, wallet, lots, upl
    _check(saved, *args)
    clock, currency, fee = saved["fees"][0]
    wrong_unit = [(clock, currency + 1, fee), *saved["fees"][1:]]
    with pytest.raises(AssertionError, match="fee denomination"):
        _check(dict(saved, fees=wrong_unit), *args)
    at, q, price = saved["trades"][0]
    wrong_price = [(at, q, price + 1), *saved["trades"][1:]]
    with pytest.raises(AssertionError, match="turnover"):
        _check(dict(saved, trades=wrong_price), *args)
