"""No real process/signal/account execution in controller recovery tests."""
from types import SimpleNamespace

import pytest

from tools.q121_runtime.domains166_signal import retained_sigterm,run_guarded


def fake_signal():
    state = SimpleNamespace(SIGTERM=15,current=object(),changes=[])
    state.getsignal = lambda number:state.current if number == 15 else pytest.fail("wrong signal")
    def change(number,callback):
        assert number == 15
        state.current = callback
        state.changes.append(callback)
    state.signal = change
    return state


def test_success_retains_return_and_restores_only_previous_handler():
    signals = fake_signal(); previous = signals.current
    marker = object(); calls = []
    assert run_guarded(lambda:calls.append(1) or marker,signals=signals) is marker
    assert calls == [1] and signals.current is previous and len(signals.changes) == 2


def test_sigterm_becomes_retained_exception_and_never_calls_operation_twice():
    signals = fake_signal(); previous = signals.current; calls = []
    def operation():
        calls.append(1)
        signals.current(15,None)
    with pytest.raises(InterruptedError,match="SIGTERM; retain failure and stop"):
        run_guarded(operation,signals=signals)
    assert calls == [1] and signals.current is previous and len(signals.changes) == 2


@pytest.mark.parametrize("error",(ValueError("failure"),KeyboardInterrupt(),SystemExit(3)))
def test_other_errors_propagate_without_retry_or_handler_leak(error):
    signals = fake_signal(); previous = signals.current; calls = []
    def operation():
        calls.append(1)
        raise error
    with pytest.raises(type(error)) as caught:
        run_guarded(operation,signals=signals)
    assert caught.value is error and calls == [1] and signals.current is previous


def test_nested_handler_custody_restores_inner_then_original():
    signals = fake_signal(); previous = signals.current
    with retained_sigterm(signals):
        outer = signals.current
        with retained_sigterm(signals):
            assert signals.current is not outer
        assert signals.current is outer
    assert signals.current is previous
