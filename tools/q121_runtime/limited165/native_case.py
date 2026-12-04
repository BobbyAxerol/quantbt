"""One admitted public financial call, full custody, then cold source audit.

The parent owns resources, loaded identity, admission and count proofs. This
module neither admits a case nor retries a call, including a failed capture.
"""
import os
from fractions import Fraction

from .. import campaign164_store as store
from . import packets
from .cold import ExpectedOrder, SpotUnits
from .source_audit import Arrival, SourceEvent, SourcePolicy, validate_spot_with_source


ZERO_BASE_POLICY = "native_absent_zero_v1"


def _audit_inputs(descriptor, envelope):
    """Use the registered request builder's single-symbol spot IOC contract."""
    financial = envelope.financial
    bundle = financial.order_bundle
    store.require(len(financial.accounts) == 1 and len(bundle.instruments) == 1,
                  "native case: single account and instrument required")
    account = financial.accounts[0]
    instrument = bundle.instruments[0]
    store.require(instrument.kind == "spot", "native case: spot instrument required")
    fees = instrument.taker_fees
    store.require(len(fees) <= 1 and all(
        fee.currency == instrument.quote and fee.basis == "quote_notional"
        and fee.minimum_count == 0 for fee in fees),
        "native case: one proportional quote fee or no fee required")

    def opening(currency):
        rows = [counts for owner, asset, counts in financial.opening_balances
                if (owner, asset) == (account, currency)]
        store.require(len(rows) <= 1 and all(len(row) == 7 and not any(row[1:])
                                            for row in rows),
                      "native case: available-only opening balance required")
        return rows[0][0] if rows else 0

    units = SpotUnits(
        account_id=account, symbol_id=instrument.symbol,
        base_currency=instrument.base, quote_currency=instrument.quote,
        price_tick=instrument.price_quantum, size_lot=instrument.quantity_quantum,
        base_quantum=financial.currencies[instrument.base].quantum,
        quote_quantum=financial.currencies[instrument.quote].quantum,
        taker_fee=fees[0].rate if fees else "0",
        opening_quote_counts=opening(instrument.quote),
        opening_base_counts=opening(instrument.base), horizon_ns=descriptor["end"])
    slots = tuple(slot for slot in descriptor["slots"]
                  if slot["disposition"] == "COMMAND_PREPARED_NOT_RUN")
    # request.typed fixes revision_id=1; probe_id is the command's task_id.
    expected = tuple(ExpectedOrder(
        order_id=slot["order_id"], task_id=slot["probe_id"],
        command_id=slot["command_id"], revision_id=1,
        lots=slot["lots"], limit_ticks=slot["price_ticks"]) for slot in slots)
    origins = {}
    for row in descriptor.get("lineage", ()):
        event_id = row["native_event_id"]
        if event_id is not None:
            store.require(event_id not in origins,
                          "native case: duplicate native event lineage")
            origins[event_id] = row["source_row"]
    source = tuple(SourceEvent(
        row=index, at=event["available_at"], epoch=event["epoch"],
        sequence=event["sequence"], kind=event["kind"],
        levels=tuple(tuple(level) for level in event["levels"]),
        previous_sequence=event["previous_sequence"], reset=event["reset"],
        confirmed=True, source_row=origins.get(event["event_id"]))
        for index, event in enumerate(descriptor["liquidity"]))
    arrivals = tuple(Arrival(
        order_id=slot["order_id"], at=slot["arrival_at"],
        source_prefix=sum(event.at <= slot["arrival_at"] for event in source))
        for slot in slots)
    policy = SourcePolicy(symbol_id=instrument.symbol, account_id=account,
                          as_of=descriptor["end"])
    return units, expected, source, arrivals, policy


