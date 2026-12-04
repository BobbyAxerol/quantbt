"""Post-commit policy validation must preserve native financial evidence."""
import numpy as np
import pytest

from quantbt.backends.native_intrabar_rust import _entry_margin_metadata
from quantbt.core.execution_contract import EntryMarginPolicy, ExecutionContract


@pytest.mark.parametrize("explicit", [False, True])
def test_legacy_policy_does_not_change_output_metadata_shape(explicit):
    payload = {"entry_margin_policy": "legacy_pre_fee_v1"} if explicit else {}
    assert _entry_margin_metadata(ExecutionContract.intrabar_bracket(), payload) == {}


def test_effective_corrected_policy_is_exposed():
    contract = ExecutionContract.intrabar_bracket(entry_margin_policy=EntryMarginPolicy.POST_ENTRY_FEE_V1)
    assert _entry_margin_metadata(contract, {"entry_margin_policy": "post_entry_fee_v1"}) == {
        "entry_margin_policy": "post_entry_fee_v1"
    }


@pytest.mark.parametrize("payload", [{}, {"entry_margin_policy": "legacy_pre_fee_v1"},
                                   {"entry_margin_policy": None}, {"entry_margin_policy": "unknown"}])
def test_caller_contract_cannot_substitute_for_effective_native_policy(payload):
    contract = ExecutionContract.intrabar_bracket(entry_margin_policy=EntryMarginPolicy.POST_ENTRY_FEE_V1)
    with pytest.raises(RuntimeError, match="entry margin policy mismatch") as caught:
        _entry_margin_metadata(contract, payload)
    assert caught.value.quantbt_execution_complete is True
    assert caught.value.quantbt_native_intrabar_output is payload


def test_legacy_caller_cannot_mislabel_corrected_execution():
    with pytest.raises(RuntimeError, match="entry margin policy mismatch"):
        _entry_margin_metadata(ExecutionContract.intrabar_bracket(), {"entry_margin_policy": "post_entry_fee_v1"})


def test_policy_failure_keeps_complete_original_arrays_and_amounts():
    payload = {"equity": np.array([1000.0, 999.6]), "fill_qty": np.array([10.0]), "total_fee": 0.4}
    contract = ExecutionContract.intrabar_bracket(entry_margin_policy=EntryMarginPolicy.POST_ENTRY_FEE_V1)
    with pytest.raises(RuntimeError, match="entry margin policy mismatch") as caught:
        _entry_margin_metadata(contract, payload)
    assert caught.value.quantbt_native_intrabar_output is payload
    np.testing.assert_array_equal(caught.value.quantbt_native_intrabar_output["equity"], [1000.0, 999.6])
    assert caught.value.quantbt_native_intrabar_output["total_fee"] == 0.4
