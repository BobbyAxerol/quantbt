"""Durable bounded synthetic calls: preserve returned facts before assertions."""
import dataclasses
from collections.abc import Mapping
import json
import math
import os
from pathlib import Path

from ..qualify import save
from .context import CONTEXT

CAPTURE_ROOT = CONTEXT.lane / "synthetic-calls"
PREVIOUS_CALLS = CONTEXT.previous_calls


def encode(value):
    if value is None or type(value) in (str, int, bool):
        return value
    if type(value) is float:
        return value if math.isfinite(value) else {"nonfinite": str(value)}
    if isinstance(value, Mapping):
        return {str(k): encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    if hasattr(value, "dtype") and hasattr(value, "tolist"):
        return dict(dtype=str(value.dtype), shape=list(value.shape), values=encode(value.tolist()))
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: encode(getattr(value, f.name)) for f in dataclasses.fields(value)}
    # PyO3 result classes expose readonly getters rather than __dict__.
    attrs = {}
    for name in dir(type(value)):
        if not name.startswith("_") and isinstance(getattr(type(value), name), property):
            attrs[name] = encode(getattr(value, name))
        elif not name.startswith("_") and type(getattr(type(value), name)).__name__ == "getset_descriptor":
            attrs[name] = encode(getattr(value, name))
    if not attrs:
        raise TypeError("unsupported financial capture type: " + type(value).__name__)
    return dict(type=type(value).__name__, fields=attrs)


def directory():
    path = Path(os.environ["Q121_FX_CAPTURE_ROOT"])
    if path != CAPTURE_ROOT or path.is_symlink() or path.resolve() != path:
        raise ValueError("explicit immutable synthetic capture root required")
    return path


def snapshot(label, value):
    path = directory()
    path.mkdir(parents=True, exist_ok=True)
    name = f"snapshot-{len(list(path.glob('snapshot-*.json'))):03d}.json"
    save(path / name, dict(label=label, value=encode(value)))


def invoke(label, function, *args, **kwargs):
    return _invoke(label, function, args, kwargs, encode)


def invoke_owner(label, function, *args, **kwargs):
    return _invoke(label, function, args, kwargs, _opaque_owner)


def _opaque_owner(value):
    if type(value).__name__ != "NativeFeedbackSessionCore":
        raise TypeError("expected explicit NativeFeedbackSessionCore owner")
    return dict(type=type(value).__name__, capture="OPAQUE_OWNER", constructor_returned=True,
                terminal_result="PENDING_EXPLICIT_FINANCIAL_RESULT")


def _invoke(label, function, args, kwargs, output_encoder):
    path = directory()
    path.mkdir(parents=True, exist_ok=True)
    count = len(list(path.glob("call-*-intent.json")))
    if PREVIOUS_CALLS + count >= 64:
        raise ValueError("NEW_SYNTHETIC_CALL_CAP_EXHAUSTED")
    prefix = f"call-{count:03d}"
    save(path / (prefix + "-intent.json"), dict(label=label, args=encode(args), kwargs=encode(kwargs)))
    try:
        output = function(*args, **kwargs)
    except BaseException as error:
        partial = getattr(error, "quantbt_financial_partial", None)
        save(path / (prefix + "-result.json"), dict(status="RAISED", type=type(error).__name__,
             message=str(error), partial=encode(partial)))
        raise
    save(path / (prefix + "-result.json"), dict(status="RETURNED", output=output_encoder(output)))
    return output
