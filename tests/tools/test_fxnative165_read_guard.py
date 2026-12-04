"""Synthetic retained-read policy and fresh-process audit-hook controls."""
import os
from pathlib import Path
import subprocess
import sys
import textwrap

import pytest

from tools.q121_runtime.fxnative165.read_guard import RetainedReadGuard


REPO = Path(__file__).resolve().parents[2]
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
PAYLOAD = b"synthetic-only\n"


@pytest.fixture
def synthetic_tree(tmp_path):
    directories = (
        ".maturin/phase/lane", ".maturin/phase/stage",
        ".maturin/phase/scratch/pytest", ".maturin/phase/scratch/pytest-sibling",
        ".maturin/phase/legacy", "source", "env", ".maturin-sibling",
    )
    for name in directories:
        directory = tmp_path / name
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "payload.bin").write_bytes(PAYLOAD)
    (tmp_path / ".maturin/root.bin").write_bytes(PAYLOAD)
    (tmp_path / ".maturin/phase/ancestor.bin").write_bytes(PAYLOAD)
    lane = tmp_path / ".maturin/phase/lane"
    source = tmp_path / "source"
    (lane / "escape.bin").symlink_to(source / "payload.bin")
    (lane / "escape-dir").symlink_to(source, target_is_directory=True)
    (source / "into-allowed.bin").symlink_to(lane / "payload.bin")
    (source / "into-denied.bin").symlink_to(
        tmp_path / ".maturin/phase/legacy/payload.bin"
    )
    (tmp_path / "retained-link").symlink_to(
        tmp_path / ".maturin", target_is_directory=True
    )
    return tmp_path


@pytest.fixture
def policy(synthetic_tree):
    retained = synthetic_tree / ".maturin"
    phase = retained / "phase"
    return RetainedReadGuard(
        retained, (phase / "lane", phase / "stage", phase / "scratch/pytest")
    )


@pytest.mark.parametrize("root", ["lane", "stage", "scratch/pytest"])
def test_allowed_open_admits_only_registered_file_subtrees(policy, synthetic_tree, root):
    allowed = synthetic_tree / ".maturin/phase" / root
    assert policy.allowed_open(allowed / "payload.bin") is True
    assert policy.allowed_open(allowed / "new/nested.bin", os.O_WRONLY | os.O_CREAT) is True


@pytest.mark.parametrize("name", [
    ".maturin/root.bin", ".maturin/phase/ancestor.bin",
    ".maturin/phase/legacy/payload.bin",
    ".maturin/phase/scratch/pytest-sibling/payload.bin",
    ".maturin/phase/scratch/pytest/../pytest-sibling/payload.bin",
])
def test_allowed_open_denies_unregistered_payloads(policy, synthetic_tree, name):
    path = synthetic_tree / name
    assert policy.allowed_open(path) is False
    assert policy.allowed_open(path, os.O_WRONLY | os.O_CREAT) is False


@pytest.mark.parametrize("name", [".maturin", ".maturin/phase", ".maturin/phase/scratch"])
def test_allowed_open_ancestor_exception_requires_safe_directory_flags(
    policy, synthetic_tree, name
):
    path = synthetic_tree / name
    assert policy.allowed_open(path, DIRECTORY_FLAGS) is True
    for flags in (os.O_RDONLY, os.O_NOFOLLOW, os.O_DIRECTORY):
        assert policy.allowed_open(path, flags) is False
    assert policy.allowed_open(path / "unregistered.bin", DIRECTORY_FLAGS) is False


@pytest.mark.parametrize("name", ["source", "env", ".maturin-sibling"])
def test_allowed_open_leaves_unrelated_paths_unchanged(policy, synthetic_tree, name):
    assert policy.allowed_open(synthetic_tree / name / "payload.bin") is True


@pytest.mark.parametrize("name", [
    ".maturin/phase/lane/escape.bin", ".maturin/phase/lane/escape-dir/payload.bin",
    "source/into-allowed.bin", "source/into-denied.bin",
    "retained-link/phase/lane/payload.bin",
])
def test_allowed_open_rejects_symlink_crossings(policy, synthetic_tree, name):
    assert policy.allowed_open(synthetic_tree / name) is False


