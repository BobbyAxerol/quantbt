"""Source-cold history domains for the eleven registered controller requests.

Layouts describe upper dimensions for wire admission, not exact runtime shapes.
The parent owns dispatch/account completion induction. Nothing here executes,
imports or restores a financial account, and capacity is never completion.
"""
from collections.abc import Mapping
from dataclasses import asdict, is_dataclass, replace
import hashlib
import json
from pathlib import Path
from types import MappingProxyType

from .controller_output_inventory import (
    MANIFEST, MANIFEST_SHA256, ROOT, WHEEL_SHA256, verify_build_sources,
)
from .limited165.wire_schema import Layout, MaskLink


_ENGINE = "rust/crates/quantbt-engine/src/"
SOURCE_PINS = MappingProxyType({
    "rust/native_event/src/financial_observations.rs":
        "8010f5e9e891d9e89b287e3df648770432128ffeb95066b583d55e675a8a56d4",
    "src/quantbt/backends/financial_observations.py":
        "0d2b7b3ea03fadd24ab2e7c95fcc6c282c1fcf3bc4fc4811e868321351b94e3e",
    _ENGINE + "account/carry/observations.rs":
        "90837949a1d1ab687af5d2e43c28304570abf841d27e6c10f88b0b50560c979a",
    _ENGINE + "account/carry/runtime.rs":
        "a9ac555eeac6624fd0f2b1bf99f229200063d0c43e2422e749f95f138c8b4ef5",
    _ENGINE + "account/native_currency/observations.rs":
        "309ddbdc47b23a6d91341fe6e753eec057020b510f1b64de63b9f4fef73d87bb",
    _ENGINE + "account/native_currency/valuation.rs":
        "0acccfe7ea8015c5120f76cc3f271bad809ba5214192d82bda5c947a4c77d1a4",
    _ENGINE + "account/native_currency/operations.rs":
        "ba91ce8fa48cc10e4cff25072f07f0433bf1867e500768739e23590c519fcaa1",
    _ENGINE + "account/native_currency/transaction.rs":
        "7630f921da86467c5450059ccae0aa340c19bf8cabb497d3e995c6d3587d3294",
    _ENGINE + "account/carry/orders/financial.rs":
        "6e9e3dffc99bb94a40086a2349b8c40276fcd8c7b244f4e6107ee6ce3d1c7766",
    _ENGINE + "account/carry/income.rs":
        "1dffb91ecd4827db15b98b5d1579d1081ce8977baa1f0d28b9bdd6d86c224711",
    _ENGINE + "account/carry/transfers.rs":
        "b9bfce5beb7a24eaf1bbb99f059a8510077291ca9bc471c684e455067503cc5d",
    _ENGINE + "account/products/lifecycle.rs":
        "7add5f90c3411630bff0f49d3a0a3aa6d16d8c155eb6735ac4e6e135d41ac999",
    _ENGINE + "account/carry/orders/ta_bar_controller/execution.rs":
        "1f8b39baa03fb7df174f6d28aa52ee8e849fbba6f90779131cfa4a09f284b899",
    _ENGINE + "account/carry/orders/ta_bar_controller/mod.rs":
        "7fee9c7c6813e722e3d9c9dbfdd78b1d88d5b158329aa06849fa139926c366e3",
    _ENGINE + "session/causal_clock.rs":
        "579f8e8992857812a852706faf3701b5ee37af87087099c21c9a6b283228b0cc",
    "rust/crates/quantbt-domain/src/ids.rs":
        "ca73f338f2195c6afde991b6905d3ec83b36a6a9bb21773734b01b00f84d9dbe",
    "tools/q121_runtime/controller_controls.py":
        "855804f21957ca31d4b72b3467695ea5816760856ee7e1a020ce66129401e4b3",
    "tools/q121_runtime/apf166_funding.py":
        "e6f5c400884200949c583795a237752a4536c39e75cbb1d8c8bbda252af9f9ae",
    "tools/q121_runtime/limited165/wire_schema.py":
        "8c78c790fd48757fb24940d43477ceeebc8aa3a3eb69bf71fc03f4d2d89da19c",
    "tools/q121_runtime/limited165/wire_capture.py":
        "9b2cb0582a97e5ba9b2aba0a9a4b09032fcd7c9363b682b3a17cc86d04a0d2f0",
})

