"""One owned U09 financial callback SIGINT case; no installed signal handlers."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _publish(path, value):
    path = Path(path)
    temporary = path.with_suffix(".pending")
    temporary.write_text(json.dumps(value, sort_keys=True))
    os.replace(temporary, path)


def main():
    assert len(sys.argv) == 2
    config = json.loads(sys.argv[1])
    here = Path(__file__).resolve()
    assert str(here) == config["child_source"] and _sha256(here) == config["child_sha256"]
    source = here.with_name("test_runtime_ownership.py")
    source_bytes = source.read_bytes()
    assert str(source) == config["test_source"]
    assert hashlib.sha256(source_bytes).hexdigest() == config["test_sha256"]
    assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
    sys.path[:] = config["sys_path"]
    spec = importlib.util.spec_from_file_location("q121164_pinned_runtime_ownership", source)
    assert spec is not None and Path(spec.origin).resolve() == source
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    # -B prevents cache writes, not reads; execute only the checked source bytes.
    exec(compile(source_bytes, str(source), "exec"), module.__dict__)
    _, identity = module._verify_candidate(expected=config["identity"])
    if os.environ.get("Q121_FINAL164_ENTRY"):
        from tools.q121_runtime.final164.capture import install
        install()

    def committed_callback_barrier(context):
        assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
        _publish(config["ready"], dict(
            pid=os.getpid(), parent_pid=os.getppid(), identity=identity,
            boundary="first_received_fill_callback", received_at=context.received_at,
            known_base_count=context.known_balance_count(0, 1), staged_command_id=99,
            default_sigint_handler=True,
        ))
        time.sleep(20)
        raise AssertionError("parent did not signal the owned child at the ready barrier")

    partial = module._public_callback_failure(barrier=committed_callback_barrier)
    assert _sha256(source) == config["test_sha256"] and _sha256(here) == config["child_sha256"]
    _, after = module._verify_candidate(expected=identity)
    _publish(config["result"], dict(
        pid=os.getpid(), identity=after, public_simulate_attempts=1, partial=partial,
        unsupported_clause="SIGINT_DURING_NATIVE_ADVANCE_NOT_QUALIFIED",
    ))


if __name__ == "__main__":
    main()
