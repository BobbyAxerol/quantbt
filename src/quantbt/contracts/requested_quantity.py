"""Versioned numeric-rule negotiation; no account or order mutation."""
REQUESTED_QUANTITY_RULE_V2='bounded_ulp_lot_floor_v2'

def require_support(native,*,owner_started=False):
    expected=dict(schema='quantbt.native_event.requested_quantity_descriptor.v2',authority='shared_native_numeric',
        rule=REQUESTED_QUANTITY_RULE_V2,max_quantized_count=9_007_199_254_740_991,legacy_default_unchanged=True,
        surfaces=('owned_targets','ordered_intrabar'))
    getter=getattr(native,'event_requested_quantity_descriptor_v2',None)
    actual=getter() if callable(getter) else None
    if (type(actual) is not dict or set(actual)!=set(expected)
            or any(type(actual[k]) is not type(v) or actual[k]!=v for k,v in expected.items())):
        error=NotImplementedError('bounded native requested quantity requires its exact V2 descriptor; rebuild/install current native wheel')
        error.quantbt_preflight_refusal_v1=dict(native_owner_started=owner_started,contract='requested_quantity_v2')
        raise error

def require_core_support(core):
    getter=getattr(core,'requested_quantity_rule_v2',None)
    if not callable(getter) or getter()!=REQUESTED_QUANTITY_RULE_V2:
        raise ValueError('stale intrabar quantity rule; prepare a fresh current native request')
