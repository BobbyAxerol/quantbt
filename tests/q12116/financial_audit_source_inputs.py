"""Resolve the original audit source pins without the host-only lane archives."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures/financial_audit_source"
FOUNDATION_BASE = "914a37aa0d30477a242904f6c6adaded46d32b4a"
FOUNDATION_SOURCE = "0a0102ed6fbdecdd3627022f6b0f4d59d6cc5db4"
TRACE_COUNT_SOURCE = "4b3240bb0396fc9031e4749ee490968bed668116"
PREIMAGE_PINS = {
    "foundation": (
        FOUNDATION_BASE,
        "e31f9226c0115e2258cb879238da8f247e0a70ac741fc85b87ec225ed0d5cb72",
    ),
    "bridge": (
        FOUNDATION_SOURCE,
        "65723a3aae70f5ab3fb5dfe49e9e099b1898e20601d2cf6ae3c41101052d1e84",
    ),
    "public": (
        "dfb93eed4e292bcf3e043dedd6ec1cdad76e3e05",
        "e7daa3b0dfb90f3cc4a23bf38e3f2d9e5878f753127f2288528a998b70e07f7d",
    ),
}


def fixture_bytes(name, digest):
    raw = (FIXTURES / name).read_bytes()
    assert sha256(raw).hexdigest() == digest, name
    return raw


def committed_source(commit, name):
    return subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=ROOT)


def _preimage(commit, name, digest):
    raw = committed_source(commit, name)
    if name == "upgrade/implement.md":
        # All three original images include the same two owner-edit bytes.
        offset = 2_129_166
        raw = raw[:offset] + b"x " + raw[offset:]
    assert sha256(raw).hexdigest() == digest, name
    return raw


def preimage(lane, name):
    commit, digest = PREIMAGE_PINS[lane]
    expected = json.loads(fixture_bytes(f"{lane}_preimages.json", digest))
    return _preimage(commit, name, expected[name])


def verified_preimages(lane):
    commit, digest = PREIMAGE_PINS[lane]
    expected = json.loads(fixture_bytes(f"{lane}_preimages.json", digest))
    return {name: _preimage(commit, name, sha) for name, sha in expected.items()}
