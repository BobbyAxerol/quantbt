"""Order callbacks stage intent; the existing Rust owner executes every fact."""
from __future__ import annotations

from dataclasses import dataclass, field
import functools
from typing import Any, Literal

from ..core.financial_replay import FinancialReplayRequest, native_financial_module, run_financial_replay
from ..core.order_contingent import validate_modeled_bar_path_protection_feedback
from ..core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from .financial_replay_adapter import adapt_native_financial_result
from ._financial_callback import RequestBoundOrders, dispatch_callback
from ..optimization.work_capture import _safe_note

def require_feedback_delivery(factory, policy):
    if policy is None:
        return
    if type(policy) is not str or policy not in FEEDBACK_POLICIES:
        raise ValueError("feedback_policy must be SEQUENTIAL_FEEDBACK or SEALED_BATCH_FEEDBACK")
    descriptor = getattr(factory, "financial_feedback_delivery_v1", None)
    if not callable(descriptor) or descriptor() != FEEDBACK_POLICIES:
        raise RuntimeError("native wheel lacks financial feedback delivery V1; owner not started")


@dataclass(frozen=True, slots=True)
class FinancialOrderContext:
    """Received facts only. No market suffix, native session or actual account.

    ``observations`` is a frozen native SoA snapshot. Counts retain their native
    quantum and validity mask; received inventory is not current venue inventory.
    Commands remain unsubmitted until the callback returns successfully.
    """

    observations: Any
    _maximum: int
    _commands: list[OrderExecutionCommand] = field(default_factory=list, repr=False)
    received_nav: float | None = field(default=None, kw_only=True)
    _information: Any = field(default=None, repr=False, kw_only=True)

    @property
    def received_at(self):
        return self.observations.received_at

    @property
    def decision_id(self):
        return self.observations.decision_id

    def information(self, key):
        """Opt-in signal vintage at this context's fixed received frontier."""
        if self._information is None:
            raise ValueError("information_view was not supplied for this callback")
        return self._information.information(key)

    def parent_bar_close(self, instrument_id):
        """Return the visible parent information selection, if one exists."""
        if self._information is None:
            return None
        return self._information.parent_bar_close(instrument_id)

    def known_balance_count(self, account: int, currency: int, bucket: int = 0):
        """Received native counts (bucket0 is available), or None if unrepresentable."""
        for value, limit in ((account, (1 << 32)-1), (currency, (1 << 16)-1), (bucket, 6)):
            if type(value) is not int or not 0 <= value <= limit:
                raise ValueError("known balance lookup requires exact nonnegative account/currency/bucket IDs")
        return self.observations.known_balance_count(account, currency, bucket)

    def known_position_count(self, account: int, instrument: int):
        """Received signed net lots, including Long plus Short for hedge positions."""
        for value in (account, instrument):
            if type(value) is not int or not 0 <= value < (1 << 32):
                raise ValueError("known position lookup requires exact uint32 IDs")
        return self.observations.known_position_count(account, instrument)

    def known_position_count_by_side(
        self, account: int, instrument: int, position_side: Literal["net", "long", "short"]
    ) -> int | None:
        """Received lots for the specific physical side. Missing sides return zero."""
        for value in (account, instrument):
            if type(value) is not int or not 0 <= value < (1 << 32):
                raise ValueError("known position lookup requires exact uint32 IDs")
        if type(position_side) is not str or position_side not in ("net", "long", "short"):
            raise ValueError("position_side must be net, long or short")
        lookup = getattr(self.observations, "known_position_count_by_side", None)
        if not callable(lookup):
            raise RuntimeError("native wheel lacks physical-side position observation")
        return lookup(account, instrument, position_side)

    def submit(self, command: OrderExecutionCommand) -> None:
        if not isinstance(command, OrderExecutionCommand):
            raise TypeError("submit requires OrderExecutionCommand")
        if len(self._commands) >= self._maximum:
            raise ValueError("callback command capacity exceeded")
        self._commands.append(command)

    def _finished_commands(self, returned):
        if returned is not None:
            if self._commands:
                raise ValueError("use context.submit or returned commands, not both")
            if type(returned) not in (tuple, list):
                raise TypeError("callback must return None or a command tuple/list")
            for command in returned:
                self.submit(command)
        return tuple(self._commands)


