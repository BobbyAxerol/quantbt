"""Cold hand-fixture packet fidelity, never native execution or accounting.

The preflight owner supplies cold contract namespaces before importing this
module and calls qualify_packets after its tests. No endpoint is imported here.
"""
from hashlib import sha256
from types import SimpleNamespace

import numpy as np

from quantbt.backends.financial_observations import FinancialObservationHistory
from . import campaign164_packet as packet, campaign164_store as store

MAX_WITNESS_BYTES = 1024**2
_BLOB_BUDGET = 256 * 1024
_FAMILIES = {3: "triangular", 4: "index_basket"}
_BUCKETS = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")
_ORDER_SCHEMA = (
    ("order_ids", "uint64", 1, ("order_id",)),
    ("command_sides", "int8", 1, ("side",)),
    ("report_codes", "uint8", 2, ("kind", "detail")),
    ("report_values", "int64", 2, ("count", "revision")),
    ("report_values_valid", "bool", 2, ("count", "revision")),
)
_PACKAGE_SCHEMA = (
    ("package_ids", "uint64", 3, ("package_id", "profile_revision", "account")),
    ("package_flags", "bool", 9, ("quantity_complete", "lifecycle_complete", "sweep_complete",
        "sweep_specified", "stopped", "failed", "pending_atomic", "actor_at_valid", "physical_observed_at_valid")),
    ("package_risk", "float64", 8, ("actual_residual", "actor_known_residual", "projected_residual",
        "absolute_residual_seconds", "peak_residual", "unknown_seconds", "adverse_residual_min", "adverse_residual_max")),
    ("package_risk_valid", "bool", 8, ("actual_residual", "actor_known_residual", "projected_residual",
        "absolute_residual_seconds", "peak_residual", "unknown_seconds", "adverse_residual_min", "adverse_residual_max")),
    ("leg_ids", "uint64", 2, ("package_id", "node_id")),
    ("leg_values", "int64", 8, ("requested_count", "actual_filled_count", "actual_fill_lots",
        "working_count", "pending_count", "terminal_count", "attempts", "allocated_resource_count")),
    ("balance_ids", "uint64", 3, ("package_id", "account", "currency")),
    ("balance_counts", "int64", 7, _BUCKETS),
    ("trace_ids", "uint64", 3, ("package_id", "node_id", "order_id")),
    ("trace_valid", "bool", 3, ("package_id", "node_id", "order_id")),
    ("trace_values", "int64", 2, ("at", "count")),
)


