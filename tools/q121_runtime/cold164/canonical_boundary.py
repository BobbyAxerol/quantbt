"""Exact source-module APF allowance; no package startup or account authority."""
from hashlib import sha256
from importlib.machinery import ModuleSpec, SourceFileLoader
from pathlib import Path
import sys

from .boundary import ColdBoundary, forbidden

PACKAGES = frozenset({"quantbt", "quantbt.diagnostics", "quantbt.diagnostics.apf",
    "quantbt.metrics", "quantbt.metrics.reporting", "quantbt.mode5",
    "quantbt.mode5.dossier", "quantbt.mode5.diagnostics"})
MODULES = frozenset({"quantbt.diagnostics.apf." + n for n in (
    "contracts", "errors", "normalization", "normalization_inputs", "normalization_boundaries")}) | frozenset({
    "quantbt.metrics.reporting.flow_units", "quantbt.metrics.reporting.drawdown",
    "quantbt.metrics.reporting.snapshots", "quantbt.metrics.report_contracts",
    "quantbt.metrics.reporting.account", "quantbt.metrics.reporting.inputs",
    "quantbt.metrics.reporting.results", "quantbt.mode5.dossier.records",
    "quantbt.mode5.diagnostics.identity"})


class CanonicalColdBoundary(ColdBoundary):
    def __init__(self, repo: Path):
        super().__init__()
        self.repo = Path(repo).resolve(strict=True)
        self.source = self.repo / "src"
        self.pins = {name: sha256(self.path(name).read_bytes()).hexdigest() for name in MODULES}

    def path(self, name):
        path = self.source.joinpath(*name.split("."))
        if name in MODULES:
            path = path.with_suffix(".py")
        if path.is_symlink() or path.resolve(strict=True) != path:
            self.deny("source path differs: " + name)
        return path

    def denied(self, name):
        return (forbidden(name) and name not in PACKAGES | MODULES
                or name == "numba" or name.startswith("numba."))

    def find_spec(self, fullname, path=None, target=None):
        if self.denied(fullname):
            self.deny(fullname)
        if fullname in PACKAGES:
            spec = ModuleSpec(fullname, loader=None, is_package=True)
            spec.submodule_search_locations = [str(self.path(fullname))]
            return spec
        if fullname in MODULES:
            source = self.path(fullname)
            if sha256(source.read_bytes()).hexdigest() != self.pins[fullname]:
                self.deny("source changed: " + fullname)
            return ModuleSpec(fullname, SourceFileLoader(fullname, str(source)), origin=str(source))
        return None

    def inspect(self):
        for name, module in tuple(sys.modules.items()):
            if self.denied(name):
                self.deny("already loaded: " + name)
            if name in MODULES:
                origin = getattr(module, "__file__", None) or getattr(getattr(module, "__spec__", None), "origin", None)
                if (origin != str(self.path(name))
                        or sha256(self.path(name).read_bytes()).hexdigest() != self.pins[name]):
                    self.deny("loaded source origin/hash differs: " + name)
            if name in PACKAGES and (getattr(module, "__file__", None) is not None
                    or list(getattr(module, "__path__", ())) != [str(self.path(name))]):
                self.deny("package startup/path not authorized: " + name)

    def audit(self, event, args):
        if event == "import":
            if args and self.denied(args[0]):
                self.deny(args[0])
            return
        super().audit(event, args)

    def report(self):
        self.inspect()
        return dict(status="PASS_SOURCE_CANONICAL_COLD_BOUNDARY" if not self.violations else "FAIL_RETAINED",
                    violations=list(self.violations), native_finance_authorized=False,
                    namespace_packages_without_init=sorted(name for name in PACKAGES if name in sys.modules),
                    concrete_source_modules={name: dict(path=str(self.path(name)), sha256=self.pins[name])
                                             for name in sorted(MODULES) if name in sys.modules},
                    installed_consumer_proof=False)
