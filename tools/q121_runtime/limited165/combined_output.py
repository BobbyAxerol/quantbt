"""Cold combined-output proof obligations, not a financial admission grant.

No saved result/schema payload is read. The source-pinned roster, existing
Layout/CapturePlan and packet writer remain the only output/codec contracts.
Numeric formulas below are conservative envelopes, not predicted outcomes.
In particular a retained-history cap does not prove successful collection.
"""
from dataclasses import asdict, dataclass, replace
import hashlib
import json
from pathlib import Path

from .actual_domains import domain, fixed
from .actual_layout import build_layout
from .wire_capture import CapturePlan, object_layout
from .wire_schema import Layout, MaskLink, fingerprint, natural, native_layout, need, roster

ROOT = Path(__file__).resolve().parents[3]
DESIGN = "docs/upgrades/q121-16-5/g_request_designs.json"
DESIGN_SHA256 = "9e113b6abb4040e7a734ee59463880087dc8d8ff324a40e763ee124e57a2bd10"
_ENGINE = "rust/crates/quantbt-engine/src/"
_NATIVE = "rust/native_event/src/"
_BACKEND = "src/quantbt/backends/"
EXTRA_PINS = {
    "tools/q121_runtime/limited165/combined_requests.py": "07dc79d4e9fb711ff34f9240394b3dd7ee4fff369bd366a84db4192418e909cf",
    "tools/q121_runtime/limited165/wire_capture.py": "9b2cb0582a97e5ba9b2aba0a9a4b09032fcd7c9363b682b3a17cc86d04a0d2f0",
    "tools/q121_runtime/limited165/wire_schema.py": "8c78c790fd48757fb24940d43477ceeebc8aa3a3eb69bf71fc03f4d2d89da19c",
    "tools/q121_runtime/limited165/actual_layout.py": "f4453412c06bb1475dc717550e1e7cfbffe78c3864623519e8fa842bda9b7160",
    _NATIVE + "order_request/mod.rs": "1ac6d19fdfbf4b42a6d709008a7c46cfb0e3ac99e95adc8afb4e2a5cf634fa4c",
    _NATIVE + "order_request/packages.rs": "d5accac5281357f2ca66eab32f76e337c38bf85f9648d493f7564e1f29283fb3",
    _NATIVE + "order_output/account.rs": "9e26cd973983d18c9380eb011c7ab75c41b8bff6482c125eada5e70a6455950f",
    _NATIVE + "order_output/commands.rs": "17427cfc98f0476e16b28f9b28b3e2184b0ebd4111272b2ccf0f64e27f4f1bbe",
    _NATIVE + "order_output/orders.rs": "c89116af543fad3322e729e321eecb30200e7629b9c8629ee147e9bc127c5066",
    _NATIVE + "order_output/reports.rs": "a5c82944beb79bf805d31a037e54a86a873671cc2d5b393693d509f0c99e16e0",
    _NATIVE + "order_output/instruments.rs": "e1a16e0fda5b22fa8cc8ba1b66963394e66287e01b5e3ea3ced06127abe19bab",
    _NATIVE + "order_output/rules.rs": "4e3d4c0e115f2c2ed8967f9a8aff1798c2dbfe1f9e6faa5de62f60985b167187",
    _NATIVE + "risk_output.rs": "33925308151297f15ad6304f44fac9bf7a4b7581e01d4b43e47090b396c8f50e",
    _NATIVE + "financial_replay.rs": "6c6572a34f3cff688185f61dd9f15db647d5769d099f946a8b62bef4657d4051",
    _ENGINE + "orders/algorithms_v1/types.rs": "6f4e6dc1ffe84e19bf45bbde0be93ff7add7d2d33569027ba35d9f2082803b75",
    _ENGINE + "orders/execution_v1/types.rs": "bcf2f68f95205d8ca8066afcf441662dec8f073caecfd75afdb318447e641e0b",
    _ENGINE + "account/carry/orders/fills.rs": "1f5c2d64c20c84a6f11303a79df190f66d2b3a7f984060db453ca64e815644af",
    _ENGINE + "account/carry/orders/matching.rs": "b57c78af15344fbb17995bc7b370b63130bf0acf1e98505b155d4c04c7dc8f9b",
    _ENGINE + "account/carry/orders/reports.rs": "91d4a0f2976ae6d2a584452d4748f842f167574192d5312141d9db8e46d9fe24",
    _ENGINE + "account/carry/orders/algorithm_reports.rs": "04ab3452e9262a796009f4d51e45697fe847e823161ac2ab12e49c6accf625c9",
    _ENGINE + "account/carry/orders/emission.rs": "8fb82fca079ee93c77b5cee87e6012e727ccbacab7fd55805d207413ca2b08ae",
    _ENGINE + "account/carry/orders/packages/atomic_helpers.rs": "f98fbb7c322947c8d44fddd2b3d500def056f6468274f0ea517fc2270ddedb3e",
    _ENGINE + "account/carry/orders/packages/adverse.rs": "6650581b7364cb6acb9403d854ffb9f4323b7ddf7e283b48738903dca7073f3b",
    _ENGINE + "account/carry/orders/packages/sync.rs": "0d764c313a26c7a7475352ccbbefb50a64385bbe122c002520eb0322b77db8ed",
    _ENGINE + "account/carry/observations.rs": "90837949a1d1ab687af5d2e43c28304570abf841d27e6c10f88b0b50560c979a",
    _ENGINE + "account/native_currency/observations.rs": "309ddbdc47b23a6d91341fe6e753eec057020b510f1b64de63b9f4fef73d87bb",
    _ENGINE + "account/native_currency/operations.rs": "ba91ce8fa48cc10e4cff25072f07f0433bf1867e500768739e23590c519fcaa1",
    _ENGINE + "account/native_currency/valuation.rs": "0acccfe7ea8015c5120f76cc3f271bad809ba5214192d82bda5c947a4c77d1a4",
    _ENGINE + "account/risk/types.rs": "613cfce87cc684c74dae6374c4de0e8b27e27a650c3e760324e5b38a21aed397",
    _ENGINE + "account/risk/envelope.rs": "8903534b355910a3e0eacd1c0a783dd65aa94e82ebb623e8e31781dc3a939226",
    _BACKEND + "financial_observations.py": "0d2b7b3ea03fadd24ab2e7c95fcc6c282c1fcf3bc4fc4811e868321351b94e3e",
    _BACKEND + "financial_replay_adapter.py": "72df28fb847d432f2895a1978d9d457e6ba811e05ac1a37f88b6839fdb661190",
    _BACKEND + "financial_order_adapter.py": "a79b0a97e73bf8607ca8661cc2dff8120a482b332c6f2b645aacd8a78adcf1d0",
    _BACKEND + "_risk_reporting.py": "b96bd4588fd55a76d753ca69b3cc72d54af9322bbaa1fb5ac5398dc76563b1df",
    "src/quantbt/endpoint.py": "2ecdecf77cbf4e276795f256f31ee949e64fcaf0efcd808c70120ba084b60bd2",
}


