"""Prevent raw account correction from bypassing native order authority."""
CAPABILITY = 'order_raw_correction_authority_v1'


def required_capabilities(request):
    return (CAPABILITY,) if request.order_bundle is not None and any(
        op.kind == 'correction' for op in request.operations) else ()


def expected_descriptor():
    return dict(schema='quantbt.order-financial-correction-authority.v1', schema_version=1,
        authority='OrderExecutionStateV1+FinancialAccountV1',
        raw_order_owned_fill_mutation=False,
        order_owned_target_guard='committed_execution_operation_and_root_ids',
        refusal_stage='before_financial_preview_or_mutation',
        independent_raw_financial_corrections=True,
        authorized_report_path='existing_recorded_order_reconciliation_v1')


def validate_native_descriptor(native):
    reader = getattr(native, 'order_financial_correction_authority_descriptor_v1', None)
    if not callable(reader):
        raise RuntimeError('native wheel lacks raw/order correction authority descriptor')
    value, expected = reader(), expected_descriptor()
    if (type(value) is not dict or value.keys() != expected.keys()
            or any(type(value[key]) is not type(want) or value[key] != want
                   for key, want in expected.items())):
        raise RuntimeError('native raw/order correction authority differs from required v1 contract')
