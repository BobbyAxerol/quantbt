"""Cold public fill-replay adapter for the explicit native-currency contract."""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping
import json

from ..core.financial_replay import FinancialReplayRequest, run_financial_replay
from ._risk_reporting import risk_configuration_json


@dataclass(frozen=True, slots=True)
class NativeFinancialReplayResult:
    native: Any
    metadata: Mapping[str, Any]

    @property
    def nav(self):
        return self.native.nav

    def summary(self):
        report = {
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
        if self.metadata.get("product_schema") is not None:
            valid = self.native.product_risk_valid.tolist()
            report.update({
                "product_status": list(self.native.product_status),
                "product_profile_metadata": self.native.product_profile_metadata.reshape(-1, 9).tolist(),
                "product_profile_strike": self.native.product_profile_strike.tolist(),
                "instrument_units": [list(row) for row in self.metadata["instrument_units"]],
                "product_risk_as_of": self.native.product_risk_as_of,
                "product_risk_event_id": self.native.product_risk_event_id,
                "product_risk_base_nav": self.native.product_risk_base_nav,
                "product_pending_claims": self.native.product_pending_claims.reshape(-1, 8).tolist(),
                "product_risk_metadata": self.native.product_risk_metadata.reshape(-1, 3).tolist(),
                "product_risk_values": [[float(v) if ok else None for v in row]
                    for row, ok in zip(self.native.product_risk_values.reshape(-1, 2), valid, strict=True)],
                "product_risk_valid": valid,
                "product_scenario_ids": self.native.product_scenario_ids.tolist(),
                "product_scenario_nav": [float(v) if ok else None for v, ok in zip(
                    self.native.product_scenario_values, self.native.product_scenario_valid, strict=True)],
                "product_basis_keys": self.native.product_basis_keys.reshape(-1, 2).tolist(),
                "product_trade_basis": self.native.product_trade_basis.tolist(),
            })
        if self.metadata.get("risk_schema") is not None:
            report["risk"] = self.native.risk_summary()
            report["risk_configuration"] = json.loads(self.metadata["risk_configuration_json"])
        return report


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
        "product_schema": None if request.product_bundle is None else request.product_bundle.schema_version,
        "risk_schema": None if request.risk_request is None else request.risk_request.schema_version,
        "risk_execution_status": "NOT_REQUESTED" if request.risk_request is None else "PLANNING_ONLY_EXECUTION_INTEGRATION_PENDING",
        "risk_configuration_json": risk_configuration_json(request),
        "instrument_units": tuple((i, d.settlement, d.quantity_quantum, d.multiplier, d.product, d.price_domain)
            for i, d in enumerate(request.instruments)),
        "correction_policy": ("retain_observed_v1" if request.product_bundle is not None
            else None if request.carry_bundle is None else request.carry_bundle.correction_policy),
        "performance_status": "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
    }))