# Each entry is (native dtype, row family, native flat width).
ARRAY_DOMAINS = MappingProxyType({
    "clocks": ("int64", "snapshots", 4),
    "identities": ("uint64", "snapshots", 3),
    "kinds": ("uint8", "snapshots", 1),
    "nav": ("float64", "snapshots", 1),
    "valid": ("bool", "snapshots", 1),
    "account_offsets": ("int64", "offsets", 1),
    "account_ids": ("uint32", "accounts", 1),
    "account_nav": ("float64", "accounts", 1),
    "account_valid": ("bool", "accounts", 1),
    "wallet_offsets": ("int64", "offsets", 1),
    "wallet_keys": ("uint32", "wallets", 2),
    "wallet_counts": ("int64", "wallets", 7),
    "position_offsets": ("int64", "offsets", 1),
    "position_keys": ("uint32", "positions", 2),
    "position_lots": ("int64", "positions", 1),
    "position_basis": ("float64", "positions", 1),
    "position_value": ("float64", "positions", 1),
    "position_valid": ("bool", "positions", 1),
    "flow_counts": ("uint64", "snapshots", 1),
    "price_offsets": ("int64", "offsets", 1),
    "price_keys": ("uint32", "prices", 2),
    "price_clocks": ("int64", "prices", 3),
    "price_revisions": ("uint64", "prices", 1),
    "price_values": ("float64", "prices", 1),
})

SOURCE_REFS = (
    ("rust/native_event/src/financial_observations.rs", "FinancialObservationOutputCore::adapt", 84),
    (_ENGINE + "account/carry/observations.rs", "enable_budgeted_observations", 10),
    (_ENGINE + "account/carry/observations.rs", "observation_dispatch_start/end", 95),
    (_ENGINE + "account/carry/observations.rs", "finish_observations", 77),
    (_ENGINE + "account/native_currency/observations.rs", "FinancialObservationHistoryV1::capture", 183),
    (_ENGINE + "account/native_currency/valuation.rs", "FinancialAccountV1::value / eligible", 99),
    (_ENGINE + "account/carry/orders/ta_bar_controller/execution.rs", "observe_bar_mark", 92),
    (_ENGINE + "account/products/lifecycle.rs", "product_frame", 172),
    (_ENGINE + "account/native_currency/transaction.rs", "validate_key / JournalV1::change", 434),
    (_ENGINE + "account/native_currency/operations.rs", "Capital / SettleTransfer flow append branches", 153),
    (_ENGINE + "account/carry/orders/financial.rs", "prepare_order_financial_inner operation whitelist", 32),
    (_ENGINE + "session/causal_clock.rs", "CausalClock::pop_next", 371),
    ("src/quantbt/backends/financial_observations.py", "_reshape_history", 181),
    ("src/quantbt/backends/financial_observations.py", "FinancialObservationHistory.from_native", 265),
)


def _need(condition, message):
    if not condition:
        raise ValueError("controller history: " + message)


