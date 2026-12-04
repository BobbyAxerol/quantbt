"""Bounded opt-in custody around the original backend; no alternate executor."""
from contextvars import ContextVar
from functools import wraps
import sys

_FRAME = ContextVar("numba_unit_backend_observation", default=None)


class _Frame:
    def __init__(self, collector):
        self.collector, self.handle = collector, None


def activate_numba_unit():
    frame = _FRAME.get()
    if frame is None:
        return None
    frame.collector.check()
    if frame.handle is not None:
        raise RuntimeError("one Numba units dispatch per backend call required")
    frame.handle = frame.collector.begin()
    return frame.handle


def observe_numba_units_backend(original):
    @wraps(original)
    def observed(*args, **kwargs):
        # A disabled standalone backend must not import the eager optimizer API.
        source = sys.modules.get("quantbt.optimization.work_capture")
        capture = None if source is None else source.current_capture()
        collector = None if capture is None else capture._numba_units
        if collector is None:
            return original(*args, **kwargs)
        collector.check()
        if _FRAME.get() is not None:
            raise RuntimeError("nested observed Numba backend calls are forbidden")
        frame, error, result = _Frame(collector), None, None
        token = _FRAME.set(frame)
        try:
            result = original(*args, **kwargs)
            return result
        except BaseException as failure:
            error = failure
            raise
        finally:
            from ..optimization.work_capture import _finalize
            final_error = error
            try:
                if frame.handle is not None:
                    try:
                        _finalize(lambda: frame.handle.finish(error), error)
                    except BaseException as cleanup_error:
                        final_error = cleanup_error
                        if error is None:
                            try:
                                cleanup_error.quantbt_numba_unit_public_return = result
                            except BaseException:
                                pass
                        raise
            finally:
                _finalize(lambda: _FRAME.reset(token), final_error)
    return observed
