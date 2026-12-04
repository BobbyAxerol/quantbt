"""Packet B source-only lane using the existing bounded source/custody owner."""
from __future__ import annotations

import json
import os
from importlib.machinery import ModuleSpec
from pathlib import Path
import subprocess
import sys
from types import ModuleType

from . import packet_a_source as owner
from .night165_native import allocated

ROOT = Path(__file__).resolve().parents[2]
PHASE = ROOT / ".maturin/q121-16-6/attempt-001"
TESTS = (
    "tests/apf_q12114/test_joint_replay.py",
    "tests/q12116/test_remaining_preset_projection.py",
    "tests/q12116/test_independent_returns.py",
    "tests/q12116/test_independent_revisions_fx.py",
    "tests/apf_q12113/test_returns.py",
)
DEADLINE = 1794654229  # 2026-11-14 11:03:49 UTC, not the old night deadline.
PROTECTED = (
    "docs/upgrades/q121-16/PACKET_B_SOURCE_ADMISSION.md",
    "upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md",
    "upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md",
    ".maturin/q121-16-6/attempt-001/night-n03-04/visual/result.json",
    ".maturin/q121-16-6/attempt-001/night-n03-03/apf/summary.json",
    ".maturin/q121-16-5/attempt-001/native-wheel-packet-a-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl",
)


def configure(number):
    if type(number) is not int or not 1 <= number <= 9:
        raise ValueError("bounded explicit source successor number required")
    owner.LANE = PHASE / f"packet-b-source-{number:02d}"
    owner.SCRATCH = PHASE / "scratch" / f"packet-b-source-{number:02d}"
    owner.DEADLINE, owner.TESTS = DEADLINE, TESTS
    prior = [p for p in PHASE.glob("packet-b-source-*/commands/*/receipt.json")
             if not p.is_relative_to(owner.LANE)]
    cleanup = [p for p in PHASE.glob("packet-b-source-*/cleanup.json")
               if not p.is_relative_to(owner.LANE)]
    owner.PRIOR_COMMAND_SECONDS = sum(json.loads(p.read_bytes())["elapsed_seconds"] for p in (*prior, *cleanup))
    old_resources = owner.resources

    def resources():
        result = old_resources()
        retained = sum(allocated(p) for p in PHASE.glob("packet-b-source-*"))
        scratch = sum(allocated(p) for p in (PHASE/"scratch").glob("packet-b-source-*"))
        if retained > 32*1024**2 or scratch > 64*1024**2:
            raise RuntimeError("PACKET_B_CUMULATIVE_RETAINED_OR_SCRATCH_GUARD")
        return result | dict(packet_b_retained_bytes=retained, packet_b_scratch_bytes=scratch)

    owner.resources = resources


def seal():
    if owner.LANE.exists():
        raise ValueError("create-only Packet B seal; preserve previous lane")
    subprocess.run(["git", "check-ignore", "-q", str(owner.LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", *TESTS, "tests/apf_q12113/fixtures.py", "tests/q12115/test_domain_views.py",
        "tests/q12116/test_independent_support.py",
        "tools/q121_runtime/apf166_source.py", "tools/q121_runtime/packet_a_source.py",
        "tools/q121_runtime/apf166_cleanup.py",
        "tools/q121_runtime/night165_native.py", "tools/q121_runtime/campaign164_store.py",
        "tools/q121_runtime/qualify.py", "tools/q121_runtime/owner.py", "tools/q121_runtime/cleanup.py",
        "tools/check_module_architecture.py", "contracts/module_ownership.json", "pyproject.toml", "uv.lock",
        "README.md", "docs/diagnostics/APF_JOINT_REPLAY.md",
        "docs/upgrades/q121-16/PACKET_B_PRESET_INVENTORY.md",
        "docs/upgrades/q121-16/PACKET_B_COMPOSITION_AND_NEXT_ADMISSION.md",
        "docs/upgrades/q121-16/PACKET_B_FX_ACQUISITION_ADMISSION.md"],
        cwd=ROOT).decode().split("\0")
    paths = sorted({n for n in (*names, *PROTECTED) if n and (ROOT/n).is_file()})
    if any(not (ROOT/n).is_file() for n in PROTECTED):
        raise ValueError("missing protected source/archive/artifact")
    entry = dict(schema="quantbt.packet_b.source.v1", phase="Q121-16.6",
        started_utc="2026-11-14T10:03:49Z", deadline_utc="2026-11-14T11:03:49Z",
        base_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        pins={n: owner.digest(ROOT/n) for n in paths}, resources=owner.resources(),
        tests=list(TESTS), prior_command_seconds=owner.PRIOR_COMMAND_SECONDS,
        limits=dict(command_seconds=600, rss_bytes=512*1024**2, retained_bytes=32*1024**2,
                    scratch_bytes=64*1024**2),
        finance_native_optimizer_build_render_network_authorized=False)
    owner.save(owner.LANE/"entry.json", entry)
    return dict(status="SEALED_SOURCE_ONLY", pins=len(paths))


def main():
    action = sys.argv[1]
    if action == "worker":
        configure(int(os.environ["Q121_PACKET_B_SOURCE_LANE"]))
        # Cold module qualification is not a certificate for eager facade
        # initialization. Keep the actual submodules, not stand-in functions.
        for suffix in ("mode5", "mode5.diagnostics", "mode5.dossier", "optimization",
                       "metrics", "diagnostics", "viz"):
            name = "quantbt." + suffix
            module = ModuleType(name)
            module.__path__ = [str(ROOT / "src/quantbt" / suffix.replace(".", "/"))]
            module.__package__ = name
            module.__spec__ = ModuleSpec(name, loader=None, is_package=True)
            sys.modules[name] = module
        return owner.worker(sys.argv[2])
    number = int(sys.argv[2])
    configure(number)
    if action == "seal":
        result = seal()
    elif action == "cleanup":
        result = owner.cleanup()
    elif action in {"pure", "architecture"}:
        os.environ["Q121_PACKET_B_SOURCE_LANE"] = str(number)
        result = owner.command(action, worker_module="tools.q121_runtime.apf166_source")
    else:
        raise ValueError("explicit source-only action required")
    print(json.dumps(result, sort_keys=True))
    return int(bool(result.get("returncode") or result.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
