"""Pure comparisons protect ragged prefix boundaries and exact buffer identity."""
import numpy as np
import pytest

from tools.q121_runtime.pilot164_readback import equal_arrays,history_prefix


def test_prefix_slices_ragged_and_snapshot_arrays_at_exclusive_cutoff():
    b=dict(clocks=np.array([[1,1],[2,2],[3,3]]),nav=np.array([10.,20.,30.]),
        wallet_offsets=np.array([0,1,3,4]),wallet_counts=np.array([11,21,22,31]))
    r=history_prefix(b,3)
    assert r["nav"].tolist()==[10.,20.]
    assert r["wallet_offsets"].tolist()==[0,1,3]
    assert r["wallet_counts"].tolist()==[11,21,22]


def test_nonchronological_prefix_rejects():
    with pytest.raises(AssertionError,match="chronological"):
        history_prefix(dict(clocks=np.array([[2],[1]])),2)


@pytest.mark.parametrize("other",[dict(x=np.array([2])),dict(y=np.array([1])),dict(x=np.array([1.]))])
def test_buffer_comparison_cannot_hide_value_key_or_dtype_changes(other):
    with pytest.raises(AssertionError):equal_arrays(dict(x=np.array([1])),other)


def test_matching_nan_valued_buffer_is_still_exact():
    equal_arrays(dict(x=np.array([np.nan,1.])),dict(x=np.array([np.nan,1.])))