def run_case(descriptor, envelope, capture_plan, output, artifact_sha256, *, expected_unpriceable=False):
    """Persist intent, invoke exactly one simulate, capture before assertions.

    output is a fresh packet-directory path. Its create-only financial intent
    lives beside it as <output-name>.financial-call-intent.json, because the
    packet writer itself must create output. An existing intent forbids reuse.
    Request hashes use contracts.canonical_json, descriptor hashes use the
    existing store.json_bytes, matching limited165 preparation conventions.
    Exceptions go unchanged to the writer, which owns partial extraction; the
    original error is rethrown after custody (also when custody itself fails).
    """
    from quantbt import QuantBTEndpoint
    from quantbt.contracts._shared import canonical_json

    output = store.absolute(output)
    binding = dict(case_id=descriptor["case_id"], artifact_sha256=artifact_sha256,
                   request_sha256=store.digest(canonical_json(envelope).encode("utf-8")),
                   descriptor_sha256=store.digest(store.json_bytes(descriptor)))
    provenance = dict(kind="actual_native", case_id=descriptor["case_id"],
                      input_provenance=descriptor.get("fixture_provenance", "LOWERED_SOURCE"))
    with store.directory(output.parent, create=True) as parent:
        try:
            os.stat(output.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError("native case: packet output already exists: " + str(output))
    endpoint = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust",
        accounting_backend="native_currency_v1")
    intent_name = output.name + ".financial-call-intent.json"
    intent = dict(schema="quantbt.q121165.financial_call_intent.v1",
                  status="FINANCIAL_CALL_INTENT", binding=binding,
                  capture_plan_sha256=capture_plan.identity,
                  output=str(output), financial_calls=1,
                  endpoint="event_driven", input_mode="orders", profile="audit",
                  backend="rust", accounting_backend="native_currency_v1")
    intent_raw = store.json_bytes(intent)
    # write_file uses O_EXCL and fsyncs both the file and its parent directory.
    store.write_file(output.parent, intent_name, intent_raw)
    try:
        result = endpoint.simulate(financial_request=envelope)
    except BaseException as error:
        try:
            packets.write_packet(output, None, binding=binding, provenance=provenance,
                                 exception=error, capture_plan=capture_plan)
        except BaseException as capture_error:
            error.add_note("Full-output capture failed; financial intent remains at "
                           + str(output.parent / intent_name) + "; no retry is authorized")
            raise error from capture_error
        raise

    manifest = packets.write_packet(output, result, binding=binding,
                                    provenance=provenance, capture_plan=capture_plan)
    cold = packets.read_packet(output, manifest_sha256=manifest["manifest_sha256"])
    report = audit_saved_case(descriptor, envelope, cold, expected_unpriceable=expected_unpriceable)
    return dict(report, zero_base_policy=ZERO_BASE_POLICY, binding=binding,
                manifest_sha256=manifest["manifest_sha256"],
                financial_call_intent=str(output.parent / intent_name),
                financial_call_intent_sha256=store.digest(intent_raw))


def audit_saved_case(descriptor, envelope, cold, *, expected_unpriceable=False):
    """Identical cold checks for a saved packet and a newly captured account."""
    from .valuation import context_from_request, terminal_witness
    store.require(type(expected_unpriceable) is bool, "native case: explicit valuation opt-in")
    units, expected, source, arrivals, policy = _audit_inputs(descriptor, envelope)
    context = context_from_request(envelope, units) if expected_unpriceable else None
    options = {} if context is None else {"valuation_context": context}
    report = validate_spot_with_source(
        cold, units=units, expected_orders=expected, source=source,
        arrivals=arrivals, policy=policy, zero_base_policy=ZERO_BASE_POLICY, **options)
    money=report['accounting']
    if 'expected' in descriptor:
        expected=descriptor['expected']
        store.require(sum(money['filled_lots'].values())==expected['total_filled_lots']
            and money['acquired_base_counts']*Fraction(units.base_quantum)==Fraction(expected['base'])
            and (units.opening_quote_counts-money['principal_counts']-money['fee_counts'])*Fraction(units.quote_quantum)
                ==Fraction(expected['cash_quote']), 'native case: independent control golden')
    if context is None:
        report['valuation'] = _valuation(cold.result.native, descriptor, envelope, money, units)
    else:
        valuation = terminal_witness(cold, context)
        store.require(valuation['base_counts'] == money['acquired_base_counts']
                      and valuation['quote_counts'] == units.opening_quote_counts
                      - money['principal_counts'] - money['fee_counts'],
                      'native case: valuation/accounting terminal join')
        report['valuation'] = valuation
        report['completion_policy'] = 'expected_unpriceable_spot_v1'
    return report


def _valuation(native, descriptor, envelope, money, units):
    """Independent two-currency terminal NAV; no inferred price or zero fill."""
    from ..pilot164.oracle import _get, _near, _rows
    end=units.horizon_ns
    rate=envelope.financial.fx[units.base_currency]
    for e in descriptor['fx']:
        store.require(e['available_at']<=end, 'native case: future FX in input')
        if e['kind']=='fx_invalidate': rate=None
        else:
            rate=(Fraction(e['reference']),e['economic_at'],e['payload'][1])
    if rate is not None and not isinstance(rate,tuple):
        rate=(Fraction(str(rate.value)),rate.economic_at,rate.maximum_age_ns)
    base=Fraction(money['acquired_base_counts'])*Fraction(units.base_quantum)
    quote=Fraction(units.opening_quote_counts-money['principal_counts']-money['fee_counts'])*Fraction(units.quote_quantum)
    known=not base or rate is not None and 0<=end-rate[1]<=rate[2]
    nav=_get(native,'nav'); valid=_rows(native,'account_nav_valid',dtype='bool')
    store.require(_rows(native,'account_ids',dtype='uint32')==[(units.account_id,)]
                  and valid==[(bool(known),)],'native case: NAV account/mask')
    if known:
        expected=quote+(base*rate[0] if base else 0)
        _near(nav,expected,'independent terminal NAV')
        values=_rows(native,'account_nav',dtype='float64')
        store.require(len(values)==1,'native case: NAV row')
        _near(values[0][0],expected,'independent account NAV')
        return dict(status='PASS',nav=float(expected),source='DECLARED_AVAILABLE_FX_OR_ZERO_BASE')
    store.require(nav is None,'native case: missing/stale FX must invalidate NAV')
    return dict(status='PASS_EXPECTED_UNAVAILABLE',nav=None,reason='BASE_HELD_WITHOUT_VALID_TERMINAL_FX')
