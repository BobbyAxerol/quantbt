"""Audit-only binding of existing native facts; no account or replay logic."""
import hashlib
from time import perf_counter_ns

from ..contracts._shared import canonical_json
from ..core.market_tape import _signature
from ..core.outcome_source import OutcomeInvalid, OutcomeUnavailable

CAPABILITY = "native_event_executed_outcomes_v1"
CAPTURE_LIMIT = 16_384


def _policy(owner, currency):
    value=dict(schema="quantbt.native_event.outcome_policy.v1", currency=currency,
        chronology=owner.chronology.to_metadata(), initial_equity=owner.initial_capital,
        maintenance_ratio=owner.maintenance_ratio, slippage=owner.slippage,
        use_funding=owner.use_funding, multipliers=owner.contract_sizes.tolist(),
        leverages=owner.leverages.tolist(), fees=owner.fee_rates.tolist(),
        quantity_constraints=owner.constraints.as_dict())
    if owner.chronology is not None:
        from ..core.quantity_request import REQUESTED_QUANTITY_RULE_V2
        value['requested_quantity_rule_v2']=REQUESTED_QUANTITY_RULE_V2
        from ..contracts.requested_quantity import QUANTITY_AMENDMENT_RULE_V1
        value['quantity_amendment_rule_v1']=QUANTITY_AMENDMENT_RULE_V1
    if getattr(owner,'liquidation_execution',None) is not None:
        value['liquidation_execution_v1']=owner.liquidation_execution.to_metadata()
    if getattr(owner,'_native_owned_configured',False):
        from ..core.generated_owned_execution_contracts import OWNED_EXECUTION_FINGERPRINT
        value['owned_execution_fingerprint']=OWNED_EXECUTION_FINGERPRINT
    return canonical_json(value)


def _market(owner, policy_json):
    arrays = owner.market_arrays
    return _signature(owner.idx.as_unit("ns").asi8, owner.symbols, owner.opens_arr,
        owner.volumes_arr, arrays.highs, arrays.lows, arrays.closes, arrays.funding, arrays.is_funding_bar,
        metadata=canonical_json(dict(schema="quantbt.native_event.outcome_market.v1",
            symbols=owner.symbols, shape=list(arrays.closes.shape), policy=policy_json)))


def validate_capture_binding(owner):
    policy = _policy(owner, owner._executed_outcome_currency)
    if (hashlib.sha256(policy.encode()).hexdigest() != owner._executed_outcome_policy_identity
            or _market(owner, policy) != owner._executed_outcome_market_identity):
        raise OutcomeInvalid("native event outcome source inputs or policy changed after preparation")


def rebind_capture_inputs(owner, *, initialize=False):
    policy = _policy(owner, owner._executed_outcome_currency)
    market_identity = _market(owner, policy)
    if initialize:
        owner._core.set_executed_outcome_capture_v1(CAPTURE_LIMIT)
    scope = owner._core.executed_outcome_scope_identity_v1()
    if type(scope) is not str or len(scope) != 64 or any(c not in "0123456789abcdef" for c in scope):
        raise RuntimeError("native outcome producer returned an invalid scope identity")
    owner._executed_outcome_scope_identity = scope
    owner._executed_outcome_policy_identity = hashlib.sha256(policy.encode()).hexdigest()
    owner._executed_outcome_market_identity = market_identity


def initialize_capture(owner, *, requested, capabilities, currency):
    if type(requested) is not bool:
        raise TypeError("executed-outcome capture request must be bool")
    owner._executed_outcome_capture = False
    owner._executed_outcome_last_payload = None
    owner._executed_outcome_reason = "audit outcome facts were not requested"
    if not requested:
        return
    started = perf_counter_ns()
    if owner.chronology is None or (not owner.window.is_full
            and not getattr(owner, "_bar_input_uses_native_window", False)):
        owner._executed_outcome_reason = "native outcomes require a full chronological account scope"
        return
    if capabilities.get(CAPABILITY) is not True:
        owner._executed_outcome_reason = "installed native wheel lacks " + CAPABILITY
        return
    if not all(callable(getattr(owner._core, name, None)) for name in (
            "set_executed_outcome_capture_v1", "executed_outcome_snapshot_v1",
            "executed_outcome_scope_identity_v1")):
        raise RuntimeError("native outcome capability is missing its versioned class methods")
    if type(currency) is not str or not currency.strip():
        raise ValueError("native outcomes require the declared account currency")
    owner._executed_outcome_currency = currency
    rebind_capture_inputs(owner, initialize=True)
    owner._executed_outcome_rule_binding=None
    if getattr(owner,'_native_owned_configured',False):
        binding=owner._core.owned_execution_binding_v1()
        from ..core.event_contracts import get_event_clock_contract
        from ..core.generated_owned_execution_contracts import OWNED_EXECUTION_FINGERPRINT
        expected=dict(source_binding_version=2,execution_contract_id=get_event_clock_contract(owner.chronology).contract_id,
            owned_execution_fingerprint=OWNED_EXECUTION_FINGERPRINT,quantity_steps=tuple(map(float,owner.constraints.qty_step)))
        if binding!=expected:raise OutcomeInvalid('native execution rules differ from prepared outcome inputs')
        owner._executed_outcome_rule_binding=expected
    owner._executed_outcome_capture = True
    owner._executed_outcome_reason = None
    owner._executed_outcome_prepare_ns = perf_counter_ns()-started


