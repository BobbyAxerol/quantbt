"""Cold execution denial with per-code CPython monitoring, not an OS sandbox."""
import sys
from pathlib import Path


class ExecutionDeny:
    """Disable safe entry sites once; forbidden sites remain armed on every call."""
    def __init__(self, root, *, tool_id=3):
        self.core = str(Path(root).resolve() / "src/quantbt") + "/"
        self.tool_id = tool_id
        self.inspected = self.disabled = 0
        self.denied = []
        self.active = False

    def forbidden(self, code):
        return code.co_filename.startswith(self.core) and (
            code.co_name in {"simulate", "run_financial_replay", "native_financial_module", "execute", "restore"}
            or code.co_name.startswith("_engine_")
            or code.co_name == "__init__" and code.co_qualname.endswith("QuantBTEndpoint.__init__"))

    def callback(self, code, offset):
        self.inspected += 1
        dynamic = code.co_filename.startswith(self.core) and code.co_name == "__init__"
        endpoint = dynamic and type(sys._getframe(1).f_locals.get("self")).__name__ == "QuantBTEndpoint"
        if self.forbidden(code) or endpoint:
            self.denied.append((code.co_filename, code.co_qualname))
            raise RuntimeError("ACCOUNT_OR_ENDPOINT_EXECUTION_FORBIDDEN")
        if dynamic:
            return None
        self.disabled += 1
        return sys.monitoring.DISABLE

    def throw_callback(self, code, offset, exception):
        self.inspected += 1
        dynamic = code.co_filename.startswith(self.core) and code.co_name == "__init__"
        endpoint = dynamic and type(sys._getframe(1).f_locals.get("self")).__name__ == "QuantBTEndpoint"
        if self.forbidden(code) or endpoint:
            self.denied.append((code.co_filename, code.co_qualname))
            raise RuntimeError("ACCOUNT_OR_ENDPOINT_EXECUTION_FORBIDDEN")

    def install(self):
        monitoring = getattr(sys, "monitoring", None)
        if monitoring is None or monitoring.get_tool(self.tool_id) is not None:
            raise RuntimeError("COLD_MONITORING_UNAVAILABLE_OR_BUSY")
        monitoring.use_tool_id(self.tool_id, "quantbt_q121165_cold")
        self.events = monitoring.events.PY_START | monitoring.events.PY_RESUME | monitoring.events.PY_THROW
        try:
            monitoring.register_callback(self.tool_id, monitoring.events.PY_START, self.callback)
            monitoring.register_callback(self.tool_id, monitoring.events.PY_RESUME, self.callback)
            monitoring.register_callback(self.tool_id, monitoring.events.PY_THROW, self.throw_callback)
            # DISABLE survives tool-ID reuse. Rearm sites before a new scope;
            # CPython exposes this process-wide, not per tool.
            monitoring.restart_events()
            monitoring.set_events(self.tool_id, self.events)
        except BaseException:
            monitoring.set_events(self.tool_id, 0)
            for event in (monitoring.events.PY_START, monitoring.events.PY_RESUME, monitoring.events.PY_THROW):
                monitoring.register_callback(self.tool_id, event, None)
            monitoring.free_tool_id(self.tool_id)
            raise
        self.active = True
        return self

    def close(self):
        if self.active:
            monitoring = sys.monitoring
            monitoring.set_events(self.tool_id, 0)
            for event in (monitoring.events.PY_START, monitoring.events.PY_RESUME, monitoring.events.PY_THROW):
                monitoring.register_callback(self.tool_id, event, None)
            monitoring.free_tool_id(self.tool_id)
            self.active = False

    def snapshot(self):
        if not self.active or sys.monitoring.get_events(self.tool_id) != self.events:
            raise RuntimeError("COLD_GUARD_NOT_ACTIVE")
        return dict(mode="CPYTHON_ENTRY_MONITOR_DISABLE_SAFE_SITES", inspected=self.inspected,
                    safe_site_disables=self.disabled, denied=list(self.denied), native_calls=0)
