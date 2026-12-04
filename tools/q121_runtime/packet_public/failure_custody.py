"""Unabridged V2 writer diagnostics and already-captured bytes, never a PASS."""
import io
import traceback

import numpy as np

from ..campaign164_store import digest, json_bytes, read_file, write_file

MAX_CUSTODY = 4*1024**2


def retain(output, error, state):
    """Keep the attempted serialization without calling any getter a second time.

    A physical storage/IO failure cannot be certified by another write. The
    caller retains that failure as UNCERTIFIED and stops; this function never
    fabricates successful custody or an accepted financial-error disposition.
    """
    record = dict(schema="quantbt.packet_a.writer_failure_custody.v2",
        status="UNCERTIFIED_WRITER_FAILURE", error_module=type(error).__module__,
        error_type=type(error).__qualname__, message=str(error),
        traceback="".join(traceback.format_exception(error)),
        args=list(error.args) if all(type(v) in (str, int, bool, float, type(None)) for v in error.args) else None,
        args_representable=all(type(v) in (str, int, bool, float, type(None)) for v in error.args),
        output_complete=False, capture_errors=state.get("capture_errors", []))
    payloads = {"failure-diagnostic.json": json_bytes(record)}
    if "header" in state:
        payloads["failure-header.json"] = state["header"]
    if "root" in state:
        payloads["failure-root.json"] = json_bytes(state["root"])
    arrays = state.get("arrays", {})
    specs = {name: dict(dtype=value.dtype.str, shape=list(value.shape),
        fortran_order=bool(value.flags.f_contiguous and not value.flags.c_contiguous))
        for name, value in arrays.items()}
    if arrays:
        with io.BytesIO() as stream:
            np.savez(stream, **arrays)
            payloads["failure-arrays.npz"] = stream.getvalue()
    payloads["failure-arrays-schema.json"] = json_bytes(specs)
    total = sum(map(len, payloads.values()))
    if total > MAX_CUSTODY:
        raise ValueError("full writer failure custody exceeds reserved domain; UNCERTIFIED") from error
    refs = {}
    for name, raw in payloads.items():
        write_file(output, name, raw)
        if read_file(output, name, MAX_CUSTODY) != raw:
            raise ValueError("writer failure custody read-back differs")
        refs[name] = dict(sha256=digest(raw), bytes=len(raw))
    return dict(schema=record["schema"], status=record["status"], payloads=refs,
        total_raw_bytes=total, full_captured_root="root" in state,
        uncaptured_fields_not_invented=True, native_account_pass=False)