def source_pins(root=ROOT):
    """Authenticate the design before trusting its reviewed source pin table."""
    raw = (Path(root) / DESIGN).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == DESIGN_SHA256, "combined design source pin")
    design = json.loads(raw)
    pins = {path: digest for path, digest in design["source_pins"].items()
            if path.startswith(("rust/", "src/", "tools/"))}
    pins.update(roster()["sources"])
    pins.update(EXTRA_PINS)
    return dict(sorted(pins.items()))


def verify_sources(root=ROOT):
    """Only source reads; changed/missing source invalidates every bound."""
    try:
        pins = source_pins(root)
    except (OSError, ValueError, KeyError):
        return (DESIGN,)
    bad = []
    for name, expected in pins.items():
        path = Path(root) / name
        try:
            valid = not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() == expected
        except OSError:
            valid = False
        if not valid:
            bad.append(name)
    return tuple(bad)


def _list(item, maximum, *, nullable=False):
    return Layout("list", item=item, maximum=maximum, nullable=nullable)


def _text(maximum=128, *, nullable=False):
    return Layout("str", maximum=maximum, nullable=nullable)


def _integer(bits=64, *, nullable=False):
    return Layout("int", maximum=bits, nullable=nullable)


def _array_schema(rows, columns):
    return _list(fixed((_text(64), _text(7), _integer(), _list(_text(64), columns))), rows)


