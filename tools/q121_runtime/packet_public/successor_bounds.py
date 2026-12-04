"""Finite normal-success bounds for the fifteen fixed Packet A V2 requests.

This is research admission arithmetic, not a renderer, matcher or account.
An authenticated caller seal is required in addition to semantic source guards.
No result/getter tree or measured synthetic JSON size is a proof input. Failure,
partial, getter-error and writer-overflow custody are deliberately not certified.
"""
import ast
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path

from ..limited165.actual_domains import fixed
from ..limited165.combined_goldens import ALGORITHM_SCHEMA, ORDER_SCHEMA
from ..limited165.combined_output import CombinedCounts, build_combined_layout, metadata_values
from ..limited165.wire_capture import object_layout
from ..limited165.wire_schema import Layout, deflate_upper, measure, wire_bounds
from .frontier_columns import FIELDS, FINGERPRINT, SCHEMA, TAG
from .n07_bounds import counts
from .n07_facts import ROLE, purposes
from .n07_getters import ENUMS
from .requests import ROOT, build, identity

FINANCIAL_CAP = 1024**2
PUBLIC_CAP = NORMAL_FORECAST = 2*1024**2
RAW_HEADER_CAP = 256*1024
SOURCE_COUNTS = dict(commands=16, orders=16, fills=25, reports=114,
    operations=123, postings=442, dispatches=348, snapshots=360, traces=160)
OCCURRENCES = dict(orders=413, order_requests=413, order_terminals=350,
                   children=290, policies=38, frontiers=55)
ROW_BUDGETS = dict(orders=840, order_requests=460, order_terminals=292,
                   children=324, policies=832)
ENGINE = "rust/crates/quantbt-engine/src/"
SEMANTIC_PROOF = "docs/upgrades/q121-16-5/NIGHT_PACKET_A_V2_NORMAL_SOURCE_PROOF.md"
SEMANTIC_SHA256 = "149647b6bbc4d0c7554b3c508384d0ecef58894b8054b2931080b341b40a82f8"
SOURCE_FILES = (
    SEMANTIC_PROOF,
    "src/quantbt/backends/_order_business_reporting.py",
    "src/quantbt/backends/_algorithm_reporting.py",
    "src/quantbt/backends/financial_replay_adapter.py", "src/quantbt/endpoint.py",
    "tools/q121_runtime/campaign164_store.py",
    "tools/q121_runtime/packet_public/requests.py",
    "tools/q121_runtime/packet_public/n07_facts.py",
    "tools/q121_runtime/packet_public/n07_bounds.py",
    "tools/q121_runtime/packet_public/n07_getters.py",
    "tools/q121_runtime/packet_public/frontier_columns.py",
    "tools/q121_runtime/limited165/combined_goldens.py",
    "tools/q121_runtime/limited165/combined_output.py",
    "tools/q121_runtime/limited165/actual_layout.py",
    "tools/q121_runtime/limited165/actual_domains.py",
    "tools/q121_runtime/limited165/actual_roster.json",
    "tools/q121_runtime/limited165/wire_schema.py",
    "tools/q121_runtime/limited165/wire_pretty.py",
    "tools/q121_runtime/limited165/packets.py",
    "tools/q121_runtime/pilot164/packet.py",
    "rust/native_event/src/order_output/frontiers.rs",
    "rust/native_event/src/order_output/algorithms.rs",
    "rust/native_event/src/order_output/execution_api.rs",
    "rust/native_event/src/financial_output.rs",
    "rust/native_event/src/financial_observations.rs",
    ENGINE+"orders/execution_v1/state.rs",
    ENGINE+"orders/execution_v1/types.rs",
    ENGINE+"orders/execution_v1/output.rs",
    ENGINE+"orders/execution_v1/algorithm_output.rs",
    ENGINE+"orders/algorithms_v1/state.rs",
    ENGINE+"orders/algorithms_v1/types.rs",
    ENGINE+"orders/algorithms_v1/execution.rs",
    ENGINE+"orders/algorithms_v1/protection.rs",
    ENGINE+"orders/algorithms_v1/reports.rs",
    ENGINE+"account/carry/orders/algorithms.rs",
    ENGINE+"account/carry/orders/scheduling.rs",
    ENGINE+"account/carry/orders/frontiers.rs",
    ENGINE+"account/carry/orders/matching.rs",
    ENGINE+"account/carry/orders/fills.rs",
    ENGINE+"account/carry/orders/resources.rs",
    ENGINE+"account/carry/orders/metadata.rs",
    ENGINE+"account/carry/orders/emission.rs",
    ENGINE+"account/carry/orders/reports.rs",
    ENGINE+"account/carry/observations.rs",
)


class Unknown(ValueError):
    """A required proof predicate is absent or invalidated."""


def require(ok, reason):
    if not ok:
        raise Unknown(reason)


def _tree(source):
    return ast.parse(source)


def _function(tree, name):
    found = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name]
    require(len(found) == 1, "unique source function: "+name)
    return found[0]


def _body(function):
    rows = list(function.body)
    if rows and isinstance(rows[0], ast.Expr) and isinstance(rows[0].value, ast.Constant) and isinstance(rows[0].value.value, str):
        rows.pop(0)
    return rows


def _same(node, statement):
    require(ast.dump(node) == ast.dump(_tree(statement).body[0]), "source statement: "+statement)


