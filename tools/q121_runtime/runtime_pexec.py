"""Single sealed P-EXEC worker, loaded by file after installed-origin admission.

Public interface: describe() is source-only; build_request(spec=None,
constructors=None) binds the exact sealed JSON bottom-up (the optional registry
is for pure fake-constructor tests). preflight(output_dir=None) constructs and
strictly transport-validates without an account, returning/saving preflight.json.
run(output_dir, capture_callback=None) makes ONE public simulate call, debited in
intent.json first, saves packet/ and packet-saved.json before cold assertions,
then saves/returns result.json. capture_callback, when supplied, receives the
durable packet receipt before validation; it cannot replace capture. Any error
propagates, with failure.json retained; there is no retry or recovery path.

The caller owns authorization, target/native origins, process/resource/clock
guards and the global ledger. This module never alters sys.path, installs,
builds, starts a process, invokes an optimizer, or executes on import.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
import hashlib
import importlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
SEALED = ROOT / ".maturin/q121-16-8/attempt-001/source-prep-01"
ENTRY_SHA256 = "12f8721417cce8fd01a7b170a46b40ccaeaa45954c8b7dfa6c30dc86fff34932"
NATIVE_SHA256 = "e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa"
MAX_ARRAYS, MAX_HEADER, MAX_PACKET = 256, 256 * 1024, 4 * 1024**2
_HELPER_PINS = {
    "sourceprep_pexec.py": "7eae3f3d94a2a633908b30e09d8149acde309f28401e2322eab12aeb6771da49",
    "limited165/packets.py": "8348f4e46590e266f0c16cf1d917a51bef68a65a4c26d1526e5fdcf15787ce71",
    "limited165/combined_output.py": "31d5c952f3b4eda1125aba228dec5209218f1d78f12b09d594495a2b50c59d81",
    "limited165/actual_layout.py": "f4453412c06bb1475dc717550e1e7cfbffe78c3864623519e8fa842bda9b7160",
    "limited165/wire_pretty.py": "29a5a15e0c4b25ebcb2808183dfc0658ed5b289646c737fee2a9ef4124a1f60b",
}


def _need(ok, message):
    if not ok:
        raise ValueError("P-EXEC: " + message)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _support(name):
    # A private tool-only namespace allows file loading under python -I without
    # admitting checkout quantbt or changing any production import resolution.
    prefix = "_q121_pexec_support"
    directory = Path(__file__).resolve().parent
    if prefix not in sys.modules:
        package = ModuleType(prefix)
        package.__path__ = [str(directory)]
        sys.modules[prefix] = package
    _need(sys.modules[prefix].__path__ == [str(directory)], "tool namespace origin")
    return importlib.import_module(prefix + "." + name)


def _sealed():
    store = _support("campaign164_store")
    raw = store.read_file(SEALED, "entry.json", 1024**2)
    _need(_sha(raw) == ENTRY_SHA256, "source preparation entry changed")
    entry = store.json_object(raw)
    for relative, expected in entry["pins"].items():
        path = ROOT / relative
        _need(path.resolve() == path and _sha(path.read_bytes()) == expected,
              "frozen source changed: " + relative)
    values = {}
    for item in entry["inputs"]:
        raw = store.read_file(SEALED, item["name"], 256 * 1024)
        _need(_sha(raw) == item["sha256"], "sealed input changed: " + item["name"])
        values[item["name"]] = store.json_object(raw)
    prep = _support("sourceprep_pexec")
    spec, expected = values["pexec-request.json"], values["pexec-expected.json"]
    prep.validate_spec(spec)
    _need(_canonical(prep.expected_trace(spec)) == _canonical(expected), "sealed oracle drift")
    _need(expected["status"] == "EXPECTED_SOURCE_ONLY", "source oracle held")
    return spec, expected, entry


def build_request(spec=None, *, constructors=None):
    """No scalar coercion/default substitution; init=False fields are not kwargs."""
    prep = _support("sourceprep_pexec")
    spec = _sealed()[0] if spec is None else spec
    prep.validate_spec(spec)
    bindings = spec["constructor_bindings"]
    if constructors is None:
        constructors = {}
        for qualified in set(bindings.values()):
            module, name = qualified.rsplit(".", 1)
            constructors[qualified] = getattr(importlib.import_module(module), name)
    _need(set(constructors) == set(bindings.values()), "exact constructor registry required")

    def bind(value, path):
        if type(value) is list:
            return tuple(bind(item, path + "[]") for item in value)
        if type(value) is dict:
            fields = {name: bind(item, path + "." + name) for name, item in value.items()}
            _need(path in bindings, "unbound record: " + path)
            return constructors[bindings[path]](**fields)
        return value

    return bind(spec["request"], "request")


def _metadata(spec):
    r, b = spec["request"], spec["request"]["order_bundle"]
    return dict(funding_entitlement_policy="declared_timely_snapshot_phase_v1",
        engine_id="native_currency_order_events_v1", financial_contract="native_currency_v1",
        backend="rust", matching_certified=False, bar_clock="NOT_APPLICABLE_EXPLICIT_ECONOMIC_EVENTS",
        retention="audit", valuation_asof_ns=r["as_of"], reporting_numeraire="currency:0",
        currency_units=((0, "1", "half_even"), (1, "1", "half_even")),
        carry_schema=None, product_schema=None, risk_schema=None,
        risk_execution_status="NATIVE_FUNDS_ONLY_NO_MARGIN_PROXY", risk_configuration_json=None,
        instrument_units=(), correction_policy=None,
        performance_status="UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
        matching_status="MODELED_ORDER_PROFILE_V1_CANDIDATE", order_schema=1,
        order_profile_revision=b["profile"]["revision"], order_report_mode="incremental",
        order_input_mode="orders", callback_invocations=0, callback_ownership="NO_USER_CALLBACK",
        risk_observation_source=None, economic_fidelity="synthetic", recorded_report_schema=None,
        recorded_report_inputs=0, liquidity_schema=1, liquidity_profile_revision=1,
        liquidity_model_id=1, queue_scope="CONSERVATIVE_DISPLAYED_FIFO_MODEL_NOT_VENUE_QUEUE",
        empirical_model_calibration="NOT_CERTIFIED", algorithm_schema=1,
        algorithm_authority="RUST_TASK_CONTROL_EXISTING_FINANCIAL_OWNER",
        algorithm_profile_scope="GENERIC_MODELED_NOT_VENUE_NATIVE_CERTIFICATION",
        package_schema=None, package_authority="NOT_CONFIGURED",
        package_profile_scope="GENERIC_MODELED_NOT_OBSERVED_NATIVE_SPREAD_OR_VENUE_RFQ",
        package_risk_execution="NOT_CONFIGURED")


def _capture_layout(spec=None):
    """Closed normal/exposed-partial output envelope, never a measured-size guess.

    The 32-action cap bounds commands. TWAP slots 2..87 bound places by 18;
    three one-ask snapshots bound fills by 54 even without successful-fill facts.
    Submitted/accepted-or-rejected/cancel/terminal emissions give <=136 reports.
    Reserve/release/fill operations <=226 and their two-wallet postings <=452.
    Actor trace: <=32 commands +136 reports +32 cancel requests +2 observations
    +1 stop =203, below
    the source retention cap288. No reference/protection/amend/RNG branch exists.
    Book levels <=2*maximum_levels=20; queue is empty (market-only). No carry,
    positions, product, risk or history is requested, so those branches are null
    or empty, not discarded. Known native exceptions use the shared closed codec;
    arbitrary Python/OS exceptions are retained separately, not certified here.
    """
    prep = _support("sourceprep_pexec")
    spec = _sealed()[0] if spec is None else spec
    prep.validate_spec(spec)
    for name, expected in _HELPER_PINS.items():
        _need(_sha((Path(__file__).parent / name).read_bytes()) == expected, "codec source changed: " + name)
    literals = _support("limited165.combined_literals")
    _need(not literals.verify_sources(ROOT), "output emitter/literal source changed")
    schema = _support("limited165.wire_schema")
    domains = _support("limited165.actual_domains")
    combined = _support("limited165.combined_output")
    Layout = schema.Layout
    base = _support("limited165.actual_layout").build_layout(
        order_rows=32, report_rows=136, trace_rows=0, posting_rows=452, carry_rows=0,
        retained_levels=20, definition_rows=1, fee_rule_rows=0, account_report_rows=226,
        account_operation_rows=226, valuation_issue_rows=2, fx_validity_rows=0,
        metadata=domains.domain(_metadata(spec)), tuple_layout=domains.fixed)
    counts = combined.CombinedCounts(32, 18, 54, 136, 226, 452, 1, 203, 0, 0, 0, 0, 2, 1, 0, 0)
    algorithm = dict(dict(combined.build_combined_layout(counts,
        metadata=domains.domain({}), risk=Layout("null")).native.fields)["order_execution"].fields)["algorithms"]
    financial = dict(base.native.fields)
    orders = dict(financial["order_execution"].fields)
    orders["algorithms"] = algorithm
    financial["order_execution"] = replace(financial["order_execution"], fields=tuple(sorted(orders.items())))
    financial["risk_summary"] = Layout("null")

    def ascii_tree(node, path=()):
        node = replace(node, fields=tuple((n, ascii_tree(c, (*path, n))) for n, c in node.fields),
                       item=None if node.item is None else ascii_tree(node.item, (*path, "[]")))
        if node.kind == "str":
            node = replace(node, text_domain="printable_ascii")
        if path == ("order_execution", "algorithms", "trace_descriptions", "[]"):
            # Fixed small numeric IDs/quantums and static Debug labels; only a
            # Stopped reason contains quotes. Same reviewed command domain as G.
            node = replace(node, maximum=384, text_domain="printable_ascii_2escapes")
        if path == ("carry_outstanding", "[]"):
            node = replace(node, maximum=256)
        return node

    native = ascii_tree(replace(base.native, fields=tuple(sorted(financial.items()))))
    plan = literals.tighten_static_layout(replace(base, native=native, header_mode="indent2_v1"), root=ROOT)
    links = tuple(schema.MaskLink("native.order_execution.algorithms." + a,
                                 "native.order_execution.algorithms." + b)
                  for a, b in (("task_times", "task_time_valid"), ("trace_ids", "trace_id_valid"),
                               ("trace_values", "trace_valid")))
    plan = replace(plan, masks=plan.masks + links)
    return plan


def capture_plan(spec=None):
    spec = _sealed()[0] if spec is None else spec
    plan = _capture_layout(spec)
    plan, _ = _support("runtime_boundfix").tighten(plan, spec)
    bounds = plan.preflight()
    _need(bounds["status"] == "DECLARED_WIRE_DOMAIN_FITS", "complete output bound HOLD: " + str(bounds))
    return plan


def describe():
    """Source-only request/oracle/source/codec identity and full wire bounds."""
    spec, expected, entry = _sealed()
    plan = capture_plan(spec)
    return dict(schema="quantbt.runtime.pexec.preflight.v1", status="SOURCE_BOUND",
        request_sha256=_sha(_canonical(spec["request"]).encode()),
        spec_sha256=_sha(_canonical(spec).encode()), expected_sha256=_sha(_canonical(expected).encode()),
        source_entry_sha256=ENTRY_SHA256, source_pin_count=len(entry["pins"]),
        native_wheel_sha256=NATIVE_SHA256, capture_plan_sha256=plan.identity,
        full_output_bound=plan.preflight(), limits=dict(arrays=MAX_ARRAYS, header_bytes=MAX_HEADER,
        packet_bytes=MAX_PACKET), native_calls=0, financial_attempt_ceiling=1,
        endpoint=spec["future_transport"]["endpoint"], endpoint_kwargs=spec["future_transport"]["endpoint_kwargs"],
        output_files=["preflight.json", "intent.json", "packet/limited-output.json",
                      "packet-saved.json", "result.json", "failure.json (failure only)"],
        opaque_owners="NONE_EXPOSED_BY_SEALED_STATIC_ORDERS_RESULT; no owner construction or serialization",
        exception_scope="KNOWN_NATIVE_VALUEERROR_AND_EXPOSED_PARTIAL; arbitrary failures retained separately",
        truncation=False)


def _save(root, name, value):
    store = _support("campaign164_store")
    store.write_file(root, name, store.json_bytes(value))


def preflight(output_dir=None):
    """Strict installed typed transport checks, zero financial/account calls."""
    proof = describe()
    request = build_request()
    transport = importlib.import_module("quantbt.core.financial_transport")
    envelope = transport.FinancialExecutionRequestV1(financial=request)
    envelope.validate_components()
    proof.update(status="TRANSPORT_VALIDATED_NO_ACCOUNT", transport_schema=envelope.schema_version,
                 required_capabilities=list(envelope.handshake.required_capabilities))
    if output_dir is not None:
        _save(Path(output_dir), "preflight.json", proof)
    return proof


def validate_transport():
    """Identity-worker compatibility name; identical zero-account preflight."""
    return preflight()


def _rows(output, name):
    import numpy as np
    declarations = [row for row in output.array_schema if row[0] == name]
    _need(len(declarations) == 1, "unique schema: " + name)
    _, dtype, width, columns = declarations[0]
    value = getattr(output, name)
    _need(type(value) is np.ndarray and not np.ma.isMaskedArray(value)
          and value.dtype == np.dtype(dtype) and value.ndim == 1 and width == len(columns)
          and width > 0 and value.size % width == 0, "typed schema buffer: " + name)
    return [dict(zip(columns, row, strict=True)) for row in value.reshape(-1, width).tolist()]


def _cold_domain(node, value, path="root"):
    """Recheck every saved getter without re-invoking any native getter/method."""
    import numpy as np
    if value is None:
        _need(node.nullable or node.kind == "null", "unexpected cold null: " + path)
        return
    if node.kind == "array":
        _need(type(value) is np.ndarray and value.dtype.str == node.dtype
              and len(value.shape) == len(node.shape)
              and all(a <= b for a, b in zip(value.shape, node.shape, strict=True)), "cold buffer: " + path)
    elif node.kind == "object":
        fields = value if isinstance(value, Mapping) else vars(value)
        _need(set(fields) == {name for name, _ in node.fields}, "complete cold getter roster: " + path)
        for name, child in node.fields:
            _cold_domain(child, fields[name], path + "." + name)
    elif node.kind in ("tuple", "list"):
        _need(type(value) in (tuple, list), "cold sequence: " + path)
        if node.kind == "tuple":
            _need(len(value) == len(node.fields), "cold tuple arity: " + path)
            children = [child for _, child in node.fields]
        else:
            _need(len(value) <= node.maximum, "cold list bound: " + path)
            children = [node.item] * len(value)
        for child, item in zip(children, value, strict=True):
            _cold_domain(child, item, path + "[]")
    else:
        valid = {"bool": type(value) is bool,
                 "int": type(value) is int and abs(value) < 2**(node.maximum or 1),
                 "float": type(value) is float and math.isfinite(value),
                 "str": type(value) is str and len(value.encode()) <= (node.maximum or 0)}
        _need(valid.get(node.kind, False), "cold scalar: " + path)


def _journal(native, expected):
    """Reconcile all seven buckets; reserves transfer available <-> reserved."""
    state = {(currency, bucket): 20000 if (currency, bucket) == (0, 0) else 0
             for currency in (0, 1) for bucket in range(7)}
    by_clock = {}
    _need(native.posting_metadata.size % 7 == 0 and native.posting_counts.size % 2 == 0, "posting shape")
    rows = native.posting_metadata.reshape(-1, 7).tolist()
    _need(len(rows) == native.audit_posting_rows == native.posting_count, "full audit posting count")
    for meta, counts in zip(rows, native.posting_counts.reshape(-1, 2).tolist(), strict=True):
        _, _, economic, available, account, currency, bucket = meta
        before, after = counts
        _need(account == 0 and currency in (0, 1) and bucket in range(7)
              and state[(currency, bucket)] == before and economic == available, "posting owner/continuity/clocks")
        _need(bucket < 2 or before == after == 0, "unexpected locked/debt/claim posting")
        state[(currency, bucket)] = after
        key = (economic, currency)
        by_clock[key] = by_clock.get(key, 0) + after - before
    by_clock = {key: value for key, value in by_clock.items() if value}
    wanted = {(row["economic_at"], currency): amount for row in expected["fills"]
              for currency, amount in ((0, -row["quote_count"]), (1, row["lots"]))}
    final = {(currency, bucket): row[bucket] for _, currency, row in expected["balance_rows"] for bucket in range(7)}
    _need(by_clock == wanted and state == final, "full fill journal")


def validate_packet(packet, spec=None):
    """Independent oracle over the saved full packet, never the live return."""
    spec, expected, _ = _sealed() if spec is None else (spec, None, None)
    prep = _support("sourceprep_pexec")
    prep.validate_spec(spec)
    expected = prep.expected_trace(spec) if expected is None else expected
    _need(expected["status"] == "EXPECTED_SOURCE_ONLY", "source oracle held")
    _need(packet.manifest["complete_output"] is True and packet.result.exception is None
          and not packet.result.capture_errors, "incomplete/failed packet")
    _need(packet.manifest["binding"]["request_sha256"] == _sha(_canonical(spec["request"]).encode()),
          "saved request binding")
    packets = _support("limited165.packets")
    _need(isinstance(packet, packets.ColdPacket), "hash-checked cold packet required")
    plan = capture_plan(spec)
    _need(packet.manifest["binding"].get("closed_capture_sha256") == plan.identity,
          "closed source/codec binding")
    _cold_domain(plan.native, packet.result.native, "native")
    _cold_domain(plan.metadata, packet.result.metadata, "metadata")
    _cold_domain(plan.history, packet.result.observation_history, "history")
    n, o = packet.result.native, packet.result.native.order_execution
    _need(n.schema_version == o.schema_version == 1 and n.status == "COMPLETE"
          and o.reports_available and not o.callback_failed,
          "full native audit output required")
    _need(not n.valuation_issues and not n.risk_discrepancies and not n.carry_outstanding,
          "financial issues/outstanding obligations")
    _need(n.nav == expected["nav_count"] and n.collateral_adjusted_value == expected["nav_count"], "NAV")
    _need(_canonical(packet.result.metadata) == _canonical(_metadata(spec)), "complete metadata route")
    literals = _support("limited165.combined_literals")
    for owner, schema in ((o, literals.ORDER_ARRAY_SCHEMA), (o.algorithms, literals.ALGORITHM_ARRAY_SCHEMA),
                          (o.liquidity, literals.LIQUIDITY_ARRAY_SCHEMA)):
        _need(_canonical(owner.array_schema) == _canonical(schema), "complete source array schema")
        for name, _, _, _ in owner.array_schema:
            _rows(owner, name)
    _need(_canonical(o.enum_schema) == _canonical(literals.ORDER_ENUM_SCHEMA), "enum schema")
    _need((o.command_count, o.order_count, o.original_fill_count, o.rejected_count, o.correction_count)
          == (3, 3, 3, 0, 0), "command/order/fill counters")
    actual_fills = []
    ids, codes, times = (_rows(o, key) for key in ("report_ids", "report_codes", "report_times"))
    deltas, prices = (_rows(o, key) for key in ("report_fill_delta_lots", "report_fill_price_ticks"))
    _need(len(ids) == o.report_count == len(codes) == len(times) == len(deltas) == len(prices), "report alignment")
    for i, (identity, code, clock, delta, price) in enumerate(zip(ids, codes, times, deltas, prices, strict=True)):
        _need(code["report_kind"] in (0, 1, 3), "unexpected report action")
        if code["report_kind"] != 3:
            _need(delta["fill_delta_lots"] == 0, "nonfill delta")
            continue
        for name, columns in (("report_ids_valid", ("order_id", "command_id", "task_id")),
                              ("report_codes_valid", ("report_kind", "liquidity_role")),
                              ("report_fill_price_valid", ("fill_price_ticks",)),
                              ("report_keys_valid", ("symbol", "account")), ("report_sides_valid", ("side",))):
            mask = _rows(o, name)[i]
            _need(all(mask[c] is True for c in columns), "masked fill: " + name)
        _need(code["liquidity_role"] == 1 and _rows(o, "report_sides")[i]["side"] == 1
              and _rows(o, "report_keys")[i] == dict(symbol=0, account=0), "fill role/side/owner")
        actual_fills.append(dict(order_id=identity["order_id"], command_id=identity["command_id"],
            task_id=identity["task_id"], **clock, lots=delta["fill_delta_lots"], price_ticks=price["fill_price_ticks"]))
    wanted = [{k: row[k] for k in actual_fills[0]} for row in expected["fills"]] if actual_fills else []
    _need(actual_fills == wanted and len(actual_fills) == 3, "independent three-fill clocks/prices/lots")
    _need(not o.report_fee_counts.size and not o.report_fee_currencies.size and not o.report_fee_report_ids.size,
          "unexpected fees")
    for i, fact in enumerate(expected["fills"]):
        _need(_rows(o, "command_ids")[i] == dict(command_id=fact["command_id"], order_id=fact["order_id"],
              task_id=77, revision_id=1) and all(_rows(o, "command_ids_valid")[i].values()), "command identity")
        _need(_rows(o, "command_times")[i]["requested_at"] == fact["economic_at"]
              and _rows(o, "command_counts")[i]["demand_count"] == fact["lots"]
              and list(_rows(o, "command_codes")[i].values()) == [0, 0, 0, 0], "command recipe")
        order = _rows(o, "order_ids")[i]
        _need((order["order_id"], order["task_id"], order["revision_id"]) == (fact["order_id"], 77, 1), "order identity")
        _need(list(_rows(o, "order_quantities")[i].values()) == [fact["lots"]] * 3 + [0] * 4 + [fact["lots"]]
              and all(_rows(o, "order_quantities_valid")[i].values()), "terminal child quantities")
        _need(_rows(o, "order_codes")[i]["lifecycle"] == 4
              and _rows(o, "order_codes")[i]["terminal_reason"] == 0, "terminal child reason")
    balances = [[int(a), int(c), list(map(int, row))] for (a, c), row in
                zip(n.balance_keys.reshape(-1, 2), n.balance_counts.reshape(-1, 7), strict=True)]
    _need(balances == expected["balance_rows"], "all seven balance buckets")
    _journal(n, expected)
    a = o.algorithms
    _need(a.audit_available and a.known_status == ["Complete"] and a.actual_status == ["COMPLETE"]
          and a.reasons == ["KNOWN_TARGET_FILLED"] and a.trace_dropped == [0], "complete actor/physical parent")
    _need(_rows(a, "task_ids")[0] == dict(policy_id=1, profile_revision=1, task_id=77,
          order_id_base=100, command_id_base=1000, target_revision=1), "parent identity")
    values = _rows(a, "task_values")
    _need(len(values) == 1, "single parent")
    wanted_values = [5, 5, 5] + [0] * 9 + [5, 5] + [0] * 5 + [3]
    _need(list(values[0].values()) == wanted_values, "all known/actual parent quantities")
    parent_clock = _rows(a, "task_times")[0]
    _need(parent_clock["starts_at"] == parent_clock["submit_at"] == 2
          and parent_clock["deadline_at"] == 90 and parent_clock["as_of"] == 100
          and 12 <= parent_clock["known_at"] <= 100
          and all(_rows(a, "task_time_valid")[0].values())
          and max(row["received_at"] for row in actual_fills) == 12, "parent completion/frontier clocks")
    _need(a.child_roles == ["Entry"] * 3 and len(_rows(a, "child_values")) == 3, "full child audit")
    for i, row in enumerate(expected["fills"]):
        _need(_rows(a, "child_ids")[i] == dict(policy_id=1, order_id=row["order_id"])
              and list(_rows(a, "child_values")[i].values()) == [row["lots"]] * 3 + [0, 0], "child/parent join")
    book = o.liquidity
    last = spec["request"]["order_bundle"]["liquidity_bundle"]["events"][-1]
    displayed = {(row["side"], row["price_ticks"]): row["lots"] for row in last["levels"]}
    actual_levels = []
    for key, side, value, valid in zip(_rows(book, "level_keys"), _rows(book, "level_sides"),
                                     _rows(book, "level_values"), _rows(book, "level_valid"), strict=True):
        # This sealed snapshot has one fresh accessible level per side;
        # replaced zeroed levels remain in audit but are not accessible.
        accessible = (side["side"], value["price_ticks"]) in displayed
        _need(key == dict(symbol=0, epoch=last["epoch"], sequence=last["sequence"])
              and valid == dict(valid=accessible), "final book identity/validity")
        actual_levels.append((side["side"], value["price_ticks"], value["displayed_lots"],
            value["consumed_lots"], value["available_lots"], value["known_at"]))
    snapshots = spec["request"]["order_bundle"]["liquidity_bundle"]["events"]
    retained = {(row["side"], row["price_ticks"]) for event in snapshots for row in event["levels"]}
    # Snapshot replacement zeros old levels rather than erasing their audit
    # tombstones; each final snapshot refreshes all retained level clocks.
    _need(sorted(actual_levels) == sorted((side, price, displayed.get((side, price), 0), 0,
          displayed.get((side, price), 0), last["available_at"]) for side, price in retained),
          "complete final source book including tombstones")
    counters = dict(zip(book.counter_names, book.counters, strict=True))
    _need({name: counters[name] for name in ("events", "consumptions", "lots_consumed", "gaps", "resets")}
          == dict(events=3, consumptions=3, lots_consumed=5, gaps=0, resets=0), "source consumption counters")
    _need(not any(book.queue_counters) and not book.queue_values.size, "unexpected market-order queue")
    _need(n.reservation_resources.size == 0 and o.reserve_counts.size == 0, "remaining reservation")
    return dict(status="PASS", fills=actual_fills, quote_spent_count=511, cash_count=19489,
        base_count=5, nav_count=19989, parent_completion=expected["parent_completion"],
        manifest_sha256=packet.manifest_sha256, validation="INDEPENDENT_SOURCE_FACTS_AND_FULL_SAVED_PACKET")


def _write_packet(packets, output, result, **kwargs):
    try:
        return packets.write_packet(output / "packet", result, **kwargs)
    except BaseException as error:
        # Preserve the original return separately; it cannot replace or certify
        # a rejected native packet, and no account is retried here.
        try:
            runtime = _support("runtime_installed")
            leaf = runtime.load_tool(ROOT, "night168_consumer").full_value
            runtime.retain_full(output, "uncertified-native-capture", result, leaf, limit=MAX_PACKET)
        except BaseException as custody_error:
            error.add_note("Uncertified diagnostic custody: " + type(custody_error).__qualname__ + ": " + str(custody_error))
        raise


def run(output_dir, capture_callback=None):
    """One account only; an existing output directory is a consumed attempt."""
    output = Path(output_dir)
    _need(output.is_absolute() and output.resolve() == output, "canonical absolute output directory")
    store = _support("campaign164_store")
    with store.directory(output.parent, create=True) as parent:
        os.mkdir(output.name, dir_fd=parent)
        os.fsync(parent)
    _need(capture_callback is None or callable(capture_callback), "capture callback")
    started = time.monotonic_ns()
    try:
        proof = preflight(output)
        spec, _, _ = _sealed()
        request, plan = build_request(spec), capture_plan(spec)
        endpoint = importlib.import_module("quantbt").QuantBTEndpoint.event_driven(
            **spec["future_transport"]["endpoint_kwargs"])
        binding = dict(request_sha256=proof["request_sha256"], source_entry_sha256=ENTRY_SHA256,
                       artifact_sha256=NATIVE_SHA256)
        _save(output, "intent.json", dict(status="DEBITED_BEFORE_CALL_NO_RETRY", native_accounts=1,
              native_account_ceiling=1, optimizer_calls=0, binding=binding))
        packets = _support("limited165.packets")
        try:
            result = endpoint.simulate(financial_request=request)
        except BaseException as error:
            _save(output, "native-error.json", dict(type=type(error).__qualname__, module=type(error).__module__,
                  message=str(error), traceback="".join(traceback.format_exception(error))))
            partial = getattr(error, "quantbt_financial_partial", None)
            # Capture the original exposed partial, once. Capture failure also
            # leaves the shared writer's create-only intent/failure receipts.
            _write_packet(packets, output, None if partial is None else SimpleNamespace(
                native=partial, metadata=None, observation_history=None), binding=binding,
                provenance=dict(kind="actual_native"), exception=error, capture_plan=plan)
            raise
        manifest = _write_packet(packets, output, result, binding=binding,
            provenance=dict(kind="actual_native"), capture_plan=plan)
        receipt = dict(status="FULL_PACKET_SAVED_BEFORE_ASSERTIONS", manifest_sha256=manifest["manifest_sha256"],
                       packet=str(output / "packet"), native_accounts=1)
        _save(output, "packet-saved.json", receipt)
        if capture_callback is not None:
            capture_callback(receipt)
        cold = packets.read_packet(output / "packet", manifest_sha256=manifest["manifest_sha256"])
        checked = validate_packet(cold, spec)
        result_proof = dict(schema="quantbt.runtime.pexec.result.v1", **checked, native_accounts=1,
            native_calls=1, optimizer_calls=0, call_proof=receipt, preflight=proof,
            elapsed_ns=time.monotonic_ns() - started, retry_authorized=False)
        _save(output, "result.json", result_proof)
        return result_proof
    except BaseException as error:
        _save(output, "failure.json", dict(status="FAIL_RETAINED_NO_RETRY", type=type(error).__qualname__,
              message=str(error), traceback="".join(traceback.format_exception(error)),
              native_accounts=int((output / "intent.json").exists()),
              packet_saved=(output / "packet-saved.json").exists(), retry_authorized=False))
        raise
