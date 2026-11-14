"""Getter storage isolation and public immutable-snapshot copy witnesses."""
from copy import deepcopy
import pickle

import numpy as np

from .controller_controls_output import FINANCIAL_FIELDS


def arrays_equal(a, b):
    if type(a) is not np.ndarray or type(b) is not np.ndarray or (
            a.shape != b.shape or a.dtype != b.dtype or a.tobytes() != b.tobytes()):
        raise ValueError("array shape/dtype/value mismatch")


def native_getters(native, *, fields=FINANCIAL_FIELDS, controller_required=True):
    if type(controller_required) is not bool:
        raise TypeError("controller_required must be an exact bool")
    checks, nonempty = 0, 0
    for field in fields:
        value = getattr(native, field)
        if type(value) is np.ndarray:
            other = getattr(native, field)
            arrays_equal(value, other)
            if value.flags.writeable or other.flags.writeable:
                raise ValueError("writable native getter: " + field)
            if value.size and np.shares_memory(value, other):
                raise ValueError("aliased native getter storage: " + field)
            checks += 1
            nonempty += int(value.size > 0)
    if not nonempty:
        raise ValueError("nonempty native getter witness required")
    first = native.bar_controller
    if first is None:
        if controller_required:
            raise ValueError("configured controller ownership witness missing")
        return dict(array_checks=checks, nonempty_array_checks=nonempty,
                    controller_not_configured=True)
    before, changed = deepcopy(first), native.bar_controller
    if changed is first:
        raise ValueError("aliased controller dictionary")
    changed["actual_position_lots"] = -999
    if changed.get("audit"):
        changed["audit"][0]["status"] = "OWNERSHIP_PROBE"
    if native.bar_controller != before or first != before:
        raise ValueError("aliased nested controller dictionary")
    return dict(array_checks=checks, nonempty_array_checks=nonempty,
                controller_dictionary_isolated=True, nested_audit_isolated=True)


def snapshot_copies(history):
    checks = 0
    for copied in (deepcopy(history), pickle.loads(pickle.dumps(history))):
        for field, value in history.buffers.items():
            other = copied.buffers[field]
            arrays_equal(value, other)
            if other.flags.writeable:
                raise ValueError("snapshot copy/pickle made writable buffer")
            try:
                other.setflags(write=True)
            except ValueError:
                pass
            else:
                raise ValueError("snapshot copy/pickle permits re-enabling writes")
            checks += 1
    return dict(snapshot_array_checks=checks, deepcopy_pickle_immutable=True)


def audit(result):
    return dict(status="PASS_NONEMPTY_GETTERS_AND_SNAPSHOT_COPIES", **native_getters(result.native),
                **snapshot_copies(result.observation_history))
