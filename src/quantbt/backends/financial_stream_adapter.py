"""Opt-in continuation of the existing native financial feedback session."""
from __future__ import annotations
import hashlib
from ..core.financial_execution_binding import _component,_integer,_sha
from ..core.financial_replay import (
    MODELED_IMMEDIATE_MATCH_CAPABILITY, MODELED_IMMEDIATE_MATCH_OWNERSHIP_CAPABILITY,
    MODELED_OPPORTUNITY_ELIGIBILITY_CAPABILITY, RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY,
    RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY,
    RECORDED_FILLED_TERMINAL_CAPABILITY,
    RECORDED_REVISION_FRONTIER_CAPABILITY, native_financial_module,
)
from ..core.financial_stream_binding import prepare_financial_stream_before,complete_financial_stream_binding
from ..core.financial_stream_action import validate_stream_action_plan
from ..core.financial_action import bind_stream_action
from ..core.financial_outcome_pages import _encode
from ..core.order_contingent import validate_modeled_bar_path_protection_feedback
from .financial_order_adapter import require_feedback_delivery
from .financial_replay_adapter import _adapt_native_financial_context

DESCRIPTOR={"schema":"quantbt.financial_input_stream_descriptor.v2","checkpoint_magic":"QBTFC002",
    "owner_metadata_max_bytes":4_194_304,"caller_max_bytes":1_048_576,"before_witness_max_bytes":262_144,
    "maximum_admissions":4096,"root_binding":"BEFORE_ORIGINAL_EXECUTION","append_binding":"BEFORE_SUFFIX_ADMISSION",
    "chunk_finalizes_observations":False,"default_promotion":False}

def require_stream_support(native):
    reader=getattr(native,"financial_input_stream_descriptor_v2",None)
    if not callable(reader) or _encode(reader())!=_encode(DESCRIPTOR):
        raise RuntimeError("native wheel lacks exact financial input stream V2; owner not started")
    factory=getattr(native,"NativeFeedbackSessionCore",None)
    if factory is None or not callable(getattr(factory,"from_financial_stream_v2",None)):
        raise RuntimeError("native financial stream factory missing; owner not started")

def _request(request):
    from ..core.financial_transport import FinancialExecutionRequestV1
    envelope=FinancialExecutionRequestV1.from_mapping(request) if type(request) is dict else request
    component,_=_component(envelope)
    if component is None or component.carry_bundle is None:
        raise ValueError("financial stream requires an audited request and explicit CarryBundle clock budget; empty events are permitted")
    return envelope

def _require_business_frontier(component, native):
    orders = component.order_bundle
    plan = None if orders is None else orders.business_response_plan
    if plan is not None and any(row.received_at > component.as_of for row in plan.responses):
        from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
        from ..core.order_business import STREAM_FRONTIER_CAPABILITY
        require_native_boundary(BoundaryHandshakeV1(required_capabilities=(STREAM_FRONTIER_CAPABILITY,)), native)


