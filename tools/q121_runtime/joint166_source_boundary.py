"""Source-only execution import denial, independent of per-call profiling cost."""
from importlib.abc import MetaPathFinder
import sys

ROOTS = ("quantbt.backtester", "quantbt.portfolio", "quantbt.endpoint", "quantbt.engines",
         "quantbt.core.engine", "quantbt.walkforward", "quantbt.backends", "quantbt.optimization")


def execution_name(name):
    return any(name == root or name.startswith(root+".") for root in ROOTS)


class SourceExecutionBoundary(MetaPathFinder):
    def __init__(self):
        self.denied = []

    def find_spec(self, fullname, path=None, target=None):
        if execution_name(fullname):
            self.denied.append(fullname)
            raise RuntimeError("LONG_INPUT_EXECUTION_IMPORT_DENIED: "+fullname)
        return None

    def verify_loaded(self, modules=None):
        modules = sys.modules if modules is None else modules
        for name, module in tuple(modules.items()):
            if execution_name(name) and getattr(module, "__file__", None) is not None:
                raise ValueError("execution module loaded in source producer: "+name)
