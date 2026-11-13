"""Reusable ownership/prefix assertions; invoking these helpers is not a run."""
from copy import deepcopy
import numpy as np

from .roster import inventory


def plain(value):
    if type(value) is np.ndarray:
        return (value.dtype.str, value.shape, value.tobytes())
    if value is None or type(value) in (str, int, float, bool):
        return value
    if type(value) in (list, tuple):
        return tuple(plain(item) for item in value)
    if type(value) is dict:
        return {name: plain(item) for name, item in value.items()}
    names = inventory()["classes"].get(type(value).__name__, {}).get("getters")
    if names is None:
        names = vars(value)
    return {name: plain(getattr(value, name)) for name in names}


def check_parent_copies(parent):
    before = plain(parent.report_frontiers)
    first, second = parent.report_frontiers, parent.report_frontiers
    if not first or first is second or not any(row.known_balances for row in first):
        raise ValueError("nonempty independent native getter reads required")
    row = first[0]
    for name in ("balances", "known_balances", "orders", "policies", "children", "order_requests", "order_terminals"):
        value = getattr(row, name)
        if isinstance(value, list):
            value.clear()
    first.clear()
    if plain(parent.report_frontiers) != before or plain(second) != before:
        raise ValueError("mutable frontier getter alias")
    responses = parent.business_responses
    original = plain(responses)
    if isinstance(responses, list):
        responses.clear()
    if plain(parent.business_responses) != original:
        raise ValueError("mutable response getter alias")
    return dict(status="PASS_GETTER_CONTAINER_COPY", frontier_count=len(second),
                i128_native_values_beyond_i64="REQUIRES_SEPARATE_VALUE_WITNESS")


def check_prefix(original, changed, *, cutoff):
    def prefix(rows):
        return [plain(row) for row in rows if row.at <= cutoff]
    a, b = prefix(original), prefix(changed)
    if not a or a != b:
        raise ValueError("future suffix changed committed actor frontiers")
    return dict(status="PASS_EXACT_FRONTIER_PREFIX", cutoff=cutoff, frontiers=len(a))


def input_prefix(request, cutoff):
    """Pure fixture prerequisite only, not engine causality evidence."""
    b = request.financial.order_bundle
    return (tuple(x for x in b.opportunities if x.available_at <= cutoff),
            tuple(x for x in b.algorithm_bundle.observations if x.available_at <= cutoff),
            None if b.business_response_plan is None else tuple(
                x for x in b.business_response_plan.responses if x.available_at <= cutoff))