def metadata_values(request):
    """Source-closed static orders route: no family, callback or extra metadata.

    Called only after exact registered-request qualification. This declares the
    adapter's fields and finite domains; it neither adapts a result nor calls a
    financial/backend function.
    """
    r, handshake = request.financial, request.handshake
    b = r.order_bundle
    need(r.carry_bundle is None and r.product_bundle is None and r.risk_request is None
         and b.liquidity_bundle is None and b.risk_observation_plan is None
         and not b.recorded_reports, "registered metadata route")
    values = dict(
        funding_entitlement_policy="declared_timely_snapshot_phase_v1",
        engine_id="native_currency_order_events_v1", financial_contract="native_currency_v1",
        backend="rust", matching_certified=False, bar_clock="NOT_APPLICABLE_EXPLICIT_ECONOMIC_EVENTS",
        retention=r.retention, valuation_asof_ns=r.as_of,
        reporting_numeraire=f"currency:{r.reporting_currency}",
        currency_units=tuple((i, d.quantum, d.rounding) for i, d in enumerate(r.currencies)),
        carry_schema=None, product_schema=None, risk_schema=None,
        risk_execution_status="NATIVE_FUNDS_ONLY_NO_MARGIN_PROXY" if b.initial_risk is None
            else "FIXED_COMPLETION_ENVELOPE_PREFLIGHT_ONLY",
        risk_configuration_json=None,
        instrument_units=tuple((i, d.settlement, d.quantity_quantum, d.multiplier, d.product, d.price_domain)
                               for i, d in enumerate(r.instruments)),
        correction_policy=None, performance_status="UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
        financial_transport_schema=request.schema_version,
        financial_transport_request_schema=handshake.request_schema,
        financial_transport_capabilities=handshake.required_capabilities,
        financial_transport_fingerprint=handshake.fingerprint,
        matching_status="MODELED_ORDER_PROFILE_V1_CANDIDATE", order_schema=b.schema_version,
        order_profile_revision=b.profile.revision, order_report_mode=b.profile.report_mode,
        order_input_mode="orders", callback_invocations=0, callback_ownership="NO_USER_CALLBACK",
        risk_observation_source=None,
        economic_fidelity="DECLARED_SYNTHETIC_OPPORTUNITIES_NOT_VENUE_CALIBRATION",
        recorded_report_schema=None, recorded_report_inputs=0, liquidity_schema=None,
        liquidity_profile_revision=None, liquidity_model_id=None, queue_scope="NOT_CONFIGURED",
        empirical_model_calibration="NOT_CERTIFIED", algorithm_schema=b.algorithm_bundle.schema_version,
        algorithm_authority="RUST_TASK_CONTROL_EXISTING_FINANCIAL_OWNER",
        algorithm_profile_scope="GENERIC_MODELED_NOT_VENUE_NATIVE_CERTIFICATION",
        package_schema=None if b.package_bundle is None else b.package_bundle.schema_version,
        package_authority="NOT_CONFIGURED" if b.package_bundle is None
            else "RUST_COORDINATOR_EXISTING_FINANCIAL_OWNER",
        package_profile_scope="GENERIC_MODELED_NOT_OBSERVED_NATIVE_SPREAD_OR_VENUE_RFQ",
        package_risk_execution="NOT_CONFIGURED" if b.package_bundle is None
            else "DECLARED_GRAPH_AND_ORDER_ADMISSION_NOT_AUTOMATIC_RISK_PLANNER",
        financial_observation_schema=1)
    return values


def metadata_layout(request):
    return domain(metadata_values(request))


