"""Resolve legacy/typed step access once, not for every scalar getter."""
from collections.abc import Mapping
from functools import partial


def step_access(payload):
    if isinstance(payload, Mapping):
        return payload.get, payload.__contains__
    return partial(getattr,payload), partial(hasattr,payload)
