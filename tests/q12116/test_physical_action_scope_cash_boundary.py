"""Verify scoped Available cash excludes postings at the opening timestamp."""
import pytest

from .test_physical_action_receipts import _inputs, _run


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'cross'))
def test_action_scope_baseline_reads_available_cash_before_the_start(cross):
    result = _run(*_inputs(17, cross=cross, with_fees=True))
    # Beta moves 10 into Reserved at 5. Alpha receives 10 and pays 2 at
    # 8. Beta settles a -5 loss and a 3 fee with the release of its hold at 12.
    for start, available in ((8, 190), (9, 198), (12, 198), (13, 200)):
        action = result.closed_outcomes(start_ns=start, end_ns=17)['closed_action']
        assert action['status'] == 'available'
        assert action['source']['scope_opening_available_count'] == available
        assert action['contract']['baseline_equity'] == available
