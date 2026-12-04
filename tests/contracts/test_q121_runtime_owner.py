"""Author-only contracts for the shared Q121 Linux runtime owner."""
from __future__ import annotations

from contextlib import contextmanager
import errno
import importlib.util
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import threading
from queue import Queue

import pytest


pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux flock contract")
OWNER_PATH = Path(__file__).resolve().parents[2] / "tools/q121_runtime/owner.py"
TIMEOUT = 10
BUSY_EXIT = 73
COMMAND = ["python", "-m", "pytest", "a path/with spaces", '--label="owner"']
CHILD = """
import importlib.util
import json
import sys

spec = importlib.util.spec_from_file_location("q121_runtime_owner_child", sys.argv[1])
owner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(owner)
try:
    with owner.runtime_owner(sys.argv[2], phase=sys.argv[3], command=json.loads(sys.argv[4])) as metadata:
        print(json.dumps({"status": "acquired", "metadata": metadata}), flush=True)
        if sys.argv[5] == "hold":
            sys.stdin.read(1)
except owner.OwnerBusyError as error:
    print(json.dumps({"status": "busy", "error": str(error)}), flush=True)
    sys.exit(73)
"""


@pytest.fixture
def owner():
    spec = importlib.util.spec_from_file_location("q121_runtime_owner_contract", OWNER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _child_command(path, phase, *, hold=False):
    return [sys.executable, "-I", "-B", "-c", CHILD, str(OWNER_PATH), str(path),
            phase, json.dumps(COMMAND), "hold" if hold else "once"]


def _attempt(path, phase):
    return subprocess.run(_child_command(path, phase), capture_output=True, text=True,
                          encoding="utf-8", timeout=TIMEOUT, check=False)


@contextmanager
def _holding_owner(path, phase="q121-07"):
    process = subprocess.Popen(_child_command(path, phase, hold=True), stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, encoding="utf-8")
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            assert selector.select(TIMEOUT), "owner did not signal readiness"
        line = process.stdout.readline()
        assert line, "owner exited before acquiring the lock"
        ready = json.loads(line)
        assert ready["status"] == "acquired", ready
        yield process, ready["metadata"]
    finally:
        try:
            process.communicate(input="\n" if process.poll() is None else None, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate(timeout=TIMEOUT)


def test_two_subprocess_owners_reject_busy_across_phases(tmp_path):
    path = tmp_path / "all-q121-phases.lock"
    with _holding_owner(path, "q121-07") as (first, metadata):
        assert metadata == {"pid": first.pid, "phase": "q121-07", "command": COMMAND}
        for phase in ("q121-07", "q121-08", "q121-16"):
            rejected = _attempt(path, phase)
            assert rejected.returncode == BUSY_EXIT, rejected.stderr
            result = json.loads(rejected.stdout)
            assert result["status"] == "busy"
            assert "runtime owner busy" in result["error"]
            assert str(path) in result["error"]
        assert first.poll() is None


def test_rejected_acquisition_preserves_original_metadata_and_inode(tmp_path):
    path = tmp_path / "owner.lock"
    with _holding_owner(path):
        before = path.read_bytes()
        identity = path.stat()
        rejected = _attempt(path, "q121-09")
        assert rejected.returncode == BUSY_EXIT, rejected.stderr
        assert path.read_bytes() == before
        after = path.stat()
        assert (after.st_dev, after.st_ino) == (identity.st_dev, identity.st_ino)
        assert after.st_mtime_ns == identity.st_mtime_ns
        assert after.st_size == identity.st_size


def test_reacquires_after_normal_subprocess_release_and_retains_metadata(tmp_path):
    path = tmp_path / "owner.lock"
    with _holding_owner(path) as (first, metadata):
        before = path.read_bytes()
        inode = path.stat().st_ino
        assert json.loads(before) == metadata
    assert first.returncode == 0
    assert path.read_bytes() == before
    acquired = _attempt(path, "q121-08")
    assert acquired.returncode == 0, acquired.stderr
    result = json.loads(acquired.stdout)
    assert result["status"] == "acquired"
    assert result["metadata"]["phase"] == "q121-08"
    assert json.loads(path.read_bytes()) == result["metadata"]
    assert path.stat().st_ino == inode


def test_reacquires_after_owner_crash_without_removing_stale_metadata(tmp_path):
    path = tmp_path / "owner.lock"
    with _holding_owner(path) as (first, metadata):
        before = path.read_bytes()
        inode = path.stat().st_ino
        first.kill()
        assert first.wait(timeout=TIMEOUT) == -signal.SIGKILL
        assert path.read_bytes() == before
        assert json.loads(before) == metadata
        acquired = _attempt(path, "q121-10")
        assert acquired.returncode == 0, acquired.stderr
        result = json.loads(acquired.stdout)
        assert result["status"] == "acquired"
        assert result["metadata"]["phase"] == "q121-10"
        assert json.loads(path.read_bytes()) == result["metadata"]
        assert path.stat().st_ino == inode


def test_body_exception_releases_lock_and_retains_metadata(owner, tmp_path):
    path = tmp_path / "owner.lock"
    failure = RuntimeError("caller failed")
    with pytest.raises(RuntimeError) as raised:
        with owner.runtime_owner(path, phase="q121-07", command=COMMAND) as metadata:
            before = path.read_bytes()
            assert metadata["pid"] == os.getpid()
            raise failure
    assert raised.value is failure
    assert path.read_bytes() == before
    acquired = _attempt(path, "q121-11")
    assert acquired.returncode == 0, acquired.stderr


@pytest.mark.parametrize("existing_target", [False, True])
def test_symlink_lock_is_rejected_without_touching_target(owner, tmp_path, existing_target):
    target = tmp_path / "target.json"
    original = b'{"pid": 1, "phase": "original", "command": "preserve me"}\n'
    if existing_target:
        target.write_bytes(original)
    path = tmp_path / "owner.lock"
    path.symlink_to(target)
    with pytest.raises(owner.UnsafeLockError, match="symlink"):
        with owner.runtime_owner(path, phase="q121-07", command=COMMAND):
            pytest.fail("symlink lock must not enter the caller body")
    assert path.is_symlink()
    if existing_target:
        assert target.read_bytes() == original
    else:
        assert not target.exists()


@pytest.mark.parametrize("record", [b"not JSON\n", b'{"pid": 1, "phase": "old"}\n'])
def test_unlocked_metadata_is_not_ownership_and_no_pid_is_probed(owner, tmp_path, monkeypatch, record):
    path = tmp_path / "owner.lock"
    path.write_bytes(record)
    inode = path.stat().st_ino

    def forbidden_signal(*args, **kwargs):
        pytest.fail("runtime ownership must never probe or signal recorded PIDs")

    monkeypatch.setattr(owner.os, "kill", forbidden_signal)
    with owner.runtime_owner(path, phase="q121-12", command=COMMAND) as metadata:
        assert json.loads(path.read_bytes()) == metadata
        assert metadata == {"pid": os.getpid(), "phase": "q121-12", "command": COMMAND}
    assert json.loads(path.read_bytes()) == metadata
    assert path.stat().st_ino == inode


def test_kernel_lock_is_authoritative_even_with_invalid_metadata(owner, tmp_path):
    path = tmp_path / "owner.lock"
    original = b"not a PID record\n"
    path.write_bytes(original)
    with path.open("r+b") as locked:
        owner.fcntl.flock(locked.fileno(), owner.fcntl.LOCK_EX | owner.fcntl.LOCK_NB)
        rejected = _attempt(path, "q121-13")
        assert rejected.returncode == BUSY_EXIT, rejected.stderr
        assert path.read_bytes() == original


def test_metadata_write_failure_releases_lock(owner, tmp_path, monkeypatch):
    path = tmp_path / "owner.lock"

    def failed_write(*args):
        raise OSError(errno.ENOSPC, "injected metadata write failure")

    with monkeypatch.context() as patch:
        patch.setattr(owner.os, "write", failed_write)
        with pytest.raises(OSError) as raised:
            with owner.runtime_owner(path, phase="q121-07", command=COMMAND):
                pytest.fail("failed metadata must not enter the caller body")
        assert raised.value.errno == errno.ENOSPC
    acquired = _attempt(path, "q121-14")
    assert acquired.returncode == 0, acquired.stderr


def test_metadata_handles_short_writes_and_string_commands(owner, tmp_path, monkeypatch):
    path = tmp_path / "owner.lock"
    write = owner.os.write

    def short_write(fd, data):
        return write(fd, data[:3])

    monkeypatch.setattr(owner.os, "write", short_write)
    command = 'python -m pytest "path with spaces"'
    with owner.runtime_owner(path, phase="q121-15", command=command) as metadata:
        assert json.loads(path.read_bytes()) == metadata
        assert metadata["command"] == command


def test_non_regular_lock_is_rejected_without_blocking(owner, tmp_path):
    path = tmp_path / "owner.lock"
    os.mkfifo(path)
    with pytest.raises(owner.UnsafeLockError, match="regular file"):
        with owner.runtime_owner(path, phase="q121-07", command=COMMAND):
            pytest.fail("FIFO lock must not enter the caller body")


def test_child_descriptor_keeps_owner_until_child_reaped(owner, tmp_path):
    path = tmp_path / "inherited-owner.lock"
    child = None
    try:
        with owner.runtime_owner(path, phase="q121-07", command=COMMAND, inherit_to_child=True) as metadata:
            child = subprocess.Popen([sys.executable, "-I", "-c", "import sys; sys.stdin.read(1)"],
                                     stdin=subprocess.PIPE, pass_fds=(metadata["lock_fd"],))
        assert child.poll() is None
        assert _attempt(path, "q121-08").returncode == BUSY_EXIT
    finally:
        if child is not None:
            child.communicate(input=b"x", timeout=TIMEOUT)
    assert _attempt(path, "q121-08").returncode == 0


def test_resource_owner_includes_children_spawned_from_nonleader_thread(monkeypatch):
    monkeypatch.syspath_prepend(str(OWNER_PATH.parents[2]))
    from tools.q121_runtime.qualify import descendants
    ready = Queue()
    def launch():
        process = subprocess.Popen([sys.executable, "-I", "-c", "import sys; sys.stdin.read(1)"], stdin=subprocess.PIPE)
        ready.put(process)
        process.wait(timeout=TIMEOUT)
    thread = threading.Thread(target=launch)
    thread.start()
    process = ready.get(timeout=TIMEOUT)
    try:
        leader_children = Path(f"/proc/{os.getpid()}/task/{os.getpid()}/children").read_text().split()
        assert str(process.pid) not in leader_children
        assert process.pid in descendants(os.getpid())
    finally:
        process.communicate(input=b"x", timeout=TIMEOUT)
        thread.join(timeout=TIMEOUT)
    assert not thread.is_alive()
