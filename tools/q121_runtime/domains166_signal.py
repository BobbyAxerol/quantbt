"""Retain controller SIGTERM as a caught failure, never an automatic retry."""
from contextlib import contextmanager
import signal


@contextmanager
def retained_sigterm(signals=signal):
    previous = signals.getsignal(signals.SIGTERM)
    def interrupted(_number,_frame):
        raise InterruptedError("cold-render controller received SIGTERM; retain failure and stop")
    signals.signal(signals.SIGTERM,interrupted)
    try:
        yield
    finally:
        signals.signal(signals.SIGTERM,previous)


def run_guarded(operation,*,signals=signal):
    with retained_sigterm(signals):
        return operation()
