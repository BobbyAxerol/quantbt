"""Deny native imports, execution calls and networking before cold collection."""
from __future__ import annotations

import importlib.abc
import importlib.machinery
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
BLOCKED_MODULES = ("_quantbt_native", "quantbt_native")
BLOCKED_CALLS = {
    "simulate", "run_financial_account_v1", "run_financial_replay",
    "execute", "restore", "run", "_engine_units", "_engine_pct_equity",
    "_engine_dca_ladder", "_engine_portfolio", "_engine_event_v1",
}
BLOCKED_CLASSES = {"FinancialReplayRequest", "FinancialExecutionRequestV1",
                   "QuantBTEndpoint", "BacktestEngine", "MultiSymbolPortfolio"}
STATE = {"denied_imports": [], "denied_calls": [], "denied_io": []}


def forbidden_module(name):
    return any(name == prefix or name.startswith(prefix + ".")
               for prefix in BLOCKED_MODULES)


def forbidden_constructor(name, instance):
    owner = type(instance)
    return (name in {"__init__", "__post_init__"}
            and owner.__name__ in BLOCKED_CLASSES
            and owner.__module__.startswith("quantbt"))


class PinnedSource(importlib.machinery.SourceFileLoader):
    def __init__(self, name, path, pins):
        super().__init__(name, path)
        self.pins = pins

    def get_code(self, fullname):
        path = Path(self.get_filename(fullname)).resolve()
        source = self.get_data(str(path))
        if hashlib.sha256(source).hexdigest() != self.pins.get(str(path.relative_to(ROOT))):
            raise RuntimeError("source is not pinned before import execution")
        return self.source_to_code(source, str(path))


class NativeDeny(importlib.abc.MetaPathFinder):
    def __init__(self, pins):
        self.pins = pins

    def find_spec(self, fullname, path=None, target=None):
        if forbidden_module(fullname):
            STATE["denied_imports"].append(fullname)
            raise RuntimeError("Q121165_COLD_NATIVE_OR_ENDPOINT_IMPORT_DENIED")
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        if spec is not None and spec.origin:
            source = Path(spec.origin).resolve()
            roots = (ROOT / "src/quantbt", ROOT / "tools/q121_runtime",
                     ROOT / "tests/liquidity_q121165")
            if any(source.is_relative_to(folder) for folder in roots):
                if source.suffix != ".py" or str(source.relative_to(ROOT)) not in self.pins:
                    raise RuntimeError("non-source or unpinned project module denied before import")
                spec.loader = PinnedSource(fullname, str(source), self.pins)
                return spec
        return None


def audit(event, args):
    if event == "import" and args and forbidden_module(args[0]):
        STATE["denied_imports"].append(args[0])
        raise RuntimeError("Q121165_COLD_NATIVE_OR_ENDPOINT_IMPORT_DENIED")
    if event in {"socket.connect", "socket.getaddrinfo", "subprocess.Popen",
                 "os.system", "os.posix_spawn"}:
        STATE["denied_io"].append(event)
        raise RuntimeError("Q121165_COLD_IO_DENIED")


def profile(frame, event, arg):
    if event != "call":
        return
    code = frame.f_code
    filename = code.co_filename
    name = code.co_name
    qualified = code.co_qualname
    instance = frame.f_locals.get("self")
    is_factory = forbidden_constructor(name, instance)
    if (is_factory
            or filename.startswith(str(ROOT / "src/quantbt"))
            and (name in BLOCKED_CALLS or name.startswith("_engine_"))):
        STATE["denied_calls"].append(qualified)
        raise RuntimeError("Q121165_COLD_EXECUTION_CALL_DENIED")


def install(pins):
    if any(forbidden_module(name) for name in sys.modules):
        raise RuntimeError("native/endpoint was already imported before cold guard")
    sys.meta_path.insert(0, NativeDeny(pins))
    sys.addaudithook(audit)
    sys.setprofile(profile)


def snapshot(pins):
    bad = [name for name in sys.modules if forbidden_module(name)]
    if bad or any(STATE.values()):
        raise RuntimeError("cold import/call/IO boundary violated")
    origins = {}
    for name, module in sorted(sys.modules.items()):
        if name.startswith("quantbt"):
            origin = getattr(module, "__file__", None)
            if origin is not None:
                path = Path(origin).resolve()
                if not path.is_relative_to(ROOT / "src/quantbt"):
                    raise RuntimeError("stale or unexpected core module origin")
                relative = str(path.relative_to(ROOT))
                if (relative not in pins
                        or hashlib.sha256(path.read_bytes()).hexdigest() != pins[relative]):
                    raise RuntimeError("imported core source is outside exact entry pins")
                origins[name] = relative
    return {"native_imports": 0, "financial_calls": 0, "network_attempts": 0,
            "denied_operations": dict(STATE), "core_origins": origins,
            "endpoint_module_definitions_loaded": "quantbt.endpoint" in sys.modules,
            "endpoint_instances_constructed": 0}