def risk_summary_layout(*, accounts=1, positions=1, currencies=3, scenarios=0,
                        factors=1, horizons=0, commitments=0, actions=0):
    """Complete risk_output::report shape, including unused optional branches.

    Parameters are declarations, not proofs of a supplied risk request. Package
    adverse assessment publishes only extrema/counts, not its private 2**K paths.
    """
    need(all(natural(v) for v in (accounts, positions, currencies, scenarios,
         factors, horizons, commitments, actions)) and commitments <= 8, "risk domains")
    number = Layout("float", nullable=True)
    boolean = Layout("bool")
    flags = object_layout(**{name: boolean for name in (
        "unavailable", "negative_nav", "margin_breach", "currency_shortfall",
        "borrow_recall_pending", "settlement_pending")})
    factor = object_layout(factor_id=_integer(), unit=_integer(32), delta=number,
        gamma=number, target=Layout("float"), tolerance=Layout("float"),
        above_band=Layout("bool", nullable=True), status=_text())
    liquidity = object_layout(currency=_integer(16), **{name: _integer() for name in (
        "horizon", "available_count", "reserved_count", "locked_count",
        "eligible_settled_inflow_count", "due_outflow_count", "liquidity_count",
        "shortfall_count")}, shortfall_risk_value=number, recalled=boolean,
        settlement_pending=boolean)
    scenario = object_layout(scenario_id=_integer(), **{name: number for name in (
        "nav", "eligible_collateral", "nav_loss", "collateral_loss", "loss")})
    unit = object_layout(account=_integer(32),
        position_lots=_list(fixed((_integer(32), _integer())), positions),
        currency_exposures=_list(fixed((_integer(16), Layout("float"))), currencies),
        factors=_list(factor, factors), profile_id=_integer(nullable=True),
        profile_revision=_integer(nullable=True), method=_text(nullable=True),
        status=_text(), flags=flags,
        issues=_list(_text(256), 4 + currencies * (horizons + 2) + currencies + 2 * positions),
        liquidity=_list(liquidity, currencies * horizons),
        scenarios=_list(scenario, scenarios), **{name: number for name in (
            "nav", "eligible_collateral", "gross_exposure", "initial_margin",
            "maintenance_margin", "initial_shortfall", "maintenance_shortfall",
            "currency_shortfall_risk_value")})
    snapshot = object_layout(status=_text(), flags=flags, units=_list(unit, accounts))
    path = object_layout(completed_mask=_integer(16),
        completed_commitments=_list(_integer(), commitments),
        snapshot=replace(snapshot, nullable=True), rejection=_text(2048, nullable=True))
    adverse = object_layout(account=_integer(32), status=_text(), flags=flags,
        **{name: number for name in ("minimum_nav", "minimum_collateral",
        "maximum_initial_shortfall", "maximum_maintenance_shortfall",
        "maximum_currency_shortfall_risk_value")})
    action = object_layout(action_id=_integer(), disposition=_text(),
        financial_error=_text(2048, nullable=True), maintenance_deficit_reduction=number,
        currency_shortfall_reduction=number, actual_fee_cost=number,
        preview=replace(snapshot, nullable=True))
    planner = object_layout(status=_text(), restrict_new_risk=_list(_integer(32), accounts),
        cancel_commitments=_list(_integer(), commitments), ranked_action_ids=_list(_integer(), actions),
        attempted=_integer(), retry_budget=_integer(), actions=_list(action, actions))
    return replace(object_layout(schema_version=_integer(32), as_of=_integer(),
        risk_currency=_integer(16), actual=snapshot, projected=path,
        completion_paths=_list(path, 1 << commitments), adverse=_list(adverse, accounts),
        planner=planner, execution_integration_pending=boolean), nullable=True)


@dataclass(frozen=True, slots=True)
class CombinedCounts:
    commands: int
    orders: int
    fills: int
    reports: int
    operations: int
    postings: int
    algorithms: int
    algorithm_traces: int
    packages: int
    package_traces: int
    legs: int
    matches: int
    currencies: int
    symbols: int
    positions: int
    snapshots: int

    def __post_init__(self):
        need(all(natural(v) for v in asdict(self).values()), "combined natural counts")