def _contains(tree, function, statement):
    nodes = ast.walk(_function(tree, function)) if function else ast.walk(tree)
    wanted = ast.dump(_tree(statement).body[0])
    require(any(ast.dump(n) == wanted for n in nodes), "source expression: "+statement)


def _whole_function(tree, source):
    expected = _tree(source).body[0]
    actual = _function(tree, expected.name)
    require(ast.dump(actual.args) == ast.dump(expected.args) and
            ast.dump(ast.Module(body=_body(actual), type_ignores=[])) ==
            ast.dump(ast.Module(body=_body(expected), type_ignores=[])),
            "closed renderer function: "+expected.name)


_ORDER = ("order_id", "task_id", "revision_id", "lifecycle", "pending_action",
          "quantities", "actual_fill_lots", "reservation_id", "reserved_resources")
_QUANTITY = ("original_total", "accepted_total", "filled", "leaves", "working",
             "pending_submission", "terminal_remainder")
_POLICY = ("policy_id", "known_at", "status", "reason", "quantities", "protection")
_POLICY_Q = ("original_target_count", "filled_count", "working_count", "pending_count",
             "unreleased_count", "terminal_unfilled_count", "actual_fill_lots", "exit_fill_lots")
_PROTECTION = ("open_protection_lots", "virtual_protection_lots", "exit_committed_lots",
               "pending_protection_lots", "actions")
_CHILD = ("policy_id", "order_id", "role", "filled_count", "working_count",
          "committed_count", "pending_action", "terminal")
_BALANCES = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")
_REQUEST = ("order_id", "account", "symbol", "side", "style", "tif", "expires_at",
            "demand_unit", "demand_count", "price_ticks", "flags")


def _renderer_guard(root):
    business = _tree((root/"src/quantbt/backends/_order_business_reporting.py").read_text())
    for name, value in (("_ORDER_FIELDS", _ORDER), ("_QUANTITIES", _QUANTITY),
                        ("_POLICY_FIELDS", _POLICY), ("_POLICY_QUANTITIES", _POLICY_Q),
                        ("_PROTECTION", _PROTECTION), ("_CHILD_FIELDS", _CHILD), ("_BALANCES", _BALANCES)):
        _contains(business, None, f"{name} = {value!r}")
    _whole_function(business, '''def _row(values, names):
    if type(values) not in (tuple, list) or len(values) != len(names):
        raise RuntimeError("native business/frontier row does not match schema v1")
    return dict(zip(names, values, strict=True))
''')
    _whole_function(business, '''def _owned(value):
    if value is None or type(value) in (int, str, bool):
        return value
    if type(value) in (tuple, list):
        return [_owned(item) for item in value]
    if type(value) is dict:
        return {name: _owned(item) for name, item in value.items()}
    raise RuntimeError("unsupported value in exact business/frontier output")
''')
    # These are structural predicates in addition to the authenticated full-file
    # seal. They establish every repeated projection used by the byte equations.
    for statement in (
        'result["orders"] = [_row(row, _ORDER_FIELDS) for row in source.orders]',
        'row["quantities"] = _row(row["quantities"], _QUANTITIES)',
        'row["pending_action"] = _row(row["pending_action"], ("command_id", "kind"))',
        'row["reserved_resources"] = [_row(amount, ("currency", "count")) for amount in row["reserved_resources"]]',
        'result["policies"] = [_row(row, _POLICY_FIELDS) for row in source.policies]',
        'row["quantities"] = _row(row["quantities"], _POLICY_QUANTITIES)',
        'row["protection"] = _row(row["protection"], _PROTECTION)',
        'result["children"] = [_row(row, _CHILD_FIELDS) for row in source.children]',
        f'result["order_requests"] = [_row(row, {_REQUEST!r}) for row in source.order_requests]',
        'row["flags"] = _row(row["flags"], ("reduce_only", "post_only"))',
        'result["order_terminals"] = [_row(row, ("order_id", "reason", "clocks", "economic_ordinal")) for row in source.order_terminals]',
        'row["clocks"] = _row(row["clocks"], ("economic_at", "available_at", "received_at"))',
        'return _owned(result)',
    ):
        _contains(business, "_frontier", statement)
    _contains(business, "business_response_report",
        'frontiers = None if orders.report_frontiers is None else [_frontier(row) for row in orders.report_frontiers]')
    adapter = _tree((root/"src/quantbt/backends/financial_replay_adapter.py").read_text())
    body = _body(_function(adapter, "summary"))
    require(len(body) == 8 and isinstance(body[0], ast.Assign) and
            all(isinstance(n, ast.If) and not n.orelse for n in body[1:7]),
            "closed summary top-level branches")
    _same(body[-1], "return report")
    _same(body[0], '''report = {
        "financial_contract": "native_currency_v1", "nav": self.native.nav,
        "collateral_adjusted_value": self.native.collateral_adjusted_value,
        "financial_status": self.native.status, "lifecycle_status": self.native.lifecycle_status,
        "carry_events": self.native.carry_visited, "carry_shortfalls": self.native.carry_shortfalls,
        "carry_rejected": self.native.carry_rejected, "outstanding": list(self.native.carry_outstanding),
        "performance_status": "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"}''')
    tests = ("self.observation_history is not None", '"funding_entitlement_policy" in self.metadata',
             'self.metadata.get("family_schema") is not None', 'self.metadata.get("product_schema") is not None',
             'self.metadata.get("risk_schema") is not None', 'self.metadata.get("order_schema") is not None')
    for node, expression in zip(body[1:7], tests, strict=True):
        require(ast.dump(node.test) == ast.dump(ast.parse(expression, mode="eval").body), "summary branch domain")
    _contains(adapter, "summary", 'report["orders"]["business_responses"] = business_response_report(orders, fidelity=self.metadata["business_response_fidelity"], include_frontiers=self.metadata.get("report_frontier_schema") is not None)')
    _contains(adapter, "summary", 'report["algorithms"] = algorithm_summary(algorithms)')
    _contains(adapter, "summary", 'algorithms = getattr(orders, "algorithms", None)')
    _contains(adapter, "summary", 'packages = getattr(orders, "packages", None)')
    _contains(adapter, "summary", 'liquidity = getattr(orders, "liquidity", None)')
    endpoint = _tree((root/"src/quantbt/endpoint.py").read_text())
    _contains(endpoint, "full_report", 'return self._require_result().summary()')
    _contains(endpoint, "full_report", 'if self.config.metadata.get("financial_contract") == "native_currency_v1":\n    if self.config.mode == "walk_forward":\n        return self._require_result().full_report(trading_days=trading_days, scope=scope, reporting=reporting)\n    if reporting is not None or scope != "auto":\n        raise ValueError("native-currency financial replay has no qualified performance-return panel")\n    return self._require_result().summary()')
    writer = _tree((root/"tools/q121_runtime/campaign164_store.py").read_text())
    _contains(writer, "json_bytes", 'return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\\n").encode("utf-8")')


