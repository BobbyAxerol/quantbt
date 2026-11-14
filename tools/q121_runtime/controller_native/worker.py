"""Pure tests, offline versions, exact staging and metadata-only native reads."""
import importlib.machinery
import json
from pathlib import Path
import subprocess
import sys

from .. import qualify as q
from ..dust164_candidate import stage, verify_candidate
from ..packet_a_source import no_runtime_io, IO_DENIALS
from ..packet_native.worker import pure
from .context import Context, TOOLCHAIN
from .register import verify


def candidate(context):
    value = verify_candidate(receipt_path=context.candidate, target=context.roots[2],
        wheel_directory=context.wheels, require_output_seal=True, python=context.python)
    actual = {str(p.relative_to(context.roots[2])) for p in context.roots[2].rglob("*") if p.is_file()}
    if actual != set(value["files"]):
        raise ValueError("unexpected staged member")
    return value


def surface(context):
    value = candidate(context)
    from .bootstrap import BootstrapGuard, FinanceGuard
    binding = json.loads((context.lane / "seal.json").read_bytes())["bootstrap_library"]
    guard = BootstrapGuard(binding["path"], binding["sha256"])
    finance = FinanceGuard()
    sys.setprofile(finance.profile)
    sys.addaudithook(guard.audit)
    try:
        import _quantbt_native as native
        import quantbt as core
        guard.close()
        from .surface import check_surface
        extensions = [Path(m.__file__).resolve() for n, m in sys.modules.items()
            if n.startswith("_quantbt_native") and getattr(m, "__file__", None)
            and any(m.__file__.endswith(s) for s in importlib.machinery.EXTENSION_SUFFIXES)]
        if len(extensions) != 1 or not extensions[0].is_relative_to(context.roots[2]):
            raise ValueError("one exact staged extension required")
        extension = extensions[0]
        if q.digest(extension) != value["files"].get(str(extension.relative_to(context.roots[2]))):
            raise ValueError("loaded extension hash mismatch")
        result = check_surface(native, core, core_origin=context.root / "src/quantbt/__init__.py",
                               audit_budget_v2=getattr(context, "audit_budget_v2", False))
    finally:
        sys.setprofile(None)
    if finance.denied or guard.denied or IO_DENIALS:
        raise ValueError("zero-account boundary denied operation")
    result.update(extension=str(extension), extension_sha256=q.digest(extension),
                  wheel_sha256=value["wheel_sha256"], financial_boundary_denials=finance.denied,
                  bootstrap_library_loads=guard.loads, bootstrap_closed=not guard.bootstrap)
    q.save(context.lane / "commands/surface/surface.json", result)
    return 0


def main():
    context = Context()
    verify(context)
    name = sys.argv[1]
    if name == "pure":
        return pure(context)
    if name == "toolchain":
        result = {name: subprocess.check_output([str(TOOLCHAIN / name), "--version"], text=True).strip()
                  for name in ("cargo", "rustc", "rustdoc")}
        q.save(context.lane / "commands/toolchain/versions.json", result)
        print(json.dumps(result, sort_keys=True))
        return 0
    if name == "stage":
        stage(context.lane / "commands/native-build/receipt.json", receipt_path=context.candidate,
            target=context.roots[2], wheel_directory=context.wheels, require_output_seal=True,
            python=context.python, scope="PACKET_B_COMPILED_BOUNDARY_NOT_FINANCIAL_PILOT")
        candidate(context)
        return 0
    if name == "surface":
        return surface(context)
    raise ValueError("unregistered worker")


if __name__ == "__main__":
    raise SystemExit(main())