class NativeFinancialStreamSessionV2:
    """A controller owns admission and explicit caller bytes; callbacks keep
    their existing received-only native views. This object is not a strategy
    context and never replays a prefix to repair a reporting failure.
    """
    def __init__(self,request,*,execution_source="native",outcome_plan=None,imported_action_prefix=None,feedback_policy=None):
        request=_request(request)
        import_identity=None
        import_capabilities=()
        if imported_action_prefix is not None:
            from ..core.financial_action_import import (
                DORMANT_PRODUCT_CLAIMS_CAPABILITY, FinancialActionImportV1, FX_BOUNDARY_CAPABILITY,
                FX_INVALIDATION_BOUNDARY_CAPABILITY,
                OPENING_FRONTIER_CAPABILITY,
                PRODUCT_BOUNDARY_CAPABILITY, SPENT_IDENTITIES_CAPABILITY,
            )
            if type(imported_action_prefix) is not FinancialActionImportV1:
                raise TypeError("exact FinancialActionImportV1 required")
            fx=imported_action_prefix._preflight_fx(request,outcome_plan)
            import_identity=imported_action_prefix.identity
            import_capabilities=(PRODUCT_BOUNDARY_CAPABILITY,OPENING_FRONTIER_CAPABILITY,SPENT_IDENTITIES_CAPABILITY)
            component, _ = _component(request)
            if imported_action_prefix.dormant_product_claims(component):
                import_capabilities=(*import_capabilities,DORMANT_PRODUCT_CLAIMS_CAPABILITY)
            if imported_action_prefix.product_claims():
                from ..core.financial_imported_product_claims import CAPABILITY as CLAIMS_CAPABILITY
                import_capabilities=(*import_capabilities,CLAIMS_CAPABILITY)
            if imported_action_prefix.product_receipts():
                from ..core.financial_imported_product_receipts import CAPABILITY as RECEIPTS_CAPABILITY
                import_capabilities=(*import_capabilities,RECEIPTS_CAPABILITY)
            if imported_action_prefix.cash_receipts():
                from ..core.financial_imported_cash_receipts import CAPABILITY as CASH_RECEIPTS_CAPABILITY
                import_capabilities=(*import_capabilities,CASH_RECEIPTS_CAPABILITY)
            if imported_action_prefix.position_receipts():
                from ..core.financial_imported_cash_receipts import POSITION_CAPABILITY
                import_capabilities=(*import_capabilities,POSITION_CAPABILITY)
            if imported_action_prefix.has_position_corrections():
                from ..core.financial_direct_corrections import CAPABILITY as POSITION_CORRECTIONS
                import_capabilities=(*import_capabilities,POSITION_CORRECTIONS)
            if imported_action_prefix.has_position_claim_corrections():
                from ..core.financial_direct_corrections import CLAIM_CAPABILITY
                import_capabilities=(*import_capabilities,CLAIM_CAPABILITY)
            feedback = imported_action_prefix.terminal_order_receipts()
            if feedback is not None and feedback.retains_order_history():
                from ..core.financial_imported_order_receipts import WORKING_CAPABILITY
                import_capabilities=(*import_capabilities,WORKING_CAPABILITY)
            elif feedback is not None:
                from ..core.financial_imported_order_receipts import CAPABILITY as ORDER_RECEIPTS_CAPABILITY
                import_capabilities=(*import_capabilities,ORDER_RECEIPTS_CAPABILITY)
            if imported_action_prefix.correction_history() is not None:
                from ..core.financial_imported_order_receipts import CORRECTION_CAPABILITY
                import_capabilities=(*import_capabilities,CORRECTION_CAPABILITY)
            if imported_action_prefix.funding_handoff() is not None:
                from ..core.financial_imported_funding import CAPABILITY as FUNDING_CAPABILITY
                import_capabilities=(*import_capabilities,FUNDING_CAPABILITY)
            if imported_action_prefix.product_lifecycle() is not None:
                from ..core.financial_imported_product_lifecycle import CAPABILITY as PRODUCT_LIFECYCLE_CAPABILITY
                import_capabilities=(*import_capabilities,PRODUCT_LIFECYCLE_CAPABILITY)
            if imported_action_prefix.requires_expiry_boundary():
                from ..core.financial_imported_product_lifecycle import EXPIRY_HANDOFF_CAPABILITY
                import_capabilities=(*import_capabilities,EXPIRY_HANDOFF_CAPABILITY)
            if imported_action_prefix.requires_completed_correction_history():
                from ..core.financial_imported_order_receipts import COMPLETED_CORRECTION_CAPABILITY
                import_capabilities=(*import_capabilities,COMPLETED_CORRECTION_CAPABILITY)
            if imported_action_prefix.requires_cumulative_order_history():
                from ..core.financial_imported_order_receipts import CUMULATIVE_CAPABILITY
                import_capabilities=(*import_capabilities,CUMULATIVE_CAPABILITY)
            if fx is not None and fx.source_authority is not None:
                import_capabilities=(*import_capabilities,FX_BOUNDARY_CAPABILITY)
                if any(event.kind == 'fx_invalidate' for event in fx.source_authority.values()):
                    import_capabilities=(*import_capabilities,FX_INVALIDATION_BOUNDARY_CAPABILITY)
        self._action_import=imported_action_prefix
        self._action_import_identity=import_identity
        before=prepare_financial_stream_before(request,execution_source=execution_source,outcome_plan=outcome_plan,
            action_import_identity=import_identity)
        component,_=_component(request)
        orders=component.order_bundle
        validate_modeled_bar_path_protection_feedback(orders,feedback_policy)
        module=native_financial_module(request);require_stream_support(module)
        _require_business_frontier(component, module)
        if feedback_policy is not None and orders is None:
            raise ValueError("feedback_policy requires native-currency strategy callbacks")
        require_feedback_delivery(module.NativeFeedbackSessionCore,feedback_policy)
        if execution_source == "recorded_reports":
            from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
            required=("order_recorded_checkpoint_integrity_v1", "order_revised_reduce_integrity_v1",
                      RECORDED_REVISION_FRONTIER_CAPABILITY, RECORDED_FILLED_TERMINAL_CAPABILITY,
                      RECORDED_CUMULATIVE_CONFIRMATION_CAPABILITY,
                      RECORDED_CUMULATIVE_WORKING_CORRECTION_CAPABILITY)
            if orders is not None and any(instrument.kind == "spot" for instrument in orders.instruments):
                required=(*required,"order_recorded_spot_reduce_integrity_v1","order_revised_spot_reduce_integrity_v1")
            require_native_boundary(BoundaryHandshakeV1(
                required_capabilities=required), module)
        elif orders is not None and orders.liquidity_bundle is None and not orders.opportunities:
            # An empty modeled stream can restore or append its first opportunity.
            from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
            require_native_boundary(BoundaryHandshakeV1(
                required_capabilities=(MODELED_IMMEDIATE_MATCH_CAPABILITY, MODELED_OPPORTUNITY_ELIGIBILITY_CAPABILITY,
                                       MODELED_IMMEDIATE_MATCH_OWNERSHIP_CAPABILITY)), module)
        self._module=module;self._source=execution_source;self._last_native=None;self._action_plan=before.outcome_plan()
        self._feedback_policy=feedback_policy
        options={} if feedback_policy is None else {"feedback_policy":feedback_policy}
        factory=module.NativeFeedbackSessionCore.from_financial_stream_v2
        if imported_action_prefix is None:
            self._owner=factory(request,before,**options)
        else:
            from ..contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
            require_native_boundary(BoundaryHandshakeV1(required_capabilities=import_capabilities), module)
            self._owner=factory(request,before,imported_action_prefix,**options)
        self._closed=False
    def _open(self):
        if self._closed:raise RuntimeError("financial stream is closed")
        return self._owner
    def state(self):
        return self._open().financial_stream_state_v2()
    def binance_ioc_receipt_sha256(self, maintenance_event_id):
        """Return the digest of a delivered native Binance IOC with a remainder.

        Before the qualifying receipt is delivered, the reader returns None.
        """
        _integer(maintenance_event_id, "maintenance event ID", 1, (1 << 56) - 1)
        reader = getattr(self._open(), "binance_ioc_receipt_sha256", None)
        if not callable(reader):
            raise RuntimeError("native wheel lacks the Binance IOC receipt reader")
        return reader(maintenance_event_id)
    def append(self,request,*,financial_clocks=(),expected_generation):
        _integer(expected_generation,"expected stream generation",0,(1<<64)-2)
        request=_request(request)
        if self._action_plan is not None:
            validate_stream_action_plan(self._action_plan,request,execution_source=self._source,
                action_import_identity=self._action_import_identity)
        if self._action_import is not None:
            self._action_import.validate_order_commands(_component(request)[0])
        if native_financial_module(request) is not self._module:
            raise RuntimeError("stream cannot move to a different native module")
        _require_business_frontier(_component(request)[0], self._module)
        owner=self._open();previous=owner.financial_stream_admission_v2(expected_generation)
        before=prepare_financial_stream_before(request,financial_clocks=financial_clocks,
            expected_generation=expected_generation,previous=previous,execution_source=self._source)
        return owner.append_financial_inputs_v2(request,before,financial_clocks,expected_generation)
    def advance_orders(self):
        return self._open().advance_orders()
    def submit_orders(self,commands):
        return self._open().submit_orders(commands)
    def pending_decision(self):
        return self._open().pending_financial_decision_v1()
    def capital_resources_at_pending_decision(self, decision_id, event_id, *, include_received=False):
        reader_name = ("capital_resources_at_pending_decision_v2" if include_received
                       else "capital_resources_at_pending_decision_v1")
        reader = getattr(self._open(), reader_name, None)
        if not callable(reader):
            raise RuntimeError("native wheel lacks the MAC capital resource reader")
        return reader(decision_id, event_id)
    def received_nav_at_pending_decision(self, decision_id, event_id):
        """Report native quote NAV projected only from delivered client facts."""
        reader = getattr(self._open(), "received_nav_at_pending_decision_v1", None)
        if callable(reader):
            return reader(decision_id, event_id)
        payload = self.capital_resources_at_pending_decision(decision_id, event_id, include_received=True)
        if payload.get("schema") != "quantbt.mac.capital_resources.v2":
            raise RuntimeError("received NAV requires the exact V2 capital resource view")
        received = payload["received_policy"]
        if "nav" not in received:
            raise RuntimeError("native wheel lacks received NAV; policy sizing requires a qualified projection")
        return received["nav"]

    def fail_order_callback(self):
        return self._open().fail_order_callback()
    def result(self,*,finalize=False):
        owner=self._open()
        if type(finalize) is not bool:raise TypeError("finalize must be bool")
        if finalize:owner.finalize_financial_stream_v2()
        native=owner.financial_result();self._last_native=native
        binding=complete_financial_stream_binding(native)
        context,observations=binding.request.latest().context()
        data,_=binding.request._fields()
        context.update(financial_stream_schema=2,financial_stream_generation=len(data["admissions"])-1,
            financial_stream_finalized=data["finalized"],financial_stream_execution_source=data["execution_source"])
        if self._feedback_policy is not None:
            context["financial_feedback_delivery_v1"]=self._feedback_policy
        try:
            result=_adapt_native_financial_context(native,context,bound=binding,observation_requested=observations)
            if self._action_plan is None:
                return result
            result=bind_stream_action(result,binding,self._action_plan)
            if self._action_import is not None and data["finalized"]:
                from ..core.financial_action_history import bind_action_history
                prior=self._action_import
                return bind_action_history(result,prior.history,prior.receipts,prior.fx_sources)
            return result
        except BaseException as error:
            try:
                if getattr(error,"quantbt_financial_partial",None) is None:error.quantbt_financial_partial=native
            except BaseException:pass
            raise
    @property
    def last_native_result(self):
        return self._last_native
    def continuation_work(self):
        return self._open().financial_continuation_work_v1()
    def checkpoint(self,*,caller_schema,caller_state):
        if type(caller_schema) is not str or type(caller_state) is not bytes or len(caller_state)>1_048_576:
            raise ValueError("explicit caller codec and immutable payload <=1MiB required")
        return bytes(self._open().durable_financial_stream_checkpoint_v2(caller_schema,caller_state))
    @classmethod
    def restore(cls,root_request,checkpoint,*,expected_sha256,caller_schema,execution_source="native",outcome_plan=None,
                imported_action_prefix=None,feedback_policy=None):
        if cls is not NativeFinancialStreamSessionV2 or type(checkpoint) is not bytes:
            raise TypeError("exact stream class and immutable checkpoint bytes required")
        _sha(expected_sha256,"expected full stream checkpoint")
        if hashlib.sha256(checkpoint).hexdigest()!=expected_sha256:
            raise ValueError("financial stream checkpoint SHA mismatch; owner not started")
        instance=cls(root_request,execution_source=execution_source,outcome_plan=outcome_plan,
            imported_action_prefix=imported_action_prefix,feedback_policy=feedback_policy)
        try:
            caller=bytes(instance._owner.restore_financial_stream_checkpoint_v2(checkpoint,bytes.fromhex(expected_sha256),caller_schema))
            return instance,caller
        except BaseException:
            instance.close();raise
    def close(self):
        if not self._closed:
            self._owner.close();self._closed=True
    def __enter__(self):return self
    def __exit__(self,*exception):self.close()
