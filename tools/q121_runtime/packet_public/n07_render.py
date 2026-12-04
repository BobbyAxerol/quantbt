"""Exercise the real cold renderer on authored trees, not native outcomes."""
from ..campaign164_store import json_bytes
from ..limited165.combined_output import metadata_values
from .n07_audit import audit
from .n07_getters import result
from .requests import build


def summary(case, *, variant="literal", retention="audit"):
    from quantbt.backends.financial_observations import FinancialObservationHistory
    from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult
    request = build(case, variant=variant, retention=retention)
    value = result(case, variant=variant, retention=retention)
    audit(case, value, variant=variant, retention=retention, request=request)
    metadata = metadata_values(request)
    plan = request.financial.order_bundle.business_response_plan
    metadata.update(business_response_schema=None if plan is None else 1,
        business_response_fidelity=None if plan is None else plan.fidelity,
        report_frontier_schema=None if plan is None else 1)
    history = FinancialObservationHistory(buffers=value.observation_history.buffers,
                                         header=value.observation_history.header)
    public = NativeFinancialReplayResult(value.native, metadata, history)
    report = public.summary()
    raw = json_bytes(report)
    return report, raw, dict(case=case, variant=variant, retention=retention,
        source="CURRENT_PRODUCTION_RENDERER_AUTHORED_SYNTHETIC_INPUT",
        native_measured=False, financial_json_bytes=len(raw), financial_json_cap_bytes=256*1024,
        financial_json_disposition="FITS_THIS_SYNTHETIC_TREE" if len(raw) <= 256*1024
                                   else "OVERFLOW_THIS_SYNTHETIC_TREE",
        whole_public_result_bound="NOT_CERTIFIED", native_execution_authorized=False)
