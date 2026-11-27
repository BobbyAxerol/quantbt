"""Cold admission for supplied pending-claim totals; no financial calculation."""
CAPABILITY = 'financial_product_claim_revision_v2'


def expected_descriptor():
    return dict(schema='quantbt.financial-product-claim-revision.v2', schema_version=2,
        authority='FinancialAccountV1+CarrySessionV1',
        supplied_revised_total_is_authority=True,
        partial_and_paid_claim_remeasurement=True,
        receivable_payable_sign_reversal=True,
        available_cash_mutation=False,
        generated_fills=False,
        native_realization_same_currency_only=True,
        foreign_claims_retain_native_vectors=True,
        dependent_fill_price_quantity_restatement=False,
        mixed_legacy_adjustment_lineage=False,
        original_payments_immutable=True,
        product_trace_action_code=8)


def required_capabilities(request):
    events = () if request.product_bundle is None else request.product_bundle.events
    return (CAPABILITY,) if any(row.kind == 'claim_revision_v2' for row in events) else ()


def validate_native_descriptor(native):
    reader = getattr(native, 'financial_product_claim_revision_descriptor_v2', None)
    if not callable(reader):
        raise RuntimeError('native wheel lacks explicit pending product claim revision descriptor')
    value, expected = reader(), expected_descriptor()
    if (type(value) is not dict or value.keys() != expected.keys()
            or any(type(value[key]) is not type(want) or value[key] != want
                   for key, want in expected.items())):
        raise RuntimeError('native pending product claim revision scope differs from required v2 contract')
