"""Cold public fill-replay adapter for the explicit native-currency contract."""
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, TYPE_CHECKING
import json

from ..core.financial_replay import FinancialReplayRequest, run_financial_replay
from ._risk_reporting import risk_configuration_json

if TYPE_CHECKING:
    from .financial_observations import FinancialObservationHistory


@dataclass(frozen=True, slots=True)
class NativeFinancialReplayResult:
    native: Any
    metadata: Mapping[str, Any]
    observation_history: "FinancialObservationHistory | None" = None

    def with_outcome_history(self, *previous_results):
        """Join certified prior native facts for imported carry-in lifetime metrics."""
        from ..core.financial_outcome_history import with_financial_outcome_history
        return with_financial_outcome_history(self, previous_results)

    def with_action_history(self, *previous_results):
        """Attach complete prior physical-owner actions without financial replay."""
        from ..core.financial_action_history import with_financial_action_history
        return with_financial_action_history(self, previous_results)

    def with_action_fx_basis(self,original_request,*,policy=None):
        """Attach qualified original FX fixings to the same native action view."""
        from ..core.financial_action_fx import with_action_fx_basis
        return with_action_fx_basis(self,original_request,policy=policy)

    def closed_outcomes(self, *, start_ns=None, end_ns=None):
        """Closed net episodes/actions, or lifetime-cost episodes in an explicit interval."""
        if start_ns is None and end_ns is None:
            from ._financial_outcome_reporting import financial_completed_outcome_metrics
            return financial_completed_outcome_metrics(self)
        from ..core.financial_outcome_scope import financial_outcomes_in_scope
        return financial_outcomes_in_scope(self,start_ns=start_ns,end_ns=end_ns)

    @property
    def nav(self):
        return self.native.nav

    def financial_audit_metadata(self):
        """Read detached audit metadata from this retained owner, or None."""
        reader = getattr(self.native, "financial_audit_metadata_v1", None)
        if not callable(reader):
            raise RuntimeError("native wheel lacks financial_outcome_audit_v1; no audit reconstruction")
        return reader()

    def financial_audit_page(self, section, start, limit=None, maximum_cells=None):
        """Read one bounded native page without capturing or replaying an account."""
        if type(section) is not str:
            raise TypeError("section must be an exact Python str")
        for name, value, minimum in (("start", start, 0), ("limit", limit, 1),
                                     ("maximum_cells", maximum_cells, 1)):
            if value is None and name != "start":
                continue
            if type(value) is not int:
                raise TypeError(name + " must be an exact Python int")
            if value < minimum:
                raise ValueError(f"{name} must be >= {minimum}")
        metadata = self.financial_audit_metadata()
        if metadata is None:
            raise RuntimeError("financial audit was not requested for this result")
        page_limits = metadata.get("page_limits") if type(metadata) is dict else None
        if (type(page_limits) is not dict
                or type(page_limits.get("page_rows")) is not int
                or not 1 <= page_limits["page_rows"] <= 64
                or type(page_limits.get("maximum_page_cells")) is not int
                or not 1 <= page_limits["maximum_page_cells"] <= 4096):
            raise RuntimeError("native financial audit metadata has invalid page_limits")
        if limit is None:
            limit = page_limits["page_rows"]
        if maximum_cells is None:
            maximum_cells = page_limits["maximum_page_cells"]
        if limit > page_limits["page_rows"]:
            raise ValueError("limit exceeds configured financial audit page_rows")
        if maximum_cells > page_limits["maximum_page_cells"]:
            raise ValueError("maximum_cells exceeds configured financial audit maximum_page_cells")
        return self.native.financial_audit_page_v1(section, start, limit, maximum_cells)

    def quick_plot(self, theme="dark", figsize=(14,9), scope="auto", *,
                   view="canonical", preset=None, export=None):
        """Plot retained native facts; explicit research presets include history, never inferred TWR."""
        from ..viz.domain_api import plot_domain_result
        return plot_domain_result(self,view=view,preset=preset,export=export,
            theme=theme,figsize=figsize,scope=scope)

    def tearsheet(self, theme="dark", *, figsize=(14,9), view="canonical", preset=None, export=None):
        return self.quick_plot(theme=theme,figsize=figsize,view=view,preset=preset,export=export)

    def summary(self, *, include_completion=False):
        """Read retained facts; opt in to original-entity completion populations."""
        if type(include_completion) is not bool:
            raise TypeError("include_completion must be an exact Python bool")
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
        if self.observation_history is not None:
            history = self.observation_history
            report["financial_observations"] = {
                "schema_version": history.schema_version,
                "complete": history.complete,
                "snapshot_count": len(history.buffers["nav"]),
                "valid_snapshot_count": int(history.buffers["valid"].sum()),
                "flow_return_status": "FACTS_ONLY_REQUIRES_FLOW_AND_COST_RECONCILIATION",
            }
        if "funding_entitlement_policy" in self.metadata:
            report["funding_entitlement_policy"] = self.metadata["funding_entitlement_policy"]
        if self.metadata.get("bar_controller_schema") is not None:
            from copy import deepcopy
            snapshot = getattr(self.native, "bar_controller", None)
            if snapshot is not None and (type(snapshot) is not dict
                    or type(snapshot.get("schema_version")) is not int or snapshot["schema_version"] not in (1, 2)):
                raise RuntimeError("unsupported native OHLC controller report schema")
            if snapshot is not None and snapshot["schema_version"] == 2:
                from ..core.order_bar_audit import summary as controller_summary
                report["bar_controller"] = controller_summary(snapshot,
                    archive=self.metadata.get("full_output_archive"))
            else:
                report["bar_controller"] = (deepcopy(snapshot) if snapshot is not None else {
                    "status": "UNAVAILABLE", "reason": "CONTROLLER_NOT_CONFIGURED_OR_EXECUTION_INCOMPLETE"})
        if self.metadata.get("family_schema") is not None:
            report["family"] = {key: self.metadata[key] for key in (
                "family", "family_schema", "family_facade", "family_spec_digest",
                "family_binding_status", "family_profile_scope", "family_certification",
                "family_financial_owner", "family_source_role")}
            report["family"]["definition"] = json.loads(self.metadata["financial_family_json"])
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
        if self.metadata.get("order_schema") is not None:
            orders = self.native.order_execution
            if orders is None:
                raise RuntimeError("native order run did not return required order observations")
            report["orders"] = {
                "schema_version": orders.schema_version,
                "profile_revision": orders.profile_revision,
                "order_count": orders.order_count,
                "command_count": orders.command_count,
                "report_count": orders.report_count,
                "original_fill_count": orders.original_fill_count,
                "correction_count": orders.correction_count,
                "rejected_command_count": orders.rejected_count,
                "report_detail_status": "AVAILABLE" if orders.reports_available else "OMITTED_BY_RETENTION",
                "completion_unit_policy": "DECLARED_DEMAND_UNIT_NOT_SUM_OF_MIXED_LEGS",
            }
            if self.metadata.get("business_response_schema") is not None:
                from ._order_business_reporting import business_response_report
                report["orders"]["business_responses"] = business_response_report(
                    orders, fidelity=self.metadata["business_response_fidelity"],
                    include_frontiers=self.metadata.get("report_frontier_schema") is not None)
            liquidity = getattr(orders, "liquidity", None)
            algorithms = getattr(orders, "algorithms", None)
            packages = getattr(orders, "packages", None)
            if packages is not None:
                from ._package_reporting import package_summary
                report["packages"] = package_summary(packages)
            if algorithms is not None:
                from ._algorithm_reporting import algorithm_summary
                report["algorithms"] = algorithm_summary(algorithms)
            if "account_position_close_all_v1" in self.metadata:
                report["account_position_close_all"] = orders.close_all_states()
            if liquidity is not None:
                report["liquidity"] = {
                    "schema_version": liquidity.schema_version,
                    "profile_revision": liquidity.revision,
                    "model_id": liquidity.model_id,
                    "fidelity": liquidity.fidelity,
                    "maximum_levels_per_side": liquidity.maximum_levels,
                    "maximum_age_ns": liquidity.maximum_age_ns,
                    "participation_ppm": liquidity.participation_ppm,
                    "counters": dict(zip(liquidity.counter_names, liquidity.counters, strict=True)),
                    "queue_counters": dict(zip(liquidity.queue_counter_names, liquidity.queue_counters, strict=True)),
                    "detail_status": "AVAILABLE" if liquidity.level_values is not None else "OMITTED_BY_RETENTION",
                    "queue_scope": self.metadata.get("queue_scope"),
                    "calibration_status": self.metadata.get("empirical_model_calibration"),
                    "cost_policy": "ACTUAL_FILL_PRICES_PLUS_POSTED_FEES_NO_ADDITIONAL_IMPACT",
                }
        if "financial_execution_binding_status" in self.metadata:
            from ._financial_outcome_reporting import financial_completed_outcome_metrics
            report["closed_outcomes_v1"] = financial_completed_outcome_metrics(self)
        if include_completion:
            from ._completion_reporting import completion_summary
            report["completion_v1"] = completion_summary(report)
        return report