def _feedback_execution(request, module, strategy, callback, component, command_validator, work,
                        information_view=None, feedback_policy=None, *, committed_stream=False):
    if committed_stream:
        from .financial_stream_adapter import NativeFinancialStreamSessionV2

        construct = functools.partial(NativeFinancialStreamSessionV2, feedback_policy=feedback_policy)
    else:
        factory = getattr(module, "NativeFeedbackSessionCore", None)
        if factory is None or not hasattr(factory, "from_financial_request"):
            raise RuntimeError("native wheel lacks financial feedback owner; no callback replay fallback")
        require_feedback_delivery(factory, feedback_policy)
        construct = factory.from_financial_request
        if feedback_policy is not None:
            construct = functools.partial(construct, feedback_policy=feedback_policy)
    result_attempted, last_result = False, None
    def call(name, delegate, *args):
        nonlocal result_attempted, last_result
        if name == "result":
            result_attempted = True
        value = delegate(*args) if work is None else work.call(name, delegate, *args)
        if name == "result":
            last_result = value
        return value
    session = call("construct", construct, request)
    owner = session._open() if committed_stream else session
    calls, original = 0, None
    try:
        while (observation := call("advance", owner.advance_orders)) is not None:
            if callback is None:
                # Resolve stream frontiers without scheduling any user work.
                call("submit", owner.submit_orders, ())
                continue
            information = None if information_view is None else information_view.bind_client(
                received_at_ns=observation.received_at, decision_id=observation.decision_id,
                event_id=observation.event_id)
            try:
                nav = None
                if isinstance(strategy, RequestBoundOrders) and strategy.needs_received_nav(observation.received_at):
                    if not committed_stream or feedback_policy != "SEQUENTIAL_FEEDBACK":
                        raise ValueError("received NAV sizing requires sequential committed risk")
                    nav = session.received_nav_at_pending_decision(observation.decision_id, observation.event_id)
                context = FinancialOrderContext(observation, component.order_bundle.profile.maximum_commands_per_callback,
                    _information=information, received_nav=nav)
                returned = dispatch_callback(strategy, callback, context, work)
                commands = context._finished_commands(returned)
                if command_validator is not None:
                    command_validator(commands)
            except BaseException as error:
                try:
                    call("fail_callback", owner.fail_order_callback)
                    partial = call("result", owner.financial_result)
                    setattr(error, "quantbt_financial_partial", partial)
                except BaseException as reporting_error:
                    _safe_note(error, f"financial callback stopped; partial adaptation failed: {type(reporting_error).__name__}")
                raise
            calls += 1
            call("submit", owner.submit_orders, commands)
        if committed_stream:
            if work is None:
                owner.finalize_financial_stream_v2()
            else:
                work.call("result", owner.finalize_financial_stream_v2)
        native = call("result", owner.financial_result)
        if work is not None:
            work.result(native)
        return native, calls
    except BaseException as error:
        original = error
        # Decoder/preflight failures may not carry the failed owner's snapshot.
        # Preserve it before close, without retrying a failed result getter.
        if not result_attempted:
            try:
                if getattr(error, "quantbt_financial_partial", None) is None:
                    setattr(error, "quantbt_financial_partial", call("result", owner.financial_result))
            except BaseException as reporting_error:
                _safe_note(error, f"financial error stopped; partial capture failed: {type(reporting_error).__name__}")
        if work is not None:
            work.recover(owner, error)
        raise
    finally:
        try:
            call("close", session.close)
        except BaseException as error:
            if work is not None:
                work.cleanup_failed(error)
            if original is None:
                if last_result is not None:
                    try:
                        if getattr(error, "quantbt_financial_partial", None) is None:
                            setattr(error, "quantbt_financial_partial", last_result)
                    except BaseException as reporting_error:
                        _safe_note(error, f"financial cleanup failed; result capture failed: {type(reporting_error).__name__}")
                raise
            _safe_note(original, "financial owner cleanup failed: " + type(error).__name__)


