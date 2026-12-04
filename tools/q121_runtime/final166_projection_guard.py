"""Authorize one exact canonical retained-marks projection, not new metrics."""
import numpy as np


def projection_guard(result,denied):
    from quantbt.viz.domain_account import account_panels
    from quantbt.viz.domain_data import clock_ns,numeric
    from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
    from .visual166_runtime import no_render_calls
    times,values = clock_ns(result.equity.index),numeric(result.equity)
    finite = np.isfinite(values)
    expected_times = np.r_[times[0],times[finite]]
    expected_values = np.r_[result.initial_capital,values[finite]]
    fallback = no_render_calls(denied)
    permitted = []
    def guard(frame,event,arg):
        if event == "call" and frame.f_code is scan_ordered_mark_depth.__code__:
            caller = frame.f_back
            valid = (caller is not None and caller.f_code is account_panels.__code__
                and np.array_equal(frame.f_locals.get("times_ns"),expected_times)
                and np.array_equal(frame.f_locals.get("equity"),expected_values))
            if valid:
                permitted.append("EXACT_ACCOUNT_PANELS_RETAINED_OPENING_AND_FINITE_MARKS")
                return
        return fallback(frame,event,arg)
    return guard,permitted
