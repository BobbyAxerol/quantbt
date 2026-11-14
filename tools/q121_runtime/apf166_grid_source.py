"""Prospectively bounded Packet B grid/coordinator cold qualification."""
from importlib.machinery import ModuleSpec
import json
import os
from pathlib import Path
import subprocess
import sys
from types import ModuleType

from . import packet_a_source as owner

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / ".maturin/q121-16-6/attempt-001"
LANE = BASE / "packet-b-grid-source-01"
TESTS = (
    "tests/q12116/test_ta_grid_profile.py",
    "tests/q12116/test_joint_coordinator.py",
    "tests/q12116/test_joint_fx_binding.py",
    "tests/q12116/test_joint_visual_inputs.py",
    "tests/q12116/test_joint_funding_inputs.py",
)
PROTECTED = (
    "docs/upgrades/q121-16/PACKET_B_GRID_SOURCE_ADMISSION.md",
    "docs/upgrades/q121-16/PACKET_B_FUNDING_AND_TA_CONTRACT.md",
    "upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md",
    "upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md",
    ".maturin/q121-16-6/attempt-001/packet-b-fx-f1-01/reference-pack.json",
    ".maturin/q121-16-6/attempt-001/packet-b-fx-f1-01/cold-admission-v3.json",
    ".maturin/q121-16-6/attempt-001/packet-b-native-schedules-02/schedules.json",
    ".maturin/q121-16-5/attempt-001/native-wheel-packet-a-v1/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl",
)


def configure(number=1):
    global LANE
    if type(number) is not int or not 1 <= number <= 3:
        raise ValueError("bounded explicit source tranche required")
    LANE = BASE / f"packet-b-grid-source-{number:02d}"
    owner.LANE, owner.SCRATCH = LANE, LANE / "scratch"
    owner.DEADLINE = 1794661873  # 2026-11-14 13:11:13 UTC.
    owner.TESTS = TESTS
    if number > 1:
        owner.TESTS += ("tests/q12116/test_ta_controller_contract.py",
                        "tests/test_q121_financial_transport_contract.py")
    owner.PRIOR_COMMAND_SECONDS = sum(json.loads(p.read_bytes())["elapsed_seconds"]
        for p in BASE.glob("packet-b-grid-source-*/commands/*/receipt.json")
        if not p.is_relative_to(LANE))


def seal():
    if LANE.exists():
        raise ValueError("create-only source seal")
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", *owner.TESTS, "tools/q121_runtime", "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    paths = sorted({p for p in (*names, *PROTECTED) if p and (ROOT/p).is_file()})
    if LANE.name.endswith("01"):
        paths = [p for p in paths if p != "src/quantbt/core/order_bar_controller.py"]
    if any(not (ROOT/p).is_file() for p in (*owner.TESTS, *PROTECTED)):
        raise ValueError("required source/input missing")
    owner.save(LANE / "entry.json", dict(schema="quantbt.packet_b.grid_source.v1",
        base_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        pins={p: owner.digest(ROOT/p) for p in paths}, resources=owner.resources(), tests=owner.TESTS,
        started_utc="2026-11-14T12:11:13Z", deadline_utc="2026-11-14T13:11:13Z",
        limits=dict(wall_seconds=3600, command_seconds=600, rss_bytes=512*1024**2,
                    retained_bytes=32*1024**2, scratch_bytes=64*1024**2),
        finance_native_build_render_network_authorized=False))
    return dict(status="SEALED_SOURCE_ONLY", protected_pins=len(paths))


def main():
    action = sys.argv[1]
    configure(int(os.environ.get("Q121_GRID_TRANCHE", "1")) if action == "worker" else
              int(sys.argv[-1]) if sys.argv[-1].isdigit() else 1)
    if action == "worker":
        for suffix in ("viz", "diagnostics", "diagnostics.apf", "mode5", "mode5.diagnostics",
                       "mode5.dossier", "optimization", "metrics"):
            name = "quantbt." + suffix
            module = ModuleType(name)
            module.__path__ = [str(ROOT/"src/quantbt"/suffix.replace(".", "/"))]
            module.__package__ = name
            module.__spec__ = ModuleSpec(name, loader=None, is_package=True)
            sys.modules[name] = module
        return owner.worker(sys.argv[2])
    if action in {"pure", "architecture"}:
        os.environ["Q121_GRID_TRANCHE"] = LANE.name.rsplit("-", 1)[1]
    result = seal() if action == "seal" else owner.cleanup() if action == "cleanup" else owner.command(
        action, worker_module="tools.q121_runtime.apf166_grid_source")
    print(json.dumps(result, sort_keys=True))
    return int(bool(result.get("returncode") or result.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
