"""Controller cancellation must not be swallowed as a retryable poll signal."""

import selectors

import pytest

from tools.q121_runtime.public15_benchmark import BenchmarkInterrupted, interrupted


class InterruptedPoll:
    def __init__(self, action):
        self.action = action

    def poll(self, *args):
        self.action()

    def close(self):
        pass


def test_controller_interrupt_escapes_selector_instead_of_retrying():
    selector = selectors.DefaultSelector()
    selector._selector.close()
    selector._selector = InterruptedPoll(lambda: interrupted(None, None))
    try:
        with pytest.raises(BenchmarkInterrupted, match="partial evidence"):
            selector.select(timeout=.01)
    finally:
        selector.close()


def test_retryable_interrupted_error_would_be_swallowed_positive_control():
    def old_handler():
        raise InterruptedError("old controller signal")

    selector = selectors.DefaultSelector()
    selector._selector.close()
    selector._selector = InterruptedPoll(old_handler)
    try:
        assert selector.select(timeout=.01) == []
    finally:
        selector.close()
