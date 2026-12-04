"""Pinned contract-only source imports; never account execution or native code."""
from hashlib import sha256
from importlib.machinery import ModuleSpec
from pathlib import Path
import sys

from ..cold164.boundary import ColdBoundary, forbidden

PACKAGES = frozenset({"quantbt", "quantbt.core", "quantbt.contracts"})
MODULES = frozenset("quantbt.core." + n for n in (
    "order_business",
    "carry", "financial_replay", "financial_observations", "financial_transport", "product_lifecycle",
    "risk", "order_execution", "order_execution_rules", "order_recorded", "order_algorithms",
    "liquidity_execution", "package_execution", "package_events", "order_risk_observations",
    "_package_compatibility", "_order_algorithm_compatibility",
)) | frozenset("quantbt.contracts." + n for n in ("_shared", "numeric", "compatibility"))


class RequestBoundary(ColdBoundary):
    def __init__(self, root: Path):
        super().__init__()
        self.root = root.resolve(strict=True)
        self.pins = {n: sha256(self.path(n).read_bytes()).hexdigest() for n in MODULES}

    def path(self, name):
        p = self.root / "src" / name.replace(".", "/")
        p = p.with_suffix(".py") if name in MODULES else p
        if p.is_symlink() or p.resolve(strict=True) != p:
            self.deny("contract source path differs: " + name)
        return p

    def denied(self, name):
        return forbidden(name) and name not in PACKAGES | MODULES or name == "numba" or name.startswith("numba.")

    def find_spec(self, fullname, path=None, target=None):
        if self.denied(fullname):
            self.deny(fullname)
        if fullname in PACKAGES:
            spec = ModuleSpec(fullname, loader=None, is_package=True)
            spec.submodule_search_locations = [str(self.path(fullname))]
            return spec
        return None

    def inspect(self):
        for name, module in tuple(sys.modules.items()):
            if self.denied(name):
                self.deny("already loaded: " + name)
            if name in MODULES and (getattr(module, "__file__", None) != str(self.path(name))
                    or sha256(self.path(name).read_bytes()).hexdigest() != self.pins[name]):
                self.deny("contract origin/hash differs: " + name)
            if name in PACKAGES and (getattr(module, "__file__", None) is not None
                    or list(getattr(module, "__path__", ())) != [str(self.path(name))]):
                self.deny("eager package startup/path differs: " + name)

    def audit(self, event, args):
        if event == "import":
            if args and self.denied(args[0]):
                self.deny(args[0])
            return
        super().audit(event, args)

    def report(self):
        self.inspect()
        return dict(status="PASS_CONTRACT_ONLY_BOUNDARY" if not self.violations else "FAIL_RETAINED",
            violations=list(self.violations), native_execution_authorized=False,
            loaded_source_modules={n: self.pins[n] for n in sorted(MODULES) if n in sys.modules},
            package_startup="NAMESPACE_ONLY_NO_INIT")