def hand_result(currency_count):
    """Construct literal transport sentinels, not a computed financial result."""
    store.require(type(currency_count) is int and currency_count in _FAMILIES,
                  "hand fixture requires three or four currencies")
    keys = np.array([(0, c) for c in range(currency_count)], dtype=np.uint32)
    wallets = np.array([[10001 + c, 11 + c, 21 + c, 31 + c, 41 + c, 51 + c, 61 + c]
                        for c in range(currency_count)], dtype=np.int64)
    # Deliberately include precision, byte-order, signed-zero and NaN-payload
    # sentinels. Their values are not economic goldens or native output claims.
    wallets[0, 0] = 2**53 + 17
    nan = np.array([0x7FF8000000000164], dtype=np.uint64).view(np.float64)[0]
    terminal_nav = None if currency_count == 3 else 20000.125
    issues = ((), ("HAND_FIXTURE_UNPRICED",)) if terminal_nav is None else ((), ())
    native = SimpleNamespace(nav=terminal_nav, status="HAND_FIXTURE_ONLY", lifecycle_status="COMPLETE",
        carry_pending_events=0, carry_rejected=0, carry_shortfalls=0, carry_outstanding=[],
        balance_keys=keys.astype(">u4").ravel(), balance_counts=wallets.ravel(),
        position_keys=np.empty(0, dtype=np.uint32), position_lots=np.empty(0, dtype=np.int64),
        position_basis=np.empty(0, dtype=np.float64), position_realized_counts=np.empty(0, dtype=np.int64),
        posting_metadata=np.array([1, 2, 10, 10, 0, 0, 0], dtype=np.int64),
        posting_counts=np.array([2**53 + 16, 2**53 + 17], dtype=np.int64),
        carry_trace=np.empty(0, dtype=np.int64), transfer_claims=np.empty(0, dtype=np.int64),
        capital_flows=np.empty(0, dtype=np.int64))
    order = SimpleNamespace(reports_available=True, original_fill_count=2, correction_count=0,
        order_count=2, report_count=2, rejected_count=0, array_schema=_ORDER_SCHEMA,
        order_ids=np.array([2**63 + 1, 2**64 - 1], dtype=np.uint64),
        command_sides=np.array([1, -1], dtype=np.int8),
        report_codes=np.array([3, 0, 4, 1], dtype=np.uint8),
        report_values=np.array([2**53 + 7, -2**53 - 9, 0, 2], dtype=np.int64),
        report_values_valid=np.array([True, False, True, True], dtype=np.bool_))
    order.packages = SimpleNamespace(schema_version=1, audit_available=True,
        policies=["sequential"], loci=["HAND_FIXTURE"], reasons=["NOT_EXECUTED"],
        adverse_status=["NOT_OBSERVED"], leg_dispositions=["HAND_ONLY"], leg_units=["lots"],
        trace_kinds=["HAND_ONLY"], trace_reasons=[None], array_schema=_PACKAGE_SCHEMA,
        package_ids=np.array([2**63 + 1, 1, 0], dtype=np.uint64),
        package_flags=np.array([False, True, False, False, False, False, False, True, True]),
        package_risk=np.asfortranarray(np.array([[-0.0, nan, 1.25, -2.5], [3., 4., 5., 6.]])),
        package_risk_valid=np.array([True, False, True, True, True, True, True, True]),
        leg_ids=np.array([2**63 + 1, 1], dtype=np.uint64),
        leg_values=np.array([11, 7, 7, 0, 0, 4, 1, 13], dtype=np.int64),
        balance_ids=np.array([(2**63 + 1, 0, c) for c in range(currency_count)], dtype=np.uint64).ravel(),
        balance_counts=wallets.ravel().copy(), trace_ids=np.array([2**63 + 1, 1, 2**64 - 1], dtype=np.uint64),
        trace_valid=np.array([True, True, False]), trace_values=np.array([20, -7], dtype=np.int64))
    native.order_execution = order
    prices = currency_count - 1
    buffers = dict(
        clocks=np.array([[10] * 4, [20] * 4], dtype=np.int64),
        identities=np.zeros((2, 3), dtype=np.uint64), kinds=np.array([0, 5], dtype=np.uint8),
        nav=np.array([20000., nan if terminal_nav is None else terminal_nav]),
        valid=np.array([True, terminal_nav is not None]),
        account_offsets=np.array([0, 1, 2], dtype=np.int64), account_ids=np.array([0, 0], dtype=np.uint32),
        account_nav=np.array([20000., nan if terminal_nav is None else terminal_nav]),
        account_valid=np.array([True, terminal_nav is not None]),
        wallet_offsets=np.array([0, currency_count, 2 * currency_count], dtype=np.int64),
        wallet_keys=np.tile(keys, (2, 1)), wallet_counts=np.tile(wallets, (2, 1)),
        position_offsets=np.zeros(3, dtype=np.int64), position_keys=np.empty((0, 2), dtype=np.uint32),
        position_lots=np.empty(0, dtype=np.int64), position_basis=np.empty(0, dtype=np.float64),
        position_value=np.empty(0, dtype=np.float64), position_valid=np.empty(0, dtype=np.bool_),
        price_offsets=np.array([0, prices, 2 * prices], dtype=np.int64),
        price_keys=np.array([(0, c) for _ in range(2) for c in range(1, currency_count)], dtype=np.uint32),
        price_clocks=np.array([(at, at, 100) for at in (10, 20) for _ in range(prices)], dtype=np.int64),
        price_revisions=np.full(2 * prices, 2**63 + 9, dtype=np.uint64),
        price_values=np.tile(np.array([3.25, 7.5, 11.75])[:prices], 2),
        flow_counts=np.zeros(2, dtype=np.uint64))
    history = FinancialObservationHistory(buffers=buffers,
        header=dict(schema_version=1, complete=True, issues=issues))
    return SimpleNamespace(native=native, observation_history=history)


def hand_metadata(currency_count):
    """Keep lexical request identity distinct from the JSON policy identity."""
    family = _FAMILIES[currency_count]
    entry = dict(key="hand-" + family, facade="hand_fixture_only", currencies=currency_count,
        request=' { "fixture": "' + family + '", "amount": 1.00, "label": "\\u00e9" }\n')
    policy = dict(schema="spot164.hand_packet_policy.v1", family=family,
        decisions=[dict(status="HAND_FIXTURE_ONLY", cutoff=10)], commands=[],
        finance_executed=False, native_output_claim=False)
    return entry, policy


def _arrays(result):
    native, history = result.native, result.observation_history
    store.require(set(history.buffers) == set(packet.HISTORY_ARRAYS), "history buffer set differs")
    arrays = {"native__" + n: getattr(native, n) for n in packet.NATIVE_ARRAYS}
    arrays.update({"history__" + n: a for n, a in history.buffers.items()})
    for group, output in (("orders", native.order_execution), ("packages", native.order_execution.packages)):
        for name, *_ in output.array_schema:
            value = getattr(output, name)
            arrays[group + "__" + name] = value
    return arrays