def _source_guard(root, trusted_pins):
    require(type(trusted_pins) is dict, "UNKNOWN: caller-authenticated immutable source seal required")
    for name in SOURCE_FILES:
        path = root/name
        require(not path.is_symlink() and path.is_file(), "protected source: "+name)
        require(name in trusted_pins and sha256(path.read_bytes()).hexdigest() == trusted_pins[name],
                "authenticated source pin: "+name)
    require(sha256((root/SEMANTIC_PROOF).read_bytes()).hexdigest() == SEMANTIC_SHA256,
            "reviewed finite source-induction witness")
    _renderer_guard(root)
    clauses = {
        ENGINE+"orders/execution_v1/state.rs": ("next_report: 1,", "next_operation: 1 << 61,", "next_event: 1 << 57,"),
        ENGINE+"orders/algorithms_v1/execution.rs": (
            "self.actions + 1 + self.cancel_reserve() + usize::from(new_child)",
            "<= self.spec.maximum_actions", "locus" if False else "fn can_discretionary_action"),
        ENGINE+"orders/algorithms_v1/state.rs": ("let bound = self.spec.maximum_actions * 8 + 32;",),
        ENGINE+"account/carry/orders/scheduling.rs": ("let latency = if local || declared", "frontier\n                    .microstep\n                    .checked_add(1)"),
        ENGINE+"account/carry/orders/algorithms.rs": ("locus == AlgorithmLocusV1::Native,",),
        ENGINE+"account/carry/orders/frontiers.rs": (".filter(|state| state.spec().locus == actor)", "state.trace.clear();"),
        ENGINE+"account/carry/observations.rs": ("self.flush_observation_grids(node.at.ts.0, false)?;", "if flow { 3 } else { 1 }"),
    }
    for name, needles in clauses.items():
        source = (root/name).read_text()
        require(all(text in source for text in needles), "source transition clause: "+name)
    codec = _tree((root/"tools/q121_runtime/packet_public/frontier_columns.py").read_text())
    _contains(codec, None, "MAX_ROWS, MAX_BYTES, MAX_NODES = 128, 4*1024**2, 250000")
    for statement in (
        'raw = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode()',
        'return capture_array(np.frombuffer(raw, dtype="uint8"))',
        'encoded = [array(column) for column in columns]', 'dictionary = array(strings)'):
        _contains(codec, "capture", statement)
    require(len(FIELDS) == 19 and len(set(FIELDS)) == 19, "nineteen frontier columns plus dictionary")


