"""Explicit modeled product restatement admission; no accounting calculation."""
CAPABILITY = 'financial_product_model_restatement_v3'


def expected_descriptor():
    return {'schema': 'quantbt.financial-product-model-restatement.v3', 'schema_version': 3, 'authority': 'FinancialAccountV1+CarrySessionV1', 'explicit_correction_authorization': True, 'dependent_fill_price_quantity_restatement': True, 'atomic_claim_and_fill_commit': True, 'original_payments_immutable': True, 'original_funding_rights_immutable': True, 'supplied_totals_take_precedence': True, 'official_original_fixings_only': True, 'generated_fills': False, 'available_cash_from_claim_revision': False, 'mixed_legacy_adjustment_lineage': False, 'product_trace_action_code': 9}


def required_capabilities(request):
    events = () if request.product_bundle is None else request.product_bundle.events
    return (CAPABILITY,) if any(row.kind == 'authorize_fill_restatement_v3' for row in events) else ()


def validate_native_descriptor(native):
    reader = getattr(native, 'financial_product_model_restatement_descriptor_v3', None)
    if not callable(reader):
        raise RuntimeError('native wheel lacks modeled product restatement descriptor')
    value, expected = reader(), expected_descriptor()
    if (type(value) is not dict or value.keys() != expected.keys()
            or any(type(value[key]) is not type(want) or value[key] != want
                   for key, want in expected.items())):
        raise RuntimeError('native modeled product restatement scope differs from required v3 contract')