def attach_outcome_source(result, *, session):
    from ._native_event_rust import RustReactiveSessionAdapter
    if not isinstance(session, RustReactiveSessionAdapter):
        from .bar_outcome_binding import attach_python_result
        attach_python_result(result, session)
        return
    if not getattr(session, "_executed_outcome_capture", False):
        result.metadata["executed_outcome_unavailable_reason"] = getattr(session,
            "_executed_outcome_reason", "complete native event outcome facts were not retained")
        return
    from ..core.event_outcome_source import (
        EventOutcomeSourceV1, EventOutcomeSourceV2, EventOutcomeSourceV3, build_event_outcome_source,
    )
    metadata = result.metadata
    stream = metadata.get("native_bar_input_stream_v1")
    if stream is not None and stream["input_finalized"] is not True:
        metadata["executed_outcome_unavailable_reason"] = "native bar stream inputs must be finalized"
        return
    started = perf_counter_ns()
    payload = session._core.executed_outcome_snapshot_v1()
    session._executed_outcome_last_payload = payload
    result.metadata["native_event_outcome_capture_v1"] = dict(native_getter_calls=1,
        prepare_ns=session._executed_outcome_prepare_ns, getter_ns=perf_counter_ns()-started,
        scope="audit_attribution_output_not_matching_or_scalar_scoring")
    if payload is None:
        raise RuntimeError("configured native event outcome capture returned no authority")
    validate_capture_binding(session)
    metadata["native_event_backend_resolved"] = "rust"
    metadata["native_account_currency"] = session._executed_outcome_currency
    metadata["native_event_outcome_market_identity"] = session._executed_outcome_market_identity
    metadata["native_event_outcome_policy_identity"] = session._executed_outcome_policy_identity
    metadata["native_event_outcome_scope_identity"] = session._executed_outcome_scope_identity
    if getattr(session,'_executed_outcome_rule_binding',None) is not None:
        metadata['native_event_outcome_binding_v2']=dict(session._executed_outcome_rule_binding)
    if getattr(session,'liquidation_execution',None) is not None:
        from ..core.capacity_closeout import is_capacity_closeout
        if is_capacity_closeout(session.liquidation_execution):
            from .native_capacity_closeout_reporting import attach_outcomes
        else:
            from .native_forced_closeout import attach_outcomes
        stream_identity = None
        if stream is not None:
            from ..core.event_outcome_source import stream_outcome_identity
            stream_identity = stream_outcome_identity(metadata, bars=len(result.equity), fills=len(result.fills))
        attach_outcomes(result, session, payload, stream_identity=stream_identity)
        if stream is not None:
            stream['automatic_closed_outcomes_certified'] = True
        session._executed_outcome_last_payload=None
        return
    try:
        source = build_event_outcome_source(payload=payload, result=result,
            currency=session._executed_outcome_currency,
            market_identity=session._executed_outcome_market_identity,
            policy_identity=session._executed_outcome_policy_identity)
    except OutcomeUnavailable as error:
        metadata["executed_outcome_unavailable_reason"] = str(error)
        source = getattr(error, "executed_outcome_source", None)
        if type(source) in (EventOutcomeSourceV1, EventOutcomeSourceV2, EventOutcomeSourceV3):
            metadata["executed_outcome_source_v1"] = source
            metadata["native_event_executed_outcomes_v1"] = source.to_metadata()
            session._executed_outcome_last_payload = None
        return
    metadata["executed_outcome_source_v1"] = source
    metadata["native_event_executed_outcomes_v1"] = source.to_metadata()
    if stream is not None:
        stream["automatic_closed_outcomes_certified"] = True
    session._executed_outcome_last_payload = None