def cardinality_proof():
    """Independent fanout equations; input caps are not completion proofs."""
    c, o, q, u, n, b = 16, 16, 25, 4, 3, 2
    r = 2*c+2*q+2*o
    wakes = r+n+2
    events = 3+b+u+2*n+c+(c+1)*u+o+r+wakes
    require((r, events, events+12) == (114, 348, 360), "source fanout arithmetic")
    # Eleven retries: live TP reserves one cancellation slot, and every new
    # stop needs its own slot. Actions4..14 are places; action15 cancels TP.
    retries = len([actions for actions in range(3, 16) if actions+1+1+1 <= 16])
    require(retries == 11, "discretionary action/cancel reserve")
    retry_orders = sum(range(4, 15))
    client_orders = 1+1+2+3+3+retry_orders+14
    native_orders = 1+2+3+3+retry_orders+14
    wake_orders = 1+1+1+2+2+3+3+4+sum(range(5, 15))+14+14+14
    terminal_rows = (1+1+2+sum(range(3, 14))+14) + (
        1+1+1+2+sum(range(3, 14))+14) + (5+2+sum(range(3, 13))+13+14+14)
    literal = dict(orders=client_orders+native_orders+wake_orders,
        order_requests=client_orders+native_orders+wake_orders,
        order_terminals=terminal_rows, children=native_orders+wake_orders, policies=37, frontiers=54)
    expected = {key: value+(1 if key in ("policies", "frontiers") else 14) for key, value in literal.items()}
    require(expected == OCCURRENCES, "independent G02 future occurrence equations")
    for case in ("G01", "G02", "G03"):
        for variant in ("literal", "future", "default"):
            row = counts(case, variant)
            require(row["dispatches"] <= events and row["history_snapshots"] <= events+12,
                    "authored table vs independent dispatch envelope")
            if case != "G02" and variant != "default":
                # G01 has<=7 reports; G03<=9. Native captures exclude fills;
                # one wake per new report/observation plus initial/deadline.
                require(row["orders"] <= 4 and row["frontiers"] <= 32,
                        "non-G02 four-order/32-frontier reachable table")
            for key, count_key in (("orders", "frontier_order_rows"), ("order_requests", "frontier_request_rows"),
                                   ("order_terminals", "frontier_terminal_rows"), ("children", "frontier_child_rows"),
                                   ("policies", "frontier_policy_rows"), ("frontiers", "frontiers")):
                require(row[count_key] <= OCCURRENCES[key], "reachable occurrence bound: "+key)
    return dict(SOURCE_COUNTS, occurrences=dict(OCCURRENCES), normal_success_only=True,
                completion_not_inferred_from_retention_cap=True)


@dataclass(frozen=True)
class JsonDomain:
    """Serialized-byte grammar, not a representative result or JSON payload."""
    kind: str
    size: int = 0
    fields: tuple = ()
    count: int = 0
    item: object = None
    nullable: bool = False


def _num(maximum, nullable=False):
    return JsonDomain("scalar", len(str(maximum)), nullable=nullable)


def _strings(*values, nullable=False):
    return JsonDomain("scalar", max(len(json.dumps(v, ensure_ascii=True)) for v in values), nullable=nullable)


def _obj(**fields):
    return JsonDomain("object", fields=tuple(fields.items()))


def _seq(item, count):
    return JsonDomain("list", count=count, item=item)


def _pretty(node, depth=0):
    require(depth <= 24, "JSON grammar depth")
    if node.kind == "scalar":
        result = node.size
    elif node.kind == "object":
        n = len(node.fields)
        result = 2 if not n else (2+sum(len(json.dumps(k))+2+_pretty(v, depth+1) for k, v in node.fields)
            +n-1+n*(1+2*(depth+1))+1+2*depth)
    elif node.kind == "list":
        n = node.count
        result = 2 if not n else (2+n*_pretty(node.item, depth+1)+n-1+n*(1+2*(depth+1))+1+2*depth)
    else:
        raise Unknown("UNKNOWN JSON domain")
    return max(result, 4) if node.nullable else result


def outside_financial_grammar():
    """Every non-frontier summary field on the pinned no-family/risk route."""
    integer, boolean = _num((1 << 64)-1), JsonDomain("scalar", 5)
    empty = _seq(_num(0), 0)
    number = JsonDomain("scalar", 32, nullable=True)
    schema = {name: cols for name, _, _, cols in ALGORITHM_SCHEMA}
    task = dict((name, integer) for name in schema["task_ids"])
    task.update(policy=_strings("bracket"), locus=_strings("native_modeled"),
        quantity_unit=_strings("lots"),
        clock_ns=_obj(**{name: replace(integer, nullable=True) for name in schema["task_times"]}),
        counts=_obj(**{name: integer for name in schema["task_values"]}),
        actor_known_status=_strings("Waiting", "Running", "Complete", "Incomplete"),
        actual_entry_task_status=_strings("COMPLETE"),
        reason=_strings("MAXIMUM_ACTIONS", "KNOWN_CANCEL_REJECTED", "DEADLINE_INCOMPLETE", "KNOWN_TARGET_FILLED", nullable=True),
        actual_original_completion=number, trace_dropped=integer)
    response = _obj(event_id=integer, source_id=integer, source_sequence=integer,
        command_id=integer, order_id=integer, revision_id=integer,
        clocks=_obj(economic_at=integer, effective_at=integer, available_at=integer, received_at=integer),
        microstep=integer, outcome=_strings("place_accepted", "place_rejected", "cancel_accepted", "cancel_rejected"),
        pending=boolean, resolved=boolean)
    business = _obj(schema_version=integer, fidelity=_strings("declared_modeled_business_responses_v1"),
        response_count=integer, pending_count=integer, resolved_count=integer,
        frontier_count=replace(integer, nullable=True), responses=_seq(response, 2), frontiers=empty,
        scope=_strings("OWNED_AUDIT_NOT_A_STRATEGY_EXCHANGE_STATE_GETTER"))
    orders = dict((name, integer) for name in ("schema_version", "profile_revision", "order_count", "command_count",
        "report_count", "original_fill_count", "correction_count", "rejected_command_count"))
    orders.update(report_detail_status=_strings("AVAILABLE", "OMITTED_BY_RETENTION"),
        completion_unit_policy=_strings("DECLARED_DEMAND_UNIT_NOT_SUM_OF_MIXED_LEGS"), business_responses=business)
    root = _obj(financial_contract=_strings("native_currency_v1"), nav=number, collateral_adjusted_value=number,
        financial_status=_strings("COMPLETE"), lifecycle_status=_strings("NO_OUTSTANDING_OBLIGATIONS"),
        carry_events=integer, carry_shortfalls=integer, carry_rejected=integer, outstanding=empty,
        performance_status=_strings("UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"),
        financial_observations=_obj(schema_version=integer, complete=boolean,
            snapshot_count=integer, valid_snapshot_count=integer,
            flow_return_status=_strings("FACTS_ONLY_REQUIRES_FLOW_AND_COST_RECONCILIATION")),
        funding_entitlement_policy=_strings("declared_timely_snapshot_phase_v1"), orders=_obj(**orders),
        algorithms=_obj(schema_version=integer, tasks=_seq(_obj(**task), 1),
            detail_status=_strings("OMITTED_BY_RETENTION", "PARTIAL_TRACE", "AVAILABLE"),
            completion_scope=_strings("ORIGINAL_ENTRY_TASK_DEMAND_NOT_PROTECTION_FLATNESS_OR_PACKAGE_COMPLETION"),
            financial_scope=_strings("GROSS_EXECUTED_LOTS_NOT_NET_SPENDABLE_BALANCE"),
            native_profile_scope=_strings("GENERIC_MODELED_NO_VENUE_MAPPING_CERTIFICATE"),
            calibration_status=_strings("NOT_CERTIFIED")))
    amount = _pretty(root)+1
    require(amount <= 16384, "complete outside-frontier summary grammar")
    return dict(bytes=amount, budget=16384, includes_all_non_frontier_summary_fields=True,
        empty_frontiers_charged_separately=True, value_domain="SOURCE_GRAMMAR_NOT_RENDERER_MEASUREMENT")