def run_native_financial_replay(request, *, report_level):
    from ..core.financial_transport import FinancialExecutionRequestV1, financial_component
    if type(request) is dict:
        request = FinancialExecutionRequestV1.from_mapping(request)
    component = financial_component(request)
    if component.retention != report_level:
        raise ValueError("financial_request.retention must match endpoint report_level")
    if component.order_bundle is not None:
        raise ValueError("fill_replay is accounting from facts, not matching; use event_driven with native_currency_v1 for order_bundle")
    from ..core.financial_execution_binding import prepare_financial_binding
    binding = prepare_financial_binding(request)
    native = run_financial_replay(request)
    return adapt_native_financial_result(request, native, execution_binding=binding)


def adapt_native_financial_result(request, native, *, extra_metadata=None, execution_binding=None):
    """One cold reporting adapter for replay and the order-session variant."""
    from ..core.carry import requires_historical_funding
    from ..core.financial_transport import FinancialExecutionRequestV1, financial_component
    from ..core.financial_execution_binding import METADATA_KEYS
    from ..core.financial_actual_clock import METADATA_KEY as CLOCK_METADATA_KEY
    if extra_metadata and any(key in METADATA_KEYS or key in (CLOCK_METADATA_KEY, "financial_actual_clock_status_v2") for key in extra_metadata):
        error = ValueError("extra_metadata cannot inject reserved financial execution binding")
        error.quantbt_financial_partial = native
        raise error
    envelope = FinancialExecutionRequestV1.from_mapping(request) if type(request) is dict else request
    request = financial_component(envelope)
    metadata = {
        "funding_entitlement_policy": "historical_actual_lots_v1" if requires_historical_funding(
            request.carry_bundle) else "declared_timely_snapshot_phase_v1",
        "engine_id": "native_currency_financial_events_v1",
        "financial_contract": "native_currency_v1",
        "backend": "rust",
        "matching_certified": False,
        "bar_clock": "NOT_APPLICABLE_EXPLICIT_ECONOMIC_EVENTS",
        "retention": request.retention,
        "valuation_asof_ns": int(request.as_of),
        "reporting_numeraire": f"currency:{request.reporting_currency}",
        "currency_units": tuple((i,d.quantum,d.rounding) for i,d in enumerate(request.currencies)),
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
    }
    from ..core.financial_model_restatement import required_capabilities as model_restatement_capabilities
    if model_restatement_capabilities(request):
        metadata.update({
            "correction_policy": "authorized_modeled_product_restatement_v3",
            "product_claim_rights": "model_at_original_fixing_with_supplied_total_precedence_v3",
            "product_payment_history": "immutable_observed_cash_v1",
            "corrected_fill_funding_policy": "retain_prior_observed_rights_use_corrected_lots_for_later_entitlements_v1",
        })
    if type(envelope) is FinancialExecutionRequestV1:
        metadata.update({
            "financial_transport_schema": envelope.schema_version,
            "financial_transport_request_schema": envelope.handshake.request_schema,
            "financial_transport_capabilities": envelope.handshake.required_capabilities,
            "financial_transport_fingerprint": envelope.handshake.fingerprint,
        })
    if request.carry_bundle is not None and any(row.kind in ("ta_bar_configure_v1", "ta_bar_configure_v2")
            for row in request.carry_bundle.events):
        version = 2 if any(row.kind == "ta_bar_configure_v2" for row in request.carry_bundle.events) else 1
        metadata.update(bar_controller_schema=version,
            bar_controller_authority="NATIVE_CONTROLLER_EXISTING_FINANCIAL_OWNER",
            bar_controller_product="MODELED_USD_PER_ETHUSDT_INDEX_POINT_NOT_OBSERVED_ETH_USD",
            bar_controller_timing="MODELED_RANGE_END_PLUS_1MS_OPEN_PLUS_2MS_NO_BACKDATE",
            bar_controller_default_promotion=False)
    metadata.update(extra_metadata or {})
    if execution_binding is not None:
        from ..core.financial_execution_binding import complete_financial_binding
        bound = complete_financial_binding(envelope, native, execution_binding)
        metadata.update(financial_execution_binding_v1=bound,
            financial_execution_binding_status="BOUND_ACTUAL_EXECUTION_NOT_OUTCOME_POPULATION")
        from ..core.financial_actual_clock import collect_actual_clock, FinancialClockBindingV2
        from ..core.outcome_source import OutcomeInvalid, OutcomeUnavailable
        try:
            clock = collect_actual_clock(native, bound)
            if clock is not None:
                metadata[CLOCK_METADATA_KEY] = FinancialClockBindingV2(executed=bound, clock=clock)
        except (OutcomeInvalid, OutcomeUnavailable) as error:
            # Optional report evidence never re-executes or discards a completed
            # account. A new funded source must retain this explicit failure.
            metadata["financial_actual_clock_status_v2"] = {
                "status": "INVALID" if isinstance(error, OutcomeInvalid) else "UNAVAILABLE",
                "reason": str(error),
            }
    else:
        from ..core.financial_audit import FinancialAuditedReplayRequestV2
        if type(request) is FinancialAuditedReplayRequestV2:
            metadata["financial_execution_binding_status"] = "UNAVAILABLE_FREE_ADAPTATION_NOT_EXECUTION_BOUND"
    history = None
    if request.observation_plan is not None:
        from .financial_observations import FinancialObservationHistory
        raw = native.observation_history
        if raw is None:
            raise RuntimeError("requested native observation history is missing; no replay fallback")
        history = FinancialObservationHistory.from_native(raw)
        metadata["financial_observation_schema"] = history.schema_version
    return NativeFinancialReplayResult(native, MappingProxyType(metadata), history)