_CHILD_SETUP = """
import os
from pathlib import Path
import socket
import stat
import sys
import threading

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime.fxnative165.read_guard import RetainedReadGuard

root = Path(sys.argv[1])
retained = root / ".maturin"
phase = retained / "phase"
lane = phase / "lane"
stage = phase / "stage"
scratch = phase / "scratch/pytest"
legacy = phase / "legacy"
sibling = phase / "scratch/pytest-sibling"
source = root / "source"
environment = root / "env"
directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
payload = b"synthetic-only\\n"

def denied(operation, errors=(RuntimeError,)):
    try:
        result = operation()
    except errors:
        return
    if type(result) is int:
        os.close(result)
    elif hasattr(result, "close"):
        result.close()
    raise AssertionError("forbidden operation succeeded")

guard = RetainedReadGuard(retained, (lane, stage, scratch))
"""


def _run_guard(synthetic_tree, body, *, before_install=""):
    script = (
        textwrap.dedent(_CHILD_SETUP)
        + textwrap.dedent(before_install)
        + "\nassert guard.install() is guard\n"
        + textwrap.dedent(body)
        + '\nassert not any(n.startswith("_quantbt_native") for n in sys.modules)\n'
        + 'print("guard-case-passed")\n'
    )
    child = subprocess.run(
        [sys.executable, "-B", "-c", script, str(synthetic_tree)],
        cwd=REPO, env=os.environ.copy(), stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=20, check=False,
    )
    assert child.returncode == 0, child.stdout + child.stderr
    assert child.stdout.strip() == "guard-case-passed"


def test_installed_guard_store_descriptor_walk_and_roundtrip(synthetic_tree):
    _run_guard(synthetic_tree, """
        target = scratch / "created/nested"
        with store.directory(target, create=True) as parent:
            assert stat.S_ISDIR(os.fstat(parent).st_mode)
        store.write_file(target, "roundtrip.bin", payload)
        assert store.read_file(target, "roundtrip.bin", len(payload)) == payload
    """)


def test_installed_guard_builtin_reads_and_writes(synthetic_tree):
    _run_guard(synthetic_tree, """
        for allowed in (lane, stage, scratch):
            with open(allowed / "payload.bin", "rb") as stream:
                assert stream.read() == payload
            with open(allowed / "plain.bin", "wb") as stream:
                assert stream.write(payload) == len(payload)
            with open(allowed / "plain.bin", "rb") as stream:
                assert stream.read() == payload
    """)


def test_installed_guard_safe_descriptor_relative_io(synthetic_tree):
    _run_guard(synthetic_tree, """
        parent = os.open(scratch, directory_flags)
        try:
            for name in ("payload.bin", b"payload.bin", Path("payload.bin")):
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
                with os.fdopen(fd, "rb") as stream:
                    assert stream.read() == payload
            fd = os.open("relative.bin", os.O_WRONLY | os.O_CREAT | os.O_EXCL
                         | os.O_NOFOLLOW, 0o600, dir_fd=parent)
            with os.fdopen(fd, "wb") as stream:
                stream.write(payload)
            fd = os.open("relative.bin", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=parent)
            with os.fdopen(fd, "rb") as stream:
                assert stream.read() == payload
        finally:
            os.close(parent)
    """)


def test_installed_guard_denies_sibling_and_ancestor_payloads(synthetic_tree):
    _run_guard(synthetic_tree, """
        paths = (retained / "root.bin", phase / "ancestor.bin",
                 legacy / "payload.bin", sibling / "payload.bin")
        for path in paths:
            denied(lambda: open(path, "rb"))
            denied(lambda: os.open(path, os.O_RDONLY))
            denied(lambda: open(path, "ab"))
        for parent, names in (
            (retained, ("root.bin", "phase/legacy/payload.bin")),
            (phase, ("ancestor.bin", "legacy/payload.bin",
                     "scratch/pytest-sibling/payload.bin")),
            (scratch, ("../pytest-sibling/payload.bin", "../../ancestor.bin")),
        ):
            fd = os.open(parent, directory_flags)
            try:
                for name in names:
                    denied(lambda: os.open(name, os.O_RDONLY, dir_fd=fd))
                    denied(lambda: os.open(os.fsencode(name), os.O_RDONLY
                                           | os.O_NOFOLLOW, dir_fd=fd))
            finally:
                os.close(fd)
    """)