def financial_proof():
    """Named renderer grammar + aggregate occurrences, not synthetic byte size."""
    boolean = JsonDomain("scalar", 5)
    empty = _seq(_num(0), 0)
    clock = _obj(economic_at=_num(100), available_at=_num(100), received_at=_num(100))
    qty = _obj(**{key: _num(10) for key in _QUANTITY})
    pending = replace(_obj(command_id=_num(10016), kind=_strings("submit", "cancel")), nullable=True)
    resource = _obj(currency=_num(1), count=_num(1000))
    order = _obj(order_id=_num(10016), task_id=_num(77), revision_id=_num(1),
        lifecycle=_strings("Created", "Submitted", "Working", "PartiallyFilled", "Filled", "Rejected", "Expired", "Canceled"),
        pending_action=pending, quantities=qty, actual_fill_lots=_num(10),
        reservation_id=_num((1 << 61)+123, True), reserved_resources=_seq(resource, 1))
    request = _obj(order_id=_num(10016), account=_num(0), symbol=_num(0), side=JsonDomain("scalar", 2),
        style=_strings("limit"), tif=_strings("gtc", "gtd"), expires_at=_num(100, True),
        demand_unit=_strings("lots"), demand_count=_num(10), price_ticks=_num(120),
        flags=_obj(reduce_only=boolean, post_only=boolean))
    terminal = _obj(order_id=_num(10016), reason=_strings("Filled", "Rejected", "Expired", "Canceled"),
                    clocks=clock, economic_ordinal=_num(4*348, True))
    child = _obj(policy_id=_num(1), order_id=_num(10016), role=_strings(*ROLE), filled_count=_num(10),
                 working_count=_num(10), committed_count=_num(10),
                 pending_action=_strings("submit", "cancel", nullable=True), terminal=boolean)
    policy = _obj(policy_id=_num(1), known_at=_num(100, True),
        status=_strings("Waiting", "Running", "Complete", "Incomplete"),
        reason=_strings("MAXIMUM_ACTIONS", "KNOWN_CANCEL_REJECTED", "DEADLINE_INCOMPLETE", "KNOWN_TARGET_FILLED", nullable=True),
        quantities=_obj(**{key: _num(10) for key in _POLICY_Q}),
        protection=_obj(**{key: _num(16 if key == "actions" else 10) for key in _PROTECTION}))
    rows = dict(orders=order, order_requests=request, order_terminals=terminal, children=child, policies=policy)
    # Row objects occur at depth6. Each list contributes <=14B per element
    # for comma/newline/indent, plus a fixed closing cost charged below.
    derived = {key: _pretty(node, 6)+14 for key, node in rows.items()}
    for key, amount in derived.items():
        require(amount <= ROW_BUDGETS[key], "financial row grammar exceeds budget: "+key)
    balances = _seq(_obj(account=_num(0), currency=_num(1),
        counts=_obj(**{key: _num(2200) for key in _BALANCES})), 2)
    frontier = _obj(schema_version=_num(1), event_id=_num((1 << 58)-1), report_id=_num(114, True),
        at=_num(100), microstep=_num(348),
        phase=_strings("native_report_applied", "client_report_applied", "corrective_dispatch_completed"),
        actor=_strings("native", "client"), committed_operation_id=_num((1 << 61)+123, True),
        clocks=clock, dispatch_clocks=clock, balances=balances, known_balances=balances,
        positions=empty, known_positions=empty, orders=empty, policies=empty, children=empty,
        order_requests=empty, order_terminals=empty)
    # Five repeated lists add<=10B closing overhead each; the frontier list
    # adds<=10B per element. No nested row field is removed from the grammar.
    base = _pretty(frontier, 4)+60
    require(base <= 4096, "financial frontier scalar/balance grammar")
    # The fixed summary contains one task (6IDs,5clocks,20counts), one history
    # counter record and <=2 response records. No raw history/trace/metadata is
    # projected. Reserve 16KiB; guard the source branch structure separately.
    outside_proof = outside_financial_grammar()
    outside = outside_proof["budget"]
    total = sum(OCCURRENCES[key]*ROW_BUDGETS[key] for key in rows)+55*4096+outside
    require(total == 1006340 and total <= FINANCIAL_CAP, "financial full-projection byte inequality")
    return dict(status="FINITE_CONDITIONAL_SOURCE_UPPER", bytes=total,
        row_grammar_bytes=derived, row_budget_bytes=dict(ROW_BUDGETS), frontier_base_bytes=base,
        outside_frontier_budget_bytes=outside, outside_frontier_grammar=outside_proof, cap_bytes=FINANCIAL_CAP,
        projection="json_bytes(endpoint.full_report()) == json_bytes(result.summary())",
        public_bytes=total, public_cap_bytes=PUBLIC_CAP,
        measured_result_bytes_used=False,
        unresolved=["reachable path/string-domain semantic closure requires reviewed source seal"])


