"""Capture custody for the existing typed static runner, not an execution route."""
from contextlib import contextmanager


def _identity(request, runner):
    from ..optimization.legacy_work_capture import LegacyRequestIdentity

    fingerprint = request.fingerprint
    identity = LegacyRequestIdentity("rust_direct_target", (fingerprint,))
    if fingerprint != runner.fingerprint:
        raise ValueError("static request/runner fingerprint mismatch")
    return identity


@contextmanager
def static_runner_invocation(request, runner):
    """Observe one original execution and keep caller adaptation in custody."""
    from ..optimization.legacy_work_capture import legacy_invocation

    with legacy_invocation(lambda: _identity(request, runner)) as work:
        output = runner.execute_typed() if work is None else work.call_native(runner)
        if work is not None:
            work.owner_counts(output.fill_count, output.command_count)
        yield output