def _schema(output):
    return [(n, dtype, width, tuple(columns)) for n, dtype, width, columns in output.array_schema]


def _sealed_history(history):
    for name, array in history.buffers.items():
        store.require(not array.flags.writeable, "history buffer is writable: " + name)
        try:
            array.setflags(write=True)
        except ValueError:
            continue
        raise ValueError("history buffer can regain write access: " + name)


def compare_packet(original, restored):
    """Compare original hand buffers independently of manifest descriptors."""
    before, after = _arrays(original), _arrays(restored)
    store.require(before.keys() == after.keys(), "packet array set differs")
    witnesses = {}
    for name, source in before.items():
        target = after[name]
        if source is None:
            store.require(target is None, "optional buffer differs: " + name)
            continue
        store.require(isinstance(target, np.ndarray) and source.dtype.str == target.dtype.str
                      and source.shape == target.shape, "array dtype/shape differs: " + name)
        store.require(source.flags.c_contiguous == target.flags.c_contiguous
                      and source.flags.f_contiguous == target.flags.f_contiguous
                      and source.tobytes(order="A") == target.tobytes(order="A"), "array bits/order differ: " + name)
        witnesses[name] = dict(dtype=source.dtype.str, shape=list(source.shape),
            fortran_order=bool(source.flags.f_contiguous and not source.flags.c_contiguous),
            bytes=source.nbytes, sha256=sha256(source.tobytes(order="A")).hexdigest())
    groups = ((original.native, restored.native, packet.NATIVE_FIELDS),
        (original.native.order_execution, restored.native.order_execution, packet.ORDER_FIELDS),
        (original.native.order_execution.packages, restored.native.order_execution.packages, packet.PACKAGE_FIELDS))
    for source, target, fields in groups:
        for name in fields:
            left, right = getattr(source, name), getattr(target, name)
            store.require(type(left) is type(right) and left == right, "scalar/header differs: " + name)
    for source, target, _ in groups[1:]:
        store.require(_schema(source) == _schema(target), "array schema differs")
    store.require(original.observation_history.header == restored.observation_history.header, "history header differs")
    _sealed_history(restored.observation_history)
    return witnesses


def qualify_packets(output_dir):
    """Persist two fresh sub-MiB hand packets and return custody/fidelity refs.

    This is independent read/write comparison only. It neither admits the eight
    future pilots nor verifies any wallet, NAV, accounting or native output.
    """
    root = store.absolute(output_dir)
    store.require(not root.exists(), "fresh packet witness directory required")
    root.mkdir(parents=True, exist_ok=False)
    references = []
    for count, family in _FAMILIES.items():
        original = hand_result(count)
        entry, policy = hand_metadata(count)
        output = root / family
        packet.write_packet(output, original, store_dir=root / "blobs", entry=entry, policy=policy,
                            max_store_bytes=_BLOB_BUDGET)
        arrays = compare_packet(original, packet.read_packet(output))
        store.require(packet.read_entry(output) == entry and packet.read_policy(output) == policy,
                      "packet request/entry/policy changed")
        manifest, payloads = store.read_bundle(output)
        request_hash = sha256(entry["request"].encode("utf-8")).hexdigest()
        policy_hash = sha256(store.json_bytes(policy)).hexdigest()
        store.require(payloads["request"] == entry["request"].encode("utf-8")
                      and payloads["policy"] == store.json_bytes(policy)
                      and manifest["blobs"]["request"]["raw_sha256"] == request_hash
                      and manifest["blobs"]["policy"]["raw_sha256"] == policy_hash,
                      "original request/policy hash differs")
        references.append(dict(family=family, currency_count=count, wallet_bucket_width=7,
            history_buffer_count=len(original.observation_history.buffers), derivative_position_count=0,
            packet_dir=str(output), manifest=str(output / store.MANIFEST),
            manifest_sha256=sha256((output / store.MANIFEST).read_bytes()).hexdigest(),
            blobs=manifest["blobs"], request_sha256=request_hash, policy_sha256=policy_hash, arrays=arrays))
    retained = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
    summary = dict(schema="quantbt.q121164.spot_packet_gate.v1", status="PASS_COLD_HAND_PACKET_FIDELITY_ONLY",
        packet_refs=references, retained_packet_bytes=retained, maximum_witness_bytes=MAX_WITNESS_BYTES,
        new_financial_accounts=0, new_native_sessions=0, native_imports=0, native_restorations=0,
        network_requests=0, builds=0, actual_native_output_packets=0,
        limitations=["Literal hand fixtures only; no pilot execution or native output claim",
            "Packet fidelity is not an independent wallet/NAV or accounting oracle",
            "Declared fixture arrays only; not a capability certificate for future pilot results"])
    store.require(retained + len(store.json_bytes(summary)) < MAX_WITNESS_BYTES, "packet witness byte budget exceeded")
    return summary