def _literal(value):
    if value is None:
        return Layout("null")
    if type(value) is bool:
        return Layout("bool")
    if type(value) is int:
        return Layout("int", maximum=max(1, abs(value).bit_length()))
    if type(value) is str:
        require(value.isascii() and all(32 <= ord(c) <= 126 for c in value) and
                value.count('"')+value.count("\\") <= 2, "closed literal ASCII grammar")
        return Layout("str", maximum=max(1, len(value)), text_domain="printable_ascii_2escapes")
    if type(value) in (tuple, list):
        return fixed(tuple(_literal(v) for v in value))
    require(type(value) is dict, "closed literal layout")
    return object_layout(**{key: _literal(v) for key, v in value.items()})


def _ascii(size, *, nullable=False):
    return Layout("str", maximum=size, text_domain="printable_ascii_2escapes", nullable=nullable)


def _list(item, maximum, *, nullable=False):
    return Layout("list", item=item, maximum=maximum, nullable=nullable)


def _codec_layout(frontiers=128, orders=16):
    # Compact codec grammar: dictionary substitutions {"s":i}, i<64. Empty
    # positions, one reserve currency per spot order, seven count buckets.
    sizes = dict(orders=2+101*orders, children=2+49*orders,
        order_requests=2+73*orders, order_terminals=2+41*orders, policies=100,
        balances=88, known_balances=88, clocks=13, dispatch_clocks=13,
        positions=2, known_positions=2, schema_version=1, event_id=18,
        report_id=4, at=3, microstep=3, phase=8, actor=8, committed_operation_id=19)
    require(set(sizes) == set(FIELDS), "complete V2 column-width roster")
    columns = {name: 2+frontiers*(sizes[name]+1) for name in FIELDS}
    dictionary = 4096  # <=64 closed ASCII strings, each<=32B, including quotes.
    nodes = frontiers*(96*orders+256)
    require(nodes <= 250000, "codec expanded node count")
    total = sum(columns.values())+dictionary
    require(total < 768*1024, "codec complete raw byte columns")
    arrays = tuple(Layout("array", dtype="uint8", shape=(columns[name],)) for name in FIELDS)
    # Same-length surrogate is only a byte-bound grammar, never a capture schema.
    surrogate = "x"+TAG[1:]
    require(len(json.dumps(surrogate)) == len(json.dumps(TAG)), "tag surrogate byte equality")
    layout = object_layout(**{surrogate: object_layout(schema=_literal(SCHEMA), fingerprint=_literal(FINGERPRINT),
        fields=_literal(list(FIELDS)), rows=Layout("int", maximum=8), columns=fixed(arrays),
        strings=Layout("array", dtype="uint8", shape=(dictionary,)))})
    return layout, dict(column_bytes=columns, dictionary_bytes=dictionary, total_bytes=total,
                        arrays=20, expanded_nodes=nodes)


