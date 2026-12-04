"""Aliasing adversaries; these are not evidence of an actual native call."""
from copy import deepcopy

import numpy as np
import pytest

from tools.q121_runtime import controller_actual_ownership as ownership
from tools.q121_runtime.controller_output_golden import result


class Getter:
    def __init__(self, *, array_alias=False, dict_alias=False, nested_alias=False, empty=False):
        self.data = np.frombuffer(b"" if empty else b"\x01\x02", dtype=np.uint8)
        self.controller = dict(actual_position_lots=1, audit=[dict(status="ORIGINAL")])
        self.array_alias, self.dict_alias, self.nested_alias = array_alias, dict_alias, nested_alias

    @property
    def buffer(self):
        return self.data if self.array_alias else np.frombuffer(self.data.tobytes(), dtype=np.uint8)

    @property
    def bar_controller(self):
        if self.dict_alias:
            return self.controller
        return dict(self.controller) if self.nested_alias else deepcopy(self.controller)


def test_separate_readonly_buffers_and_nested_dictionaries():
    proof = ownership.native_getters(Getter(), fields=("buffer",))
    assert proof["nonempty_array_checks"] == 1
    assert proof["nested_audit_isolated"] is True


@pytest.mark.parametrize("option", ["array_alias", "dict_alias", "nested_alias", "empty"])
def test_alias_or_empty_witness_never_claims_isolation(option):
    with pytest.raises(ValueError):
        ownership.native_getters(Getter(**{option:True}), fields=("buffer",))


def test_actual_snapshot_class_deepcopy_pickle_is_immutable_on_authored_data():
    proof = ownership.snapshot_copies(result("paid_open").observation_history)
    assert proof["snapshot_array_checks"] > 0
    assert proof["deepcopy_pickle_immutable"] is True
