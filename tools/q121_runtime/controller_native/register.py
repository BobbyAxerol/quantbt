"""Create-only source/toolchain and offline dependency custody."""
import json
from pathlib import Path
import subprocess
import time
import tomllib

from .. import qualify as q
from .context import Context, DEADLINE, ORDER, START, TESTS, WITNESSES, LIBPYTHON, TOOLCHAIN, resources


def verify(context):
    value = json.loads((context.lane / "seal.json").read_bytes())
    if (value["grant"] != json.loads((context.lane / "grant.json").read_bytes())
            or value["grant"]["started_at"] != START or value["grant"]["deadline"] != DEADLINE
            or value["grant"]["python_financial_calls_authorized"] != 0
            or value["commands"] != {name: context.command(name) for name in ORDER}):
        raise ValueError("CONTROLLER_GRANT_OR_COMMAND_CHANGED")
    for name, expected in value["pins"].items():
        path = context.root / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != expected:
            raise ValueError("CONTROLLER_SOURCE_PIN_CHANGED: " + name)
    for name, expected in value["absolute_pins"].items():
        if q.digest(Path(name)) != expected:
            raise ValueError("CONTROLLER_TOOLCHAIN_OR_CACHE_CHANGED: " + name)
    return value


def seal(context=None):
    context = Context() if context is None else context
    if context.lane.exists() or context.lane.is_symlink() or time.time() + 60 >= DEADLINE:
        raise ValueError("fresh lane and unexpired grant required")
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))],
                   cwd=context.root, check=True)
    prior = context.root / ".maturin/q121-16-6/attempt-001/packet-b-grid-source-02/entry.json"
    pins = dict(json.loads(prior.read_bytes())["pins"])
    for name, expected in pins.items():
        if q.digest(context.root / name) != expected:
            raise ValueError("prior source changed: " + name)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "pyproject.toml", "contracts/module_ownership.json",
        "docs/upgrades/q121-16/PACKET_B_CONTROLLER_NATIVE_ADMISSION.md"], cwd=context.root).decode().split("\0")
    for name in filter(None, names):
        pins[name] = q.digest(context.root / name)
    pins[str(prior.relative_to(context.root))] = q.digest(prior)
    absolute = {str(path): q.digest(path) for path in
                (TOOLCHAIN / "cargo", TOOLCHAIN / "rustc", TOOLCHAIN / "rustdoc", LIBPYTHON,
                 Path(context.python).resolve())}
    cache = Path.home() / ".cargo/registry/cache"
    dependencies = []
    for package in tomllib.loads((context.root / "rust/Cargo.lock").read_text())["package"]:
        if not package.get("source", "").startswith("registry+"):
            continue
        matches = list(cache.glob(f"*/{package['name']}-{package['version']}.crate"))
        if len(matches) > 1 or (matches and q.digest(matches[0]) != package["checksum"]):
            raise ValueError("offline crate ambiguous/mismatched: " + package["name"])
        if matches:
            absolute[str(matches[0])] = package["checksum"]
        dependencies.append(dict(name=package["name"], version=package["version"], checksum=package["checksum"],
            cached=bool(matches), applicability="LINUX_SELECTED_TARGETS_ENFORCED_BY_CARGO_OFFLINE"))
    context.lane.mkdir(parents=True, exist_ok=False)
    grant = dict(owner_approved=True, started_at=START, deadline=DEADLINE, command_seconds=1800,
                 wall_seconds=2700, python_financial_calls_authorized=0, automatic_retry=False)
    q.save(context.lane / "grant.json", grant)
    value = dict(schema="quantbt.controller.native_seal.v1", pins=pins, absolute_pins=absolute,
        grant=grant, commands={name: context.command(name) for name in ORDER},
        tests=list(TESTS), rust_witnesses=list(WITNESSES), offline_dependencies=dependencies,
        scratch_inventory=[str(p.relative_to(context.root)) for p in context.roots],
        resources=resources(context, entry=True))
    q.save(context.lane / "seal.json", value)
    verify(context)
    return dict(status="SEALED_NOT_EXECUTED", pins=len(pins), offline_dependencies=len(dependencies))


if __name__ == "__main__":
    print(json.dumps(seal(), sort_keys=True))
