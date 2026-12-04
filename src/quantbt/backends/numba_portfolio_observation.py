"""Opt-in observation of one original portfolio backend, including preparation."""
from contextvars import ContextVar
from functools import wraps
import sys

_FRAME = ContextVar("numba_portfolio_backend_observation", default=None)


def activate_numba_portfolio():
    handle = _FRAME.get()
    if handle is not None:
        handle.row()
    return handle


def observe_numba_portfolio_backend(original):
    @wraps(original)
    def observed(*args, **kwargs):
        if _FRAME.get() is not None:
            raise RuntimeError("nested observed portfolio backend calls are forbidden")
        # Keep standalone disabled callers independent of the eager optimizer API.
        source = sys.modules.get("quantbt.optimization.work_capture")
        capture = None if source is None else source.current_capture()
        collector = None if capture is None else getattr(capture, "_numba_portfolio", None)
        if collector is None:
            return original(*args, **kwargs)
        handle = collector.begin()
        token = _FRAME.set(handle)
        error, result = None, None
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
                try:
                    _finalize(lambda: handle.finish(error), error)
                except BaseException as cleanup_error:
                    final_error = cleanup_error
                    if error is None:
                        try:
                            cleanup_error.quantbt_numba_portfolio_public_return = result
                        except BaseException:
                            pass
                    raise
            finally:
                _finalize(lambda: _FRAME.reset(token), final_error)
    return observed
