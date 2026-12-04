"""Four fixed pilot requests and durable zero-account input preparation."""
from dataclasses import asdict, replace
import json

from . import qualify as q
from .controller_actual_lane import save
from .controller_controls import build_request, request_sha256
from .joint166_cache import read_inputs, write_inputs
from .joint166_facts import prepare as read_originals
from .joint166_inputs import make_case

CASES = ("BUDGET_V1", "BUDGET_V2", "BASE_WEEK", "BLEND_WEEK")
OPENING, CLOSING = 1641168000000000000, 1641772800000000000


def fixed_request(name):
    if name not in CASES[:2]:
        raise ValueError("fixed audit-budget pilot required")
    request = build_request("paid_open")
    if name == "BUDGET_V2":
        from quantbt.core.financial_transport import FinancialExecutionRequestV1
        events = request.financial.carry_bundle.events
        changed = tuple(replace(e, kind="ta_bar_configure_v2", payload=(*e.payload, 131072))
                        if e.kind == "ta_bar_configure_v1" else e for e in events)
        request = FinancialExecutionRequestV1(financial=replace(request.financial,
            carry_bundle=replace(request.financial.carry_bundle, events=changed)))
    request.validate_components()
    return request


def request_for(name, facts, generate):
    if name in CASES[:2]:
        return fixed_request(name), None
    if name not in CASES[2:]:
        raise ValueError("one of four registered pilot cases required")
    inputs = make_case(facts, "P0" if name == "BASE_WEEK" else "Pnew10",
                      opening_at_ns=OPENING, closing_at_ns=CLOSING, generate=generate)
    return inputs.request, inputs


def _inputs_row(inputs):
    if inputs is None:
        return None
    tape = inputs.tape
    return dict(source_counts=asdict(inputs.source_counts),
        schedule_identity=inputs.schedules.window_identity,
        schedule_provenance=asdict(inputs.schedules.provenance),
        tape=None if tape is None else dict(opening_bars=tape.opening_bars,
            completed_ranges=tape.completed_ranges, audit_upper=tape.audit_rows_upper,
            distances=[asdict(v) for v in tape.distances],
            neutral_transition_bars=list(tape.neutral_transition_opens)))


def prepare(context):
    from examples.q121_public_ta import generate
    facts = read_originals(context.root)
    ref = write_inputs(context.lane/"inputs/blobs", facts)
    rows = {}
    for name in CASES:
        request, inputs = request_for(name, facts, generate)
        rows[name] = dict(request_sha256=request_sha256(request),
                          input_witness=_inputs_row(inputs))
    value = dict(schema="quantbt.joint166.pilot_inputs.v1", status="PASS_ZERO_ACCOUNT_INPUT_PREPARATION",
        financial_invocations=0, cache_ref=ref, cases=rows,
        market_identity=facts.market_identity, custody_identity=facts.custody_identity,
        opening_at_ns=OPENING, closing_at_ns=CLOSING,
        interpretation="RETROSPECTIVE_REAL_PRICES_MODELED_EXECUTION_NOT_LONG_QUALIFICATION")
    save(context.lane/"inputs/prepared.json", value)
    return value


def prepared(context):
    command = context.lane/"commands/prepare"
    receipt = json.loads((command/"receipt.json").read_bytes())
    if receipt["status"] != "PASS" or q.digest(command/"command.log") != receipt["log_sha256"]:
        raise ValueError("authenticated zero-account preparation required")
    values = []
    for line in (command/"command.log").read_text().splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if type(row) is dict and row.get("schema") == "quantbt.joint166.pilot_inputs.v1":
            values.append(row)
    if len(values) != 1:
        raise ValueError("unique preparation witness in authenticated log required")
    value = json.loads((context.lane/"inputs/prepared.json").read_bytes())
    if value != values[0] or tuple(sorted(value["cases"])) != tuple(sorted(CASES)):
        raise ValueError("frozen preparation manifest drift")
    return value


def restored(context):
    value = prepared(context)
    base = context.root/".maturin/q121-16-6/attempt-001"
    facts = read_inputs(context.lane/"inputs/blobs", value["cache_ref"],
        fx_raw=(base/"packet-b-fx-f1-01/reference-pack.json").read_bytes(),
        schedule_raw=(base/"packet-b-native-schedules-02/schedules.json").read_bytes())
    if (facts.market_identity, facts.custody_identity) != (
            value["market_identity"], value["custody_identity"]):
        raise ValueError("prepared original source identity drift")
    return facts, value
