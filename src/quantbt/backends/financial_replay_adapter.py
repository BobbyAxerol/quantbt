"""Cold public fill-replay adapter for the explicit native-currency contract."""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from ..core.financial_replay import FinancialReplayRequest, run_financial_replay


@dataclass(frozen=True, slots=True)
class NativeFinancialReplayResult:
    native: Any
    metadata: Mapping[str, Any]

    @property
    def nav(self):
        return self.native.nav

    def summary(self):
        return {
            "financial_contract": "native_currency_v1",
            "nav": self.native.nav,
            "collateral_adjusted_value": self.native.collateral_adjusted_value,
            "financial_status": self.native.status,
            "lifecycle_status": self.native.lifecycle_status,
            "carry_events": self.native.carry_visited,
            "carry_shortfalls": self.native.carry_shortfalls,
            "carry_rejected": self.native.carry_rejected,
            "outstanding": list(self.native.carry_outstanding),
            "performance_status": "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
        }


def run_native_financial_replay(request, *, report_level):
    if not isinstance(request, FinancialReplayRequest):
        raise TypeError("financial_request must be FinancialReplayRequest")
    if request.retention != report_level:
        raise ValueError("financial_request.retention must match endpoint report_level")
    native = run_financial_replay(request)
    return NativeFinancialReplayResult(native, MappingProxyType({
        "engine_id": "native_currency_financial_events_v1",
        "financial_contract": "native_currency_v1",
        "backend": "rust",
        "matching_certified": False,
        "bar_clock": "NOT_APPLICABLE_EXPLICIT_ECONOMIC_EVENTS",
        "retention": request.retention,
        "carry_schema": None if request.carry_bundle is None else request.carry_bundle.schema_version,
        "correction_policy": None if request.carry_bundle is None else request.carry_bundle.correction_policy,
        "performance_status": "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
    }))