def normal_layout(request):
    """Complete normal wire domain; source qualification is separate."""
    c = CombinedCounts(16, 16, 25, 114, 123, 442, 1, 160, 0, 0, 0, 0, 2, 1, 0, 360)
    meta = metadata_values(request)
    response = request.financial.order_bundle.business_response_plan
    meta.update(business_response_schema=None if response is None else 1,
        business_response_fidelity=None if response is None else response.fidelity,
        report_frontier_schema=None if response is None else 1)
    base = build_combined_layout(c, metadata=_literal(meta), risk=Layout("null"))
    native = dict(base.native.fields)
    order_node = native["order_execution"]
    order = dict(order_node.fields)
    algo_node = order["algorithms"]
    algo = dict(algo_node.fields)
    algo.update(array_schema=_literal([(n, d, w, list(cols)) for n, d, w, cols in ALGORITHM_SCHEMA]),
        trace_descriptions=_list(_ascii(512), 160, nullable=True),
        trace_kinds=_list(_ascii(32), 160, nullable=True), child_roles=_list(_ascii(32), 16, nullable=True))
    for name in ("locus", "quantity_unit", "policy_kind", "known_status", "actual_status", "reasons"):
        algo[name] = _list(_ascii(128, nullable=name == "reasons"), 1)
    order.update(algorithms=replace(algo_node, fields=tuple(sorted(algo.items()))),
        packages=Layout("null"), liquidity=Layout("null"),
        array_schema=_literal([(n, d, w, list(cols)) for n, d, w, cols in ORDER_SCHEMA]),
        enum_schema=_literal(ENUMS), instrument_quantum_exact=_literal(["1", "1"]),
        fee_rate_exact=_literal([]), definition_aliases=_literal(["symbol:0"]),
        command_early_rejections=_list(_ascii(128, nullable=True), 16),
        report_reasons=_list(_ascii(128, nullable=True), 114, nullable=True))
    for name in ("account_report_ids", "account_report_times", "account_operation_ids", "account_report_delivered"):
        order[name] = replace(order[name], shape=(0,))
    order["account_operation_ptr"] = replace(order["account_operation_ptr"], shape=(1,))
    codec, column_proof = _codec_layout()
    order["report_frontiers"] = Layout("null") if response is None else codec
    response_row = fixed((Layout("int", maximum=64),)*6 + (
        fixed((Layout("int", maximum=7),)*4), Layout("int", maximum=10), _ascii(32), Layout("bool"), Layout("bool")))
    order["business_responses"] = Layout("null") if response is None else _list(response_row, len(response.responses))
    native.update(order_execution=replace(order_node, fields=tuple(sorted(order.items()))), risk_summary=Layout("null"),
        valuation_issues=_literal([]), risk_discrepancies=_literal([]), carry_outstanding=_literal([]),
        fx_validity_schema=_literal([
            ("fx_validity_ids", "uint64", ["asset", "event_id", "source_id", "source_sequence"]),
            ("fx_validity_metadata", "int64", ["economic_at", "available_at", "received_at", "revision", "invalid_reason"])]))
    # No position instrument, risk profile, fee schedule or separate account
    # event is configured. These are absent domains, not unavailable references.
    empty_arrays = ("position_posting_keys", "position_posting_lots", "position_posting_basis",
                    "risk_unit_keys", "risk_unit_values", "risk_unit_valid")
    for name in empty_arrays:
        native[name] = replace(native[name], shape=(0,))
    for name in ("status", "lifecycle_status", "withdrawable_status", "available_margin_status"):
        native[name] = _ascii(128)
    hist = dict(native["observation_history"].fields)
    hist["issues"] = _list(_literal([]), 360)
    native["observation_history"] = replace(native["observation_history"], fields=tuple(sorted(hist.items())))
    history = dict(base.history.fields)
    header = dict(history["header"].fields)
    header["issues"] = _list(_literal([]), 360)
    history["header"] = replace(history["header"], fields=tuple(sorted(header.items())))
    if request.financial.retention != "audit":
        for name in tuple(order):
            if name.startswith(("report_", "account_report_", "account_operation_")) and name != "report_frontiers":
                order[name] = Layout("null")
        for name in ("child_ids", "child_values", "child_roles", "trace_ids", "trace_id_valid",
                     "trace_values", "trace_valid", "trace_kinds", "trace_descriptions"):
            algo[name] = Layout("null")
        order["algorithms"] = replace(algo_node, fields=tuple(sorted(algo.items())))
        native["order_execution"] = replace(order_node, fields=tuple(sorted(order.items())))
        for name in ("posting_metadata", "posting_counts"):
            native[name] = replace(native[name], shape=(0,))
    root = object_layout(native=replace(base.native, fields=tuple(sorted(native.items()))),
        metadata=_literal(meta), observation_history=replace(base.history, fields=tuple(sorted(history.items()))),
        exception=Layout("null"), capture_errors=_literal([]))
    return root, column_proof


def wire_proof(request):
    layout, columns = normal_layout(request)
    bound = wire_bounds(layout, header_mode="indent2_v1")
    conditions = dict(arrays=bound.get("array_count", 257) <= 256,
        header=bound.get("header_bytes", RAW_HEADER_CAP+1) <= RAW_HEADER_CAP,
        native_payload=bound.get("header_bytes", NORMAL_FORECAST)+bound.get("archive_bytes", NORMAL_FORECAST) <= NORMAL_FORECAST,
        outer_encoded=bound.get("encoded_bytes", NORMAL_FORECAST+1) <= NORMAL_FORECAST,
        depth=measure(layout)[5] <= 24)
    return dict(status="FINITE_DECLARED_NORMAL_DOMAIN" if all(conditions.values()) else "HOLD_NORMAL_WIRE",
        bounds=bound, predicates=conditions, columns=columns,
        successful_normal_domain_only=True, source_qualification_separate=True,
        normal_wire_forecast_bytes=NORMAL_FORECAST, caps_changed=False)