def test_installed_guard_ancestor_traversal_is_directory_only(synthetic_tree):
    _run_guard(synthetic_tree, """
        for ancestor in (retained, phase, scratch.parent):
            fd = os.open(ancestor, directory_flags)
            try:
                assert stat.S_ISDIR(os.fstat(fd).st_mode)
            finally:
                os.close(fd)
            for flags in (os.O_RDONLY, os.O_RDONLY | os.O_NOFOLLOW, os.O_DIRECTORY):
                denied(lambda: os.open(ancestor, flags))
        for unregistered in (legacy, sibling):
            denied(lambda: os.open(unregistered, directory_flags))
    """)


def test_installed_guard_symlinks_and_nofollow_fail_closed(synthetic_tree):
    _run_guard(synthetic_tree, """
        paths = (lane / "escape.bin", lane / "escape-dir/payload.bin",
                 source / "into-allowed.bin", source / "into-denied.bin",
                 root / "retained-link/phase/lane/payload.bin")
        for path in paths:
            denied(lambda: open(path, "rb"))
            denied(lambda: os.open(path, os.O_RDONLY))
            denied(lambda: os.open(path, os.O_RDONLY | os.O_NOFOLLOW),
                   (RuntimeError, OSError))
        for parent, name in ((lane, "escape.bin"), (source, "into-allowed.bin")):
            fd = os.open(parent, directory_flags)
            try:
                denied(lambda: os.open(name, os.O_RDONLY, dir_fd=fd))
                denied(lambda: os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd),
                       (RuntimeError, OSError))
            finally:
                os.close(fd)
    """)


def test_installed_guard_preserves_source_and_environment_io(synthetic_tree):
    _run_guard(synthetic_tree, """
        for outside in (source, environment, root / ".maturin-sibling"):
            with open(outside / "payload.bin", "rb") as stream:
                assert stream.read() == payload
            with open(outside / "new.bin", "wb") as stream:
                stream.write(payload)
            fd = os.open(outside, os.O_RDONLY | os.O_DIRECTORY)
            try:
                member = os.open("new.bin", os.O_RDONLY, dir_fd=fd)
                with os.fdopen(member, "rb") as stream:
                    assert stream.read() == payload
            finally:
                os.close(fd)
    """)


def test_installed_guard_blocks_socket_creation(synthetic_tree):
    _run_guard(synthetic_tree, """
        denied(lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM))
    """)


def test_installed_guard_attribution_is_thread_local_and_resets(synthetic_tree):
    _run_guard(synthetic_tree, """
        failures = []
        def worker():
            try:
                fd = os.open("payload.bin", os.O_RDONLY, dir_fd=parent)
                with os.fdopen(fd, "rb") as stream:
                    assert stream.read() == payload
            except BaseException as error:
                failures.append(error)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        try:
            assert entered.wait(5), "descriptor-relative open did not reach pause"
            denied(lambda: (legacy / "payload.bin").read_bytes())
        finally:
            release.set()
            thread.join(5)
        assert not thread.is_alive(), "descriptor-relative worker did not finish"
        assert not failures, repr(failures)
        denied(lambda: os.open("missing.bin", os.O_RDONLY, dir_fd=parent),
               (FileNotFoundError,))
        denied(lambda: (legacy / "payload.bin").read_bytes())
        assert (lane / "payload.bin").read_bytes() == payload
        os.close(parent)
    """, before_install="""
        parent = os.open(scratch, directory_flags)
        original_open = os.open
        entered, release = threading.Event(), threading.Event()

        # Pause after the guard attributes os.open, before its audit event fires.
        def paused_open(file, flags, mode=0o777, *, dir_fd=None):
            if file == "payload.bin" and dir_fd == parent:
                entered.set()
                assert release.wait(5), "descriptor-relative open was not released"
            return original_open(file, flags, mode, dir_fd=dir_fd)

        os.open = paused_open
    """)