def _digest(path):
    path = Path(path)
    _need(path.is_file() and not path.is_symlink(), "missing/symlink source: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_history_formula_sources(root):
    """Require each source file used by the formula to match its reviewed bytes."""
    root = Path(root)
    changed = [name for name, expected in SOURCE_PINS.items()
               if _digest(root / name) != expected]
    _need(not changed, "source invalidation: " + repr(changed))


def authenticate_history_sources(root=ROOT):
    """Bind the source formula to the retained wheel and current exact sources."""
    root = Path(root)
    pins = verify_build_sources(root)
    verify_history_formula_sources(root)
    return dict(wheel_sha256=WHEEL_SHA256, manifest_sha256=MANIFEST_SHA256,
                source_pins=dict(SOURCE_PINS), retained_build_source_count=len(pins))


def _request(envelope, root):
    value = asdict(envelope) if is_dataclass(envelope) and not isinstance(envelope, type) else envelope
    _need(isinstance(value, Mapping), "request must be a dataclass or manifest mapping")
    raw = json.dumps(dict(value), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    identity = hashlib.sha256(raw).hexdigest()
    path = Path(root) / MANIFEST
    _need(_digest(path) == MANIFEST_SHA256, "fixed request manifest identity changed")
    rows = json.loads(path.read_bytes())["requests"]
    matches = tuple(name for name, row in rows.items() if row["request_sha256"] == identity)
    _need(bool(matches), "request is not an exact registered fixed control")
    # JSON normalizes tuple/list representations without importing the project.
    return json.loads(raw)["financial"], identity, matches


def _price_domain(request):
    plan = request["observation_plan"]
    start, end = plan["opening_at"], request["as_of"]
    _need(start <= end, "observation clock horizon")
    _need(plan["schema_version"] == 1 and plan["capture_events"] is True,
          "fixed observation plan branch changed")
    prices = request["fx"] + request["marks"]
    _need(len(request["fx"]) == len(request["currencies"])
          and len(request["marks"]) == len(request["instruments"]), "price dimensions")
    # Initial prices stay eligible everywhere in the admitted interval. The
    # controller only replaces its mark with a current finite positive mark,
    # retaining maximum_age_ns; no source action deletes a price in this roster.
    _need(all(p is not None and p["value"] > 0
              and p["economic_at"] <= p["available_at"] <= start
              and end - p["economic_at"] <= p["maximum_age_ns"] for p in prices),
          "missing/stale/unavailable price branch is not closed")
    allowed = {"redeem_request", "redeem_accept", "redeem_payment",
               "ta_bar_configure_v1", "ta_bar_open_v1", "ta_bar_range_v1"}
    events = request["carry_bundle"]["events"]
    _need(all(row["kind"] in allowed for row in events), "unproved price mutation branch")
    _need(not request["operations"] and request["product_bundle"] is None,
          "external flow or managed-product branch is not closed")
    return dict(initial_fx=len(request["fx"]), initial_marks=len(request["marks"]),
                opening_at=start, horizon=end, missing_stale_unavailable_reachable=False)


def _object(fields, **kwargs):
    return Layout("object", fields=tuple(sorted(fields.items())), **kwargs)


def history_layout(envelope, *, dispatch_upper=None, root=ROOT):
    """Return (native upper layout, wrapper upper layout, source proof).

    dispatch_upper must be the parent's source-derived bound on ALL dispatches,
    including setup/generated/account feedback, never carry trace or a cap.
    None leaves every row-dependent field HELD. Supplying a number instantiates
    the formula but does not authenticate the parent's completion proof.
    """
    provenance = authenticate_history_sources(root)
    request, identity, cases = _request(envelope, root)
    prices = _price_domain(request)
    _need(dispatch_upper is None or type(dispatch_upper) is int and 0 <= dispatch_upper < 2**63,
          "dispatch_upper must be a nonnegative integer or None")
    plan = request["observation_plan"]
    grids = len(plan["grid_times"])
    rows = None if dispatch_upper is None else 2 + grids + dispatch_upper
    accounts = len(request["accounts"])
    currencies = len(request["currencies"])
    instruments = len(request["instruments"])
    per_row = dict(accounts=accounts, wallets=accounts * currencies,
                   positions=accounts * instruments, prices=currencies + instruments)
    counts = {name: None if rows is None else rows * count for name, count in per_row.items()}
    counts.update(snapshots=rows, offsets=None if rows is None else rows + 1)
    native_arrays, wrapper_arrays = {}, {}
    for name, (dtype, family, width) in ARRAY_DOMAINS.items():
        count = counts[family]
        flat = None if count is None else count * width
        native_arrays[name] = Layout("array", dtype=dtype, shape=(flat,))
        wrapper_arrays[name] = (replace(native_arrays[name], shape=(count, width))
                                if width != 1 else native_arrays[name])
    # Keep both issue occurrences even though eligible() cannot append here.
    issues = Layout("list", maximum=rows, item=Layout("list", maximum=0,
        item=Layout("str", maximum=0, text_domain="printable_ascii")))
    header = dict(schema_version=Layout("int", maximum=1), complete=Layout("bool"), issues=issues)
    native = _object(dict(native_arrays, **header), class_name="FinancialObservationOutputCore", nullable=True)
    wrapper = _object(dict(buffers=_object(wrapper_arrays), header=_object(header)), tagged=True, nullable=True)
    masks = tuple(MaskLink(prefix + "." + value, prefix + "." + valid)
                  for prefix in ("native.observation_history", "history.buffers")
                  for value, valid in (("nav", "valid"), ("account_nav", "account_valid"),
                                       ("position_value", "position_valid")))
    cells_per_row = (per_row["accounts"] + per_row["wallets"] + per_row["positions"]
                     + currencies + instruments)
    cells = None if rows is None else rows * cells_per_row
    snapshots_fit = None if rows is None else rows <= plan["maximum_snapshots"]
    cells_fit = None if cells is None else cells <= 1_000_000
    held_fields = []
    if rows is None:
        held_fields = (["native.observation_history." + name for name in (*ARRAY_DOMAINS, "issues")]
                       + ["observation_history.buffers." + name for name in ARRAY_DOMAINS]
                       + ["observation_history.header.issues"])
    issue_vocabulary = tuple(
        f"{kind}({identity_type}({index}))"
        for count, identity_type, variants in (
            (currencies, "CurrencyId", ("MissingFx", "StaleFx", "UnavailableFx")),
            (instruments, "InstrumentId", ("MissingMark", "StaleMark", "UnavailableMark")))
        for index in range(count) for kind in variants)
    proof = dict(
        schema="quantbt.controller_history_bound.v1", request_sha256=identity, case_ids=cases,
        status=("HELD_DISPATCH_INDUCTION" if rows is None else
                "REJECT_OBSERVATION_CAPACITY" if not snapshots_fit or not cells_fit else
                "SOURCE_FORMULA_INSTANTIATED_PARENT_COMPLETION_REQUIRED"),
        source_authenticated=True, actual_source_certified=False,
        successful_completion_bound=False, native_execution_authorized=False,
        layout_semantics="UPPER_DIMENSIONS_NOT_EXACT_CAPTURE_SHAPES",
        dispatch_upper=dispatch_upper, snapshots_upper=rows,
        snapshot_formula="2 + len(grid_times) + dispatch_upper; capital pre-flow rows = 0",
        capital_preflow_rows=0, flow_count_domain=(0,), grid_count=grids,
        flow_induction=("No supplied financial operations; redemption emits Lock/AssetConversion/SettleReceivable; "
                        "order financial whitelist has no Capital/SettleTransfer, so no flow append or pre-flow capture."),
        boundary_kind_counts=dict(opening=1, grid=grids, closing=1),
        schema_version_domain=(1,), success_complete_domain=(True,),
        event_kind_domain=(1,), unreachable_flow_kinds=(2, 3),
        key_domains=dict(
            account_ids=tuple(request["accounts"]),
            wallet_keys=tuple((account, currency) for account in request["accounts"]
                              for currency in range(currencies)),
            position_keys=tuple((account, instrument) for account in request["accounts"]
                                for instrument in range(instruments)),
            price_keys=tuple((kind, index) for kind, count in ((0, currencies), (1, instruments))
                             for index in range(count)), kinds=(0, 1, 4, 5)),
        row_families_upper=counts, per_snapshot_upper=per_row,
        snapshot_capacity=plan["maximum_snapshots"], snapshots_fit=snapshots_fit,
        cells_upper=cells, cells_per_snapshot_upper=cells_per_row,
        cell_capacity=1_000_000, cells_fit=cells_fit,
        price_domain=prices, issues_per_snapshot_upper=0, issue_text_domain=(),
        diagnostic_issue_vocabulary=issue_vocabulary,
        diagnostic_issue_max_ascii=max(map(len, issue_vocabulary)),
        invalid_stale_branches="FIELDS_RETAINED; UNREACHABLE_ONLY_FOR_AUTHENTICATED_FIXED_REQUESTS",
        masks=tuple(asdict(link) for link in masks), held_fields=held_fields,
        source_refs=SOURCE_REFS, provenance=provenance,
        induction=(
            "Enable captures one opening row before dispatch; it does not consume a grid entry.",
            "Grid cursor advances once after each capture; equality with an event or closing does not deduplicate it.",
            "dispatch_node invokes start/end once per committed dispatch, including setup and feedback, not per carry trace.",
            "Empty supplied financial input makes the pre-flow branch unreachable; capture_events adds one post row per dispatch.",
            "finish_observations flushes remaining grids and captures a distinct closing row before setting complete.",
            "Declared account/currency/instrument keys bound each BTreeMap by its finite Cartesian domain, not operation capacity.",
            "capture cell charge is balances + positions + account plan + FX slots + mark slots, at most 11 per fixed row.",
            "Initial prices cover the entire sampled interval; only controller mark refresh is reachable and preserves age policy.",
            "No FX invalidation, share-ratio or managed-product branch can remove an initial price in these requests.",
            "eligible appends at most one issue per call and none for an eligible price, so both retained issue tapes are empty-row tapes.",
            "Capacity rejects before append; comparing derived rows/cells with capacities is separate from parent completion induction.",
        ),
        parent_obligations=(
            "Authenticate dispatch_upper by source induction, including every generated/setup/feedback dispatch.",
            "Prove scheduler/account termination and no error before finish_observations at the fixed horizon.",
            "Compose account/order/output/error proofs; this helper neither certifies money nor a whole packet.",
        ),
        partial_history=dict(rows_upper=rows, complete_domain=(False, True),
            complete_true_reason="Later valuation/report/ladder failures can occur after finish_observations.",
            exact_prefix_shapes="HELD_ERROR_FRONTIER_AND_CAPTURE_MEMBERSHIP",
            wrapper_presence="HELD_ADAPTER_ERROR_PATH", issues_per_snapshot_upper=0),
        error_domains="HELD_PARENT_EXCEPTION_MESSAGE_TRACEBACK_ATTRIBUTES_AND_CAPTURE_FAILURE_CUSTODY",
        numeric_domains=dict(
            nav="finite with valid=True; NaN with valid=False",
            account_nav="finite with account_valid=True; NaN otherwise",
            position_value="finite with position_valid=True; NaN otherwise, including retained zero-lot rows",
            position_basis="finite float64", price_values="finite positive float64",
            clocks="int64; sampled nondecreasing, economic<=available<=received, available<=sampled",
            offsets="int64; start=0, nondecreasing, final=actual family count, never padded to upper"),
    )
    return native, wrapper, proof


def validate_history_issues(proof, issues):
    """Reject issue-domain widening in a synthetic fixed-request witness."""
    _need(proof["source_authenticated"] is True and proof["issues_per_snapshot_upper"] == 0,
          "unproved issue domain")
    _need(type(issues) in (tuple, list), "issues must be snapshot sequences")
    maximum = proof["snapshots_upper"]
    _need(maximum is not None, "HELD snapshot cardinality")
    _need(len(issues) <= maximum, "issue row cardinality exceeds derived bound")
    _need(all(type(row) in (tuple, list) and len(row) == 0 for row in issues),
          "issue outside source-proved fixed-request domain")
