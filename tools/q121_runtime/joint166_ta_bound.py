"""Research opt-in finite SELL fee witness from an already available prefix mark."""
from dataclasses import replace
from fractions import Fraction
import math


def with_price_witness(inputs):
    from quantbt.core import order_bar_controller as bar
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from .joint166_inputs import JointInputs
    if type(inputs) is not JointInputs:
        raise TypeError("typed original joint inputs required")
    if inputs.tape is None:
        return inputs, None
    financial = inputs.request.financial
    opening = financial.observation_plan.opening_at
    price = financial.marks[1]
    if (type(price.value) is not float or not math.isfinite(price.value) or price.value <= 0
            or not price.economic_at <= price.available_at <= opening
            or opening-price.economic_at > price.maximum_age_ns):
        raise ValueError("available fresh positive pre-opening TA mark required")
    instruments = financial.order_bundle.instruments
    targets = [(i, row) for i, row in enumerate(instruments) if row.symbol == bar.SYMBOL]
    if len(targets) != 1:
        raise ValueError("one exclusive TA symbol binding required")
    index, binding = targets[0]
    if binding.kind != "position" or binding.instrument != bar.INSTRUMENT or binding.upper_price_ticks is not None:
        raise ValueError("unamended original TA position binding required")
    quantum = Fraction(binding.price_quantum)
    raw = Fraction(str(price.value))*Fraction(5, 4)/quantum
    upper = -(-raw.numerator//raw.denominator)
    if not 0 < upper <= 2**63-1:
        raise ValueError("finite prefix price band outside native ticks")
    events = tuple(event for event in financial.carry_bundle.events if event.kind in bar.KINDS)
    if events != inputs.tape.events:
        raise ValueError("TA tape differs from actual financial controller events")
    observed = []
    for event in events:
        bar._validate_event(event)
        if event.kind == bar.OPEN:
            observed.append(event.payload[2])
        elif event.kind == bar.RANGE:
            observed.extend(event.payload[2:6])
    if not observed or min(observed) < (binding.lower_price_ticks or 1) or max(observed) > upper:
        raise ValueError("source outside frozen prefix price band; no clipping or widening")
    amended = replace(binding, upper_price_ticks=upper)
    bundle = replace(financial.order_bundle,
                     instruments=tuple(amended if i == index else row for i, row in enumerate(instruments)))
    request = FinancialExecutionRequestV1(financial=replace(financial, order_bundle=bundle))
    request.validate_components()
    witness = dict(schema="quantbt.joint166.ta_prefix_price_witness.v1", symbol=bar.SYMBOL,
        instrument=bar.INSTRUMENT, prefix_mark=price.value, price_quantum=binding.price_quantum,
        economic_at=price.economic_at, available_at=price.available_at, opening_at=opening,
        maximum_age_ns=price.maximum_age_ns, multiplier_numerator=5, multiplier_denominator=4,
        rounding="CEIL_TO_DECLARED_TICK", upper_price_ticks=upper,
        source_minimum_ticks=min(observed), source_maximum_ticks=max(observed),
        scope="RETROSPECTIVE_SOURCE_ADMISSION_BOUND_FROM_PREFIX_NOT_FUTURE_MAXIMUM",
        changed_field="financial.order_bundle.instruments[symbol2].upper_price_ticks")
    return replace(inputs, request=request), witness