def build_combined_layout(counts, *, metadata=None, risk=None):
    """Declare all six rosters. Caller counts/metadata NEVER certify source.

    Kept separate from qualification so synthetic tests can exercise small full
    layouts. Unknown metadata remains unknown rather than becoming an empty map.
    Raw native history and reshaped wrapper history are independent occurrences.
    """
    need(type(counts) is CombinedCounts, "typed combined counts")
    c = counts
    base = build_layout(order_rows=c.commands, report_rows=c.reports,
        trace_rows=0, posting_rows=c.postings, carry_rows=0, retained_levels=0,
        definition_rows=c.symbols, account_rows=1, currency_rows=c.currencies,
        instrument_rows=c.symbols, fee_rule_rows=0, account_report_rows=c.operations,
        account_operation_rows=c.operations, valuation_issue_rows=c.currencies + 2 * c.positions,
        fx_validity_rows=0, metadata=object_layout(), tuple_layout=fixed)
    masks = list(base.masks)
    declared = roster()["classes"]

    def array(class_name, name, rows, width=1, shape=None):
        spec = declared[class_name]["getters"][name]
        return Layout("array", dtype=spec["dtype"], shape=(rows * width,) if shape is None else shape,
                      nullable=spec["optional"])

    def arrays(class_name, fields, groups):
        for rows, width, names in groups:
            for name in names.split():
                fields[name] = array(class_name, name, rows, width)

    def mask(prefix, value, validity, width=1):
        masks.append(MaskLink(prefix + "." + value, prefix + "." + validity, width))

    a = dict(schema_version=_integer(32), audit_available=Layout("bool"),
        **{name: _list(_text(), c.algorithms) for name in (
            "locus", "quantity_unit", "policy_kind", "known_status", "actual_status")},
        reasons=_list(_text(nullable=True), c.algorithms),
        trace_dropped=_list(_integer(), c.algorithms),
        trace_kinds=_list(_text(), c.algorithm_traces, nullable=True),
        # The Debug variant includes the entire command, not only its kind.
        trace_descriptions=_list(_text(2048), c.algorithm_traces, nullable=True),
        child_roles=_list(_text(), c.orders, nullable=True), array_schema=_array_schema(10, 20))
    arrays("AlgorithmExecutionCore", a, (
        (c.algorithms, 6, "task_ids"), (c.algorithms, 5, "task_times task_time_valid"),
        (c.algorithms, 20, "task_values"), (c.algorithm_traces, 4, "trace_ids trace_id_valid"),
        (c.algorithm_traces, 6, "trace_values trace_valid"),
        (c.orders, 2, "child_ids"), (c.orders, 5, "child_values")))
    for value, valid in (("task_times", "task_time_valid"), ("trace_ids", "trace_id_valid"),
                         ("trace_values", "trace_valid")):
        mask("native.order_execution.algorithms", value, valid)

    p = dict(schema_version=_integer(32), audit_available=Layout("bool"),
        **{name: _list(_text(), c.packages) for name in ("policies", "loci", "adverse_status")},
        reasons=_list(_text(nullable=True), c.packages),
        leg_dispositions=_list(_text(), c.legs), leg_units=_list(_text(), c.legs),
        trace_kinds=_list(_text(), c.package_traces, nullable=True),
        trace_reasons=_list(_text(nullable=True), c.package_traces, nullable=True),
        array_schema=_array_schema(19, 12))
    arrays("PackageExecutionCore", p, (
        (c.packages, 3, "package_ids mandate_ids mandate_values mandate_clocks"),
        (c.packages, 12, "package_values"), (c.packages, 9, "package_flags"),
        (c.packages, 8, "package_risk package_risk_valid"), (c.packages, 1, "mandate_valid"),
        (c.legs, 2, "leg_ids"), (c.legs, 8, "leg_values"),
        (c.packages * c.currencies, 3, "balance_ids"),
        (c.packages * c.currencies, 7, "balance_counts"),
        (c.package_traces, 3, "trace_ids trace_valid"), (c.package_traces, 2, "trace_values"),
        (c.matches, 3, "match_ids match_valid match_values")))
    for value, valid, width in (("package_risk", "package_risk_valid", 1),
            ("mandate_ids", "mandate_valid", 3), ("mandate_values", "mandate_valid", 3),
            ("mandate_clocks", "mandate_valid", 3), ("trace_ids", "trace_valid", 1),
            ("match_ids", "match_valid", 1)):
        mask("native.order_execution.packages", value, valid, width)

    h = dict(schema_version=_integer(32), complete=Layout("bool"),
        issues=_list(_list(_text(128), c.currencies + 2 * c.positions), c.snapshots))
    arrays("FinancialObservationOutputCore", h, (
        (c.snapshots, 4, "clocks"), (c.snapshots, 3, "identities"),
        (c.snapshots, 1, "kinds nav valid flow_counts account_ids account_nav account_valid"),
        (c.snapshots + 1, 1, "account_offsets wallet_offsets position_offsets price_offsets"),
        (c.snapshots * c.currencies, 2, "wallet_keys"),
        (c.snapshots * c.currencies, 7, "wallet_counts"),
        (c.snapshots * c.positions, 2, "position_keys"),
        (c.snapshots * c.positions, 1, "position_lots position_basis position_value position_valid"),
        (c.snapshots * (c.currencies + c.positions), 2, "price_keys"),
        (c.snapshots * (c.currencies + c.positions), 3, "price_clocks"),
        (c.snapshots * (c.currencies + c.positions), 1, "price_revisions price_values")))
    for value, valid in (("nav", "valid"), ("account_nav", "account_valid"),
                         ("position_value", "position_valid")):
        mask("native.observation_history", value, valid)

    reshaped = {}
    widths = {"clocks": 4, "identities": 3, "wallet_keys": 2, "wallet_counts": 7,
              "position_keys": 2, "price_keys": 2, "price_clocks": 3}
    for name, node in h.items():
        if node.kind != "array":
            continue
        width = widths.get(name)
        reshaped[name] = replace(node, shape=(node.shape[0] // width, width)) if width else node
    history = replace(object_layout(buffers=object_layout(**reshaped),
        header=object_layout(schema_version=h["schema_version"], complete=h["complete"], issues=h["issues"])),
        tagged=True, nullable=True)
    for value, valid in (("nav", "valid"), ("account_nav", "account_valid"),
                         ("position_value", "position_valid")):
        mask("history.buffers", value, valid)

    f = dict(base.native.fields)
    orders = dict(f["order_execution"].fields)
    orders["algorithms"] = replace(native_layout("AlgorithmExecutionCore", a), nullable=True)
    orders["packages"] = replace(native_layout("PackageExecutionCore", p), nullable=True)
    # Keep the optional liquidity class in the roster even though no book is configured.
    orders["liquidity"] = dict(f["order_execution"].fields)["liquidity"]
    f["order_execution"] = replace(native_layout("OrderExecutionOutputCore", orders), nullable=True)
    f["observation_history"] = replace(native_layout("FinancialObservationOutputCore", h), nullable=True)
    f["risk_summary"] = risk_summary_layout() if risk is None else risk
    arrays("FinancialReplayOutputCore", f, (
        (c.positions, 2, "position_keys"),
        (c.positions, 1, "position_lots position_basis position_realized_counts"),
        (c.fills, 6, "position_posting_keys"),
        (c.fills, 2, "position_posting_lots position_posting_basis"),
        (1, 1, "risk_unit_keys"), (1, 8, "risk_unit_values risk_unit_valid")))
    return CapturePlan(native=replace(native_layout("FinancialReplayOutputCore", f), nullable=True),
        metadata=Layout("unknown") if metadata is None else replace(metadata, nullable=True),
        history=history, masks=tuple(masks))


@dataclass(frozen=True, slots=True)
class ProofTerm:
    name: str
    formula: str
    upper: int | None
    status: str
    sources: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CombinedOutputProof:
    case_id: str
    capture_plan: CapturePlan | None
    counts: CombinedCounts | None
    terms: tuple[ProofTerm, ...]
    request_sha256: str | None = None
    source_failures: tuple[str, ...] = ()
    source_root: Path | None = None

    def certificate(self):
        if self.source_root is not None:
            bad = verify_sources(self.source_root)
            if bad:
                return CombinedOutputProof(self.case_id, None, None, (
                    ProofTerm("source_pins", "source changed after plan construction", None, "HOLD", bad),
                ), self.request_sha256, bad).certificate()
        return dict(schema="quantbt.q121165.combined_output.v1", case_id=self.case_id,
            status="HOLD_OUTPUT_BOUND", actual_source_certified=False,
            complete_output_bound=False, native_execution="NOT_AUTHORIZED",
            request_sha256=self.request_sha256, source_failures=list(self.source_failures),
            counts_source_certified=False, retention_cap_is_not_completion_proof=True,
            source_pin_reconciliations={"tools/q121_runtime/limited165/wire_capture.py": dict(
                design_sha256="287f916bd6cc2f6f8414f535766c32fdb9fed58afdce9db0c9cf5110bb7c79ad",
                reviewed_sha256=EXTRA_PINS["tools/q121_runtime/limited165/wire_capture.py"],
                scope="exact public history projection and paired absent-object masks only")},
            counts=None if self.counts is None else asdict(self.counts),
            terms=[asdict(term) for term in self.terms],
            unresolved=[term.name for term in self.terms if term.status == "HOLD"],
            layout_sha256=None if self.capture_plan is None else fingerprint(self.capture_plan.root),
            declared_wire_domain=None if self.capture_plan is None else self.capture_plan.preflight(),
            caller_caps_are_not_proofs=True,
            conservative_envelope_rejection_is_not_observed_output_overflow=True)


def plan_for_combined(request, *, case_id, root=ROOT, metadata=None):
    """Return a request-bound proof and diagnostic full plan, always fail closed.

    Pure typed construction/identity qualification is delegated to the parent
    builder. No account, native getter, payload reader or codec is invoked.
    metadata, if supplied, is a caller declaration and adds a HOLD obligation.
    """
    bad = verify_sources(root)
    if bad:
        return CombinedOutputProof(case_id, None, None, (
            ProofTerm("source_pins", "every reviewed source SHA256 must match", None, "HOLD", bad),
        ), source_failures=bad)
    from .combined_requests import qualify_input
    identity = qualify_input(case_id, request)
    r = request.financial
    b = r.order_bundle
    tasks = b.algorithm_bundle.tasks
    plans = () if b.package_bundle is None else b.package_bundle.plans
    packages = b.package_bundle
    a = sum(task.maximum_actions for task in tasks)
    s = sum(plan.maximum_steps for plan in plans)
    legs = sum(len(plan.nodes) for plan in plans)
    attempts = sum(len(plan.nodes) * plan.maximum_attempts for plan in plans)
    opportunities = len(b.opportunities)
    updates = 0 if packages is None else len(packages.hedge_updates)
    quotes = 0 if packages is None else len(packages.quotes)
    observations = len(b.algorithm_bundle.observations)
    need(len(r.accounts) == 1 and len(r.currencies) <= 3 and len(b.instruments) <= 3
         and len(r.instruments) <= 1 and len(tasks) == 1 and len(plans) <= 1 and legs <= 2
         and a <= 32 and s <= 256 and opportunities <= 8 and updates <= 1
         and len(b.scheduled_commands) <= 1 and 0 <= r.as_of <= 100
         and r.observation_plan.maximum_snapshots == 1024, "combined registered domain")
    # Cancels consume package steps too; do not multiply steps by attempts.
    commands = a + s + len(b.scheduled_commands)
    orders = a + min(s, attempts)
    atomic = sum(len(p.nodes) * p.maximum_attempts for p in plans
                 if p.policy in {"sim_account_atomic", "modeled_native_spread", "modeled_rfq"})
    # A command revision can consume each public identity once. Atomic firm
    # allocation fills are additional; no quote budget is counted as public.
    fills = commands * opportunities + atomic
    reports = 2 * commands + 2 * fills + 2 * orders
    operations = 2 * commands + 3 * fills + orders
    # Reserve/release touch at most 2*Ccy buckets; zero-fee fills at most two.
    postings = 4 * len(r.currencies) * commands + (4 * len(r.currencies) + 2) * fills + 2 * len(r.currencies) * orders
    snapshots = r.observation_plan.maximum_snapshots
    input_nodes = 2 + len(plans) + opportunities + quotes + updates + observations + len(b.scheduled_commands)
    counts = CombinedCounts(commands, orders, fills, reports, operations, postings,
        len(tasks), sum(8 * t.maximum_actions + 32 for t in tasks), len(plans),
        sum(8 * p.maximum_steps + 32 for p in plans), legs, atomic,
        len(r.currencies), len(b.instruments), len(r.instruments), snapshots)
    def sources(*names):
        return tuple(_ENGINE + name for name in names)

    terms = (
        ProofTerm("lowered_input_nodes", "order+algorithm+package setup plus each registered external fact once",
            input_nodes, "SOURCE_FORMULA", (_NATIVE + "order_request/mod.rs", _NATIVE + "order_request/packages.rs")),
        ProofTerm("getter_rosters", "all getters of all six source classes plus callable risk_summary",
            6, "SOURCE_FORMULA", tuple(roster()["sources"])),
        ProofTerm("static_schema_literals", "source schema getters contain fixed names/dtypes/columns; name and column UTF-8 lengths <=64; no user labels or payload schema witness",
            64, "SOURCE_FORMULA", (_NATIVE + "order_output/execution_api.rs",
            _NATIVE + "order_output/algorithms.rs", _NATIVE + "order_output/packages.rs",
            _NATIVE + "order_output/liquidity.rs", _NATIVE + "financial_output.rs")),
        ProofTerm("commands", "sum(maximum_actions)+sum(maximum_steps)+scheduled_cancels",
            commands, "SOURCE_FORMULA", sources("orders/algorithms_v1/execution.rs",
            "account/carry/orders/packages/trade.rs", "account/carry/orders/packages/lifecycle.rs")),
        ProofTerm("orders", "sum(A)+sum(min(S,trade_nodes*attempts))", orders, "SOURCE_FORMULA",
            sources("account/carry/orders/packages/trade.rs", "account/carry/orders/packages/atomic.rs")),
        ProofTerm("fills_reports_operations", "F<=C*public_identities+atomic_leg_attempts; R<=2C+2F+2P; O<=2C+3F+P",
            operations, "HOLD", sources("account/carry/orders/matching.rs", "account/carry/orders/fills.rs",
            "account/carry/orders/resources.rs", "account/carry/orders/packages/atomic.rs")),
        ProofTerm("algorithm_trace_tail", "sum(8*A+32), retained tail only", counts.algorithm_traces,
            "SOURCE_FORMULA", sources("orders/algorithms_v1/state.rs")),
        ProofTerm("package_trace_tail", "sum(8*S+32), retained tail only", counts.package_traces,
            "SOURCE_FORMULA", sources("orders/packages_v1/types.rs")),
        ProofTerm("scheduler_total_and_clock_fanout",
            "E=setup(2+packages)+opportunities+quotes+updates+observations+cancels; "
            "nonwake<=E+C*(opportunities+2)+R+2*atomic_attempts+updates+observations; "
            "wake chains strictly advance ns, but terminal/same-clock frontier closure still required",
            None, "HOLD", sources("account/carry/orders/scheduling.rs", "account/carry/orders/algorithms.rs",
            "account/carry/orders/packages/runtime.rs")),
        ProofTerm("observation_retention", "capture rejects before append at maximum_snapshots; NOT successful-completion proof",
            snapshots, "SOURCE_ENFORCED_CAP", sources("account/native_currency/observations.rs")),
        ProofTerm("observation_complete", "opening+grids+closing+all dispatched events <=1024; no capital pre/post flows",
            None, "HOLD", sources("account/carry/observations.rs")),
        ProofTerm("observation_cells", "rows*(accounts+accounts*currencies+positions+fx_slots+mark_slots)",
            snapshots * (1 + 2 * counts.currencies + 2 * counts.positions), "SOURCE_FORMULA",
            sources("account/native_currency/observations.rs")),
        ProofTerm("package_adverse", "private completion paths<=2**8=256; publishes extrema/counts only; scenarios=0 in fixed initial risk",
            256, "SOURCE_FORMULA", sources("account/risk/types.rs", "account/risk/envelope.rs",
            "account/carry/orders/packages/adverse.rs")),
        ProofTerm("algorithm_debug_string", "fixed Debug tree: <512 label/delimiter bytes +16*21 scalar bytes +6*128 internal stop-literal bytes <2048; no Vec/String payload",
            2048, "SOURCE_FORMULA", sources("orders/algorithms_v1/types.rs", "orders/algorithms_v1/state.rs",
            "orders/algorithms_v1/execution.rs", "orders/algorithms_v1/reports.rs", "orders/execution_v1/types.rs")),
        ProofTerm("formatted_strings", "complete order rejection and carry-outstanding string origin/count catalog remains to be closed",
            None, "HOLD", (_NATIVE + "order_output/execution_api.rs", _NATIVE + "financial_output.rs")),
        ProofTerm("metadata", "exact static orders endpoint returns adapter fields unchanged; no family/strategy/extra metadata",
            None, "SOURCE_FORMULA" if metadata is None else "HOLD",
            (_BACKEND + "financial_replay_adapter.py", _BACKEND + "financial_order_adapter.py", "src/quantbt/endpoint.py")),
        ProofTerm("final_report_risk_absence", "risk_request=None => financial_risk=None; initial_risk is distinct; full nullable rich schema still retained",
            0, "SOURCE_FORMULA", (_NATIVE + "financial_replay.rs", _NATIVE + "financial_output.rs", _NATIVE + "order_request/mod.rs")),
        ProofTerm("history_wrapper_capture", "exact public FinancialObservationHistory at history projects only buffers/header; every flat and reshaped array occurrence retained",
            None, "SOURCE_FORMULA", (_BACKEND + "financial_observations.py", "tools/q121_runtime/limited165/wire_capture.py")),
        ProofTerm("partial_nullable_masks", "both linked paths may skip only below the same observed absent nullable OBJECT; missing nullable arrays still reject",
            None, "SOURCE_FORMULA", ("tools/q121_runtime/limited165/wire_capture.py",)),
        ProofTerm("exception_publication", "native codes/partials plus Python adapter errors/chains and unbounded caller traceback; finite shared caps are not proof",
            None, "HOLD", ("tools/q121_runtime/limited165/wire_capture.py", _NATIVE + "financial_replay.rs")),
    )
    plan = build_combined_layout(counts, metadata=metadata_layout(request) if metadata is None else metadata)
    wire = plan.preflight()
    terms += (ProofTerm("writer_budget", "shared conservative full layout including duplicate history, strings, error headers and every NPY occurrence; no compression-ratio assumption",
        wire.get("encoded_bytes"), "DECLARED_ENVELOPE_ONLY" if wire["status"] == "DECLARED_WIRE_DOMAIN_FITS" else "HOLD",
        ("tools/q121_runtime/limited165/wire_schema.py", "tools/q121_runtime/limited165/packets.py")),)
    return CombinedOutputProof(case_id, plan, counts, terms, identity["request_sha256"],
                               source_root=Path(root))
