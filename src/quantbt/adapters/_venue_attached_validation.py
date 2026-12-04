"""Cold eligibility for an attached binding; no account access or mutation."""
from __future__ import annotations

from decimal import Decimal

from ..contracts.numeric import DecimalQuantumV1
from ..core.financial_transport import financial_component


def validate_request(binding, request):
    component = financial_component(request)
    task, context = binding.task, binding.mapping.context
    bundle = component.order_bundle
    if (bundle is None or bundle.algorithm_bundle is None
            or bundle.algorithm_bundle.tasks != (task,)):
        raise ValueError("request must contain exactly the bound attached task")
    if (bundle.package_bundle is not None or bundle.business_response_plan is not None
            or component.product_bundle is not None or component.carry_bundle is not None
            or bundle.definition_events):
        raise NotImplementedError("attached binding does not admit lifecycle/definition overrides")
    if (component.accounts != (task.template.account,)
            or len(bundle.instruments) != 1 or len(component.instruments) != 1):
        raise ValueError("attached binding requires one declared account and position instrument")
    instrument = bundle.instruments[0]
    if (instrument.symbol != task.template.symbol or instrument.kind != "position"
            or instrument.instrument != 0):
        raise ValueError("bound native symbol must reference position instrument0")
    financial = component.instruments[0]
    currency = binding.settlement_currency
    if currency >= len(component.currencies) or financial.settlement != currency:
        raise ValueError("explicit native settlement currency mismatch")
    definition = context.definition
    if (Decimal(instrument.price_quantum) != definition.price_tick.step
            or Decimal(instrument.quantity_quantum) != definition.quantity_step.step
            or Decimal(financial.quantity_quantum) != definition.quantity_step.step
            or Decimal(financial.multiplier) != definition.units.multiplier
            or financial.product != "linear" or financial.price_domain != "positive"):
        raise ValueError("native price/quantity/multiplier/product units mismatch")
    minimum = DecimalQuantumV1(component.currencies[currency].quantum).amount(
        instrument.minimum_quote_notional_count)
    if instrument.minimum_lots != context.minimum_lots or minimum != Decimal(context.minimum_notional):
        raise ValueError("native minimum lots/notional mismatch")
    if task.profile_revision != bundle.profile.revision:
        raise ValueError("attached task native profile revision mismatch")
    if not bundle.started_at <= task.starts_at <= task.submit_at < component.as_of:
        raise ValueError("attached task is outside the financial window")
    for row in bundle.scheduled_commands:
        if (row.command.action != "cancel" or row.command.order_id != task.template.order_id
                or row.economic_at < task.submit_at):
            raise NotImplementedError("only subsequent parent cancels are admitted with attached binding")
    # Partial terminal activation is valid here only through filled/canceled GTC
    # parents. Other response/expiry controllers were rejected above.
    if any(row[2] != 0 for row in component.opening_positions):
        raise NotImplementedError("attached binding does not claim ownership of opening inventory")
    if component.operations:
        raise NotImplementedError("attached binding requires order-owned financial operations")