def certificate(case, *, variant="literal", retention="audit", request=None, root=ROOT, trusted_pins=None):
    """Fail closed: finite domains never constitute native/error admission."""
    row = dict(case=case, variant=variant, retention=retention)
    report = dict(schema="quantbt.packet_a.successor_bounds.v1", request=row,
        status="HOLD_SOURCE_CERTIFICATE", native_execution_authorized=False,
        primary_v1_financial_cap_unchanged=True, measured_result_bytes_used=False,
        complete_error_custody_certified=False)
    unknown = []
    try:
        require(any(all(p[k] == v for k, v in row.items()) for p in purposes()), "exactly fifteen registered purposes")
        expected = build(case, variant=variant, retention=retention)
        request = expected if request is None else request
        require(identity(request) == identity(expected), "exact registered request identity")
        report["request_sha256"] = identity(request)
        report["cardinality"] = cardinality_proof()
        report["financial"] = financial_proof()
        report["wire"] = wire_proof(request)
        if not all(report["wire"]["predicates"].values()):
            unknown.append("normal header/wire inequality does not pass")
        _source_guard(Path(root), trusted_pins)
        report["financial"]["unresolved"] = []
        report["financial"]["source_obligation_discharged_by"] = SEMANTIC_PROOF
        report["source_semantics"] = dict(witness=SEMANTIC_PROOF, sha256=SEMANTIC_SHA256,
            status="REVIEWED_FINITE_INDUCTION_BOUND_TO_SOURCE_SEAL")
    except (Unknown, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        unknown.append(str(error))
        if "financial" in report:
            unknown.extend(report["financial"]["unresolved"])
    report["unresolved"] = sorted(set(unknown))
    # The independent normal-header computation is useful while remaining
    # finite semantic/catalogue obligations are visible. Do not relabel a
    # trusted hash or successful synthetic size as their missing proof.
    report["normal_source_certified"] = not unknown
    if not unknown:
        report["status"] = "PROVED_NORMAL_SOURCE_BOUNDS_ONLY"
    return report


def error_header_headroom(
    normal_header_upper,
    *,
    partial_native_subset_proved=False,
    error_object_json_upper=None,
    capture_errors_json_upper=None,
    encoded_trace_json_upper=None,
    wrapper_json_upper=None,
    error_catalogue_source_proved=False,
):
    """Compose encoded header bounds, not unescaped message byte lengths.

    The catalogue owner must include keys, indentation, separators, escaping,
    and all four traceback frames.  The trace term is separate: `_encode` can
    emit a JSON string in addition to the ordinary error object.  A nominal
    8 KiB trace allowance is not an upper bound.  This function composes caller
    proofs; it does not independently attest either source proof.
    """
    cap = 256 * 1024
    if type(normal_header_upper) is not int or normal_header_upper < 0:
        raise ValueError("normal_header_upper must be a nonnegative integer")
    terms = {
        "error_object_json_upper": error_object_json_upper,
        "capture_errors_json_upper": capture_errors_json_upper,
        "encoded_trace_json_upper": encoded_trace_json_upper,
        "wrapper_json_upper": wrapper_json_upper,
    }
    gaps = []
    if not partial_native_subset_proved:
        gaps.append("partial native header is not proved a subset of normal")
    if not error_catalogue_source_proved:
        gaps.append("bounded error catalogue/four-frame source proof missing")
    for name, value in terms.items():
        if value is None:
            gaps.append(name + " missing (zero is permitted only if proved)")
        elif type(value) is not int or value < 0:
            raise ValueError(name + " must be a nonnegative integer or None")
    extra = None if any(v is None for v in terms.values()) else sum(terms.values())
    partial = None if extra is None else normal_header_upper + extra
    if normal_header_upper > cap:
        gaps.append("normal header upper exceeds unchanged 256 KiB cap")
    if partial is not None and partial > cap:
        gaps.append("partial/error header upper exceeds unchanged 256 KiB cap")
    return {
        "status": "UNKNOWN" if gaps else "FINITE_CONDITIONAL_HEADER_UPPER",
        "normal_header_upper": normal_header_upper,
        "header_cap": cap,
        "remaining_error_headroom": cap - normal_header_upper,
        "error_terms": terms,
        "additional_error_header_upper": extra,
        "partial_error_header_upper": partial,
        "remaining_after_error": None if partial is None else cap - partial,
        "proof_obligations": gaps,
        "native_execution_authorized": False,
        "scope": "V2 twenty-column codec only; primary V1 limits unchanged",
    }


def normal_header_headroom(request):
    """Expose the declared normal Layout's upper and unused header budget.

    `wire_bounds` checks depth in its status but does not return a `depth` key.
    These are bounds on the declared Layout, not native observations or a
    replacement for the source guard/cardinality proof in `certificate`.
    """
    layout = normal_layout(request)[0]
    bound = wire_bounds(layout, header_mode="indent2_v1")
    upper = bound.get("header_bytes")
    if type(upper) is not int or upper < 0:
        return {
            "status": "UNKNOWN",
            "proof_obligations": ["wire_bounds supplied no finite header upper"],
            "native_execution_authorized": False,
        }
    result = error_header_headroom(upper)
    result.update({
        "normal_layout_status": bound.get("status"),
        "normal_array_count": bound.get("array_count"),
        "normal_encoded_bytes": bound.get("encoded_bytes"),
        "normal_depth_checked": bound.get("status") == "DECLARED_WIRE_DOMAIN_FITS",
        "array_count_scope": "V2 twenty-column codec; at most 193 occurrences",
        "normal_header_fits": upper <= 256 * 1024,
        "normal_array_count_fits": (
            type(bound.get("array_count")) is int and bound["array_count"] <= 193
        ),
        "source_certified": False,
    })
    return result
