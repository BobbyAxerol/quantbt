"""Explicit native capability for product/correction composition, not pricing."""
CAPABILITY = 'financial_product_fill_revision_v1'


def expected_descriptor():
    return dict(schema='quantbt.financial-product-fill-revision.v1', schema_version=1,
        authority='FinancialAccountV1+CarrySessionV1',
        independent_instrument_and_fee_corrections=True,
        managed_price_quantity_before_first_settlement=True,
        managed_unchanged_kind_fee_revision_after_settlement=True,
        dependent_managed_price_quantity_after_settlement=False,
        pending_claim_remeasurement=False,
        raw_and_terminal_recorded_order_paths=True,
        corrected_basis='same_financial_preview_no_second_book',
        funding_rights='retain_observed_then_known_revision_for_later_boundaries')


def required_capabilities(request):
    if request.product_bundle is None:
        return ()
    operations = list(request.operations)
    if request.order_bundle is not None:
        from .order_recorded import recorded_fill_rows
        operations.extend(row.operation for row in recorded_fill_rows(request.order_bundle.recorded_reports)
                          if row.operation is not None)
    return (CAPABILITY,) if any(op.kind == 'correction' for op in operations) else ()


def validate_native_descriptor(native):
    reader = getattr(native, 'financial_product_fill_revision_descriptor_v1', None)
    if not callable(reader):
        raise RuntimeError('native wheel lacks explicit product/fill revision descriptor')
    value, expected = reader(), expected_descriptor()
    if (type(value) is not dict or value.keys() != expected.keys()
            or any(type(value[key]) is not type(want) or value[key] != want
                   for key, want in expected.items())):
        raise RuntimeError('native product/fill revision scope differs from required v1 contract')