def run_native_financial_orders(request, *, strategy, input_mode, report_level, command_validator=None,
                               venue_binding=None, information_view=None, feedback_policy=None):
    from ..core.financial_transport import FinancialExecutionRequestV1, financial_component
    if type(request) is dict:
        request = FinancialExecutionRequestV1.from_mapping(request)
    component = financial_component(request)
    if component.order_bundle is None:
        raise TypeError("native financial orders require FinancialReplayRequest with order_bundle")
    validate_modeled_bar_path_protection_feedback(component.order_bundle, feedback_policy)
    if component.retention != report_level:
        raise ValueError("financial_request.retention must match endpoint profile")
    if input_mode not in {"strategy", "orders"}:
        raise ValueError("financial order input_mode must be strategy or orders")
    callback = None if strategy is None else getattr(strategy, "on_order_event", None)
    if input_mode == "strategy" and not callable(callback):
        raise TypeError("financial order strategy must implement on_order_event(context)")
    if input_mode == "orders" and strategy is not None:
        raise ValueError("static financial order input does not accept strategy")
    if input_mode != "strategy" and feedback_policy is not None:
        raise ValueError("feedback_policy requires native-currency strategy callbacks")
    if information_view is not None:
        from ..contracts.information import InformationViewV1
        if type(information_view) is not InformationViewV1:
            raise TypeError("information_view must be exact InformationViewV1")
        if input_mode != "strategy":
            raise ValueError("information_view requires native-currency strategy callbacks")
    from ..core.order_close_all import required_capabilities as close_all_capabilities
    close_all = bool(close_all_capabilities(component))
    if close_all and input_mode != "orders":
        raise NotImplementedError("close-all v1 requires static native-currency orders")
    venue_metadata = {}
    if venue_binding is not None:
        from ..adapters.conditional_trigger import ConditionalTriggerBindingV1
        from ..adapters.venue_attached import VenueAttachedBindingV1
        from ..adapters.venue_cash_spot import CashSpotVenueBindingV1
        keys = {VenueAttachedBindingV1: "venue_attached_binding_v1",
                CashSpotVenueBindingV1: "venue_cash_spot_binding_v1",
                ConditionalTriggerBindingV1: "conditional_trigger_binding_v1"}
        key = keys.get(type(venue_binding))
        if key is None:
            raise TypeError("venue_binding must be exact VenueAttachedBindingV1, CashSpotVenueBindingV1 or ConditionalTriggerBindingV1")
        if input_mode != "orders":
            raise NotImplementedError("venue binding requires static financial orders")
        venue_binding.validate_request(request)
        venue_metadata = {key: venue_binding.to_metadata()}
    from ..core.financial_execution_binding import prepare_financial_binding
    binding = prepare_financial_binding(request)
    if isinstance(strategy, RequestBoundOrders):
        strategy.claim_execution(binding, component)
    calls = 0
    from ..optimization.financial_work_capture import financial_execution_work

    committed_risk = (type(request) is FinancialExecutionRequestV1
                      and "financial_stream_committed_risk_report_v1" in request.handshake.required_capabilities)
    if input_mode == "orders":
        if committed_risk:
            module = native_financial_module(request)
            with financial_execution_work(request, module, "static") as work:
                native, calls = _feedback_execution(request, module, strategy, callback, component,
                    command_validator, work, committed_stream=True)
        else:
            native = run_financial_replay(request)
    else:
        module = native_financial_module(request)
        with financial_execution_work(request, module, "feedback") as work:
            native, calls = _feedback_execution(request, module, strategy, callback,
                component, command_validator, work,
                information_view=information_view, feedback_policy=feedback_policy, committed_stream=committed_risk)
    bundle = component.order_bundle
    liquidity = bundle.liquidity_bundle
    from ..core.liquidity_execution import SyntheticDepthStpBundleV1
    stp_metadata = {} if type(liquidity) is not SyntheticDepthStpBundleV1 else {
        "synthetic_depth_stp_v1": {
            "accounts": tuple((row.account, row.group, row.mode) for row in liquidity.stp_accounts),
            "same_price_priority": "OWN_BEFORE_EXTERNAL",
            "cancel_maker_fok": "ATOMIC_ROLLBACK",
        },
    }
    from ..core.package_execution import PackageExecutionBundleV3
    package = bundle.package_bundle
    budget_metadata = {} if type(package) is not PackageExecutionBundleV3 else {
        "package_cash_budget_v1": {
            "scopes": tuple((row.scope_id, row.account, row.currency, row.maximum_count, row.package_ids)
                            for row in package.cash_budgets),
            "basis": "COMMITTED_ORDER_CASH_AND_LIVE_RESERVATIONS",
        },
    }
    from ..core.order_risk_observations import RecordedOrderRiskObservationPlanV1, RECORDED_RISK_STATUS
    recorded_risk = type(bundle.risk_observation_plan) is RecordedOrderRiskObservationPlanV1
    from ..core.order_recorded_algorithms import RecordedAlgorithmOrderBundleV2
    recorded_policy = {} if type(bundle) is not RecordedAlgorithmOrderBundleV2 else {
        "recorded_algorithm_schema": 2,
        "recorded_algorithm_execution_source": bundle.execution_source,
        "recorded_algorithm_task_fidelity": "MODELED_COMMANDS_WITH_CALLER_RECORDED_EXECUTIONS",
        "recorded_algorithm_venue_equivalence": False,
    }
    return adapt_native_financial_result(request, native, execution_binding=binding, extra_metadata={
        **({"financial_feedback_delivery_v1": feedback_policy} if feedback_policy is not None else {}),
        **({"information_schema": "quantbt.information_view.v1",
            "information_snapshot_fingerprint": information_view.fingerprint,
            "information_frontier": "BOUND_TO_CALLBACK_RECEIVED_CLOCK_NOT_AN_EXTRA_WAKEUP",
            "information_source_authentication": "CALLER_DECLARED_NOT_VENUE_CERTIFIED"}
           if information_view is not None else {}),
        **venue_metadata,
        **stp_metadata,
        **budget_metadata,
        **({"account_position_close_all_v1": native.order_execution.close_all_states(),
            "close_all_quantity_authority": "COMMITTED_NATIVE_POSITION_AT_TRIGGER",
            "close_all_scope": "MODELED_WHOLE_NET_POSITION_NOT_CAMPAIGN_OWNERSHIP",
            "close_all_venue_equivalence": False} if close_all else {}),
        **recorded_policy,
        "engine_id": "native_currency_order_events_v1",
        "matching_certified": False,
        "matching_status": "RECORDED_FACTS_NO_SYNTHETIC_MATCHING" if bundle.recorded_reports or recorded_risk else "MODELED_ORDER_PROFILE_V1_CANDIDATE",
        "order_schema": bundle.schema_version,
        "order_profile_revision": bundle.profile.revision,
        "order_report_mode": bundle.profile.report_mode,
        "order_input_mode": input_mode,
        "callback_invocations": calls,
        "callback_ownership": "PYTHON_USER_LOGIC_RECEIVED_FACTS_ONLY" if callback is not None else "NO_USER_CALLBACK",
        "risk_execution_status": RECORDED_RISK_STATUS if recorded_risk else
            "NATIVE_FUNDS_ONLY_NO_MARGIN_PROXY" if bundle.initial_risk is None else
            f"COMMITTED_CARRY_PRICES_COMPLETION_ENVELOPE_V{bundle.risk_observation_plan.schema_version}" if bundle.risk_observation_plan is not None
            else "FIXED_COMPLETION_ENVELOPE_PREFLIGHT_ONLY",
        "risk_observation_source": None if bundle.risk_observation_plan is None else bundle.risk_observation_plan.source,
        "economic_fidelity": "CALLER_RECORDED_FACTS_NOT_AUTHENTICATED_VENUE_DATA" if bundle.recorded_reports else
            "DECLARED_SYNTHETIC_OPPORTUNITIES_NOT_VENUE_CALIBRATION" if liquidity is None else liquidity.profile.fidelity,
        "recorded_report_schema": 1 if bundle.recorded_reports else None,
        "recorded_report_inputs": len(bundle.recorded_reports),
        "business_response_schema": None if bundle.business_response_plan is None else 1,
        "business_response_fidelity": None if bundle.business_response_plan is None else
            bundle.business_response_plan.fidelity,
        "report_frontier_schema": 1 if bundle.business_response_plan is not None and
            bundle.business_response_plan.capture_frontiers else None,
        "liquidity_schema": None if liquidity is None else liquidity.schema_version,
        "liquidity_profile_revision": None if liquidity is None else liquidity.profile.revision,
        "liquidity_model_id": None if liquidity is None else liquidity.profile.model_id,
        "queue_scope": "NOT_CONFIGURED" if liquidity is None else "CONSERVATIVE_DISPLAYED_FIFO_MODEL_NOT_VENUE_QUEUE",
        "empirical_model_calibration": "NOT_CERTIFIED",
        "algorithm_schema": None if bundle.algorithm_bundle is None else bundle.algorithm_bundle.schema_version,
        "algorithm_authority": "NOT_CONFIGURED" if bundle.algorithm_bundle is None else "RUST_TASK_CONTROL_EXISTING_FINANCIAL_OWNER",
        "algorithm_profile_scope": "GENERIC_MODELED_NOT_VENUE_NATIVE_CERTIFICATION",
        "package_schema": None if bundle.package_bundle is None else bundle.package_bundle.schema_version,
        "package_authority": "NOT_CONFIGURED" if bundle.package_bundle is None else "RUST_COORDINATOR_EXISTING_FINANCIAL_OWNER",
        "package_profile_scope": "GENERIC_MODELED_NOT_OBSERVED_NATIVE_SPREAD_OR_VENUE_RFQ",
        "package_risk_execution": "NOT_CONFIGURED" if bundle.package_bundle is None else
            "DECLARED_RECOVERY_ORDERS_WITH_ACTUAL_FILLS" if any(p.risk_recovery for p in bundle.package_bundle.plans)
            else "DECLARED_GRAPH_AND_ORDER_ADMISSION_NOT_AUTOMATIC_RISK_PLANNER",
    })
