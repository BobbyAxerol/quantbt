"""Bounded Stage2 hand transport, NOT financial or actual native parity.

Like spot164_packet_gate, import only after the pure owner supplies cold
contract namespaces. No endpoint, native session, replay or CLI belongs here.
"""
from hashlib import sha256
from pathlib import Path

import numpy as np

from quantbt.backends.financial_observations import FinancialObservationHistory
from . import campaign164_packet as packet, campaign164_store as store
from . import spot164_packet_gate as gate

FAMILIES = ("stat_arb_pair", "cross_exchange")
WALLET_BUCKETS = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")
STATUS = "PASS_COLD_HAND_PACKET_FIDELITY_ONLY"
MAX_PACKETS = 2
MAX_BLOBS = 10
MAX_BLOB_STORE_BYTES = 256 * 1024
MAX_PACKET_DECODED_BYTES = 128 * 1024
MAX_WITNESS_BYTES = 1024**2


def _roster(family):
    store.require(type(family) is str and family in FAMILIES, "unknown Stage2 hand packet family")
    return ((0,), 3) if family == "stat_arb_pair" else ((0, 1), 2)


def hand_result(family: str):
    """Literal loan buckets or unpooled wallets; never computed financial output."""
    accounts, currencies = _roster(family)
    result = gate.hand_result(3)
    native, order = result.native, result.native.order_execution
    packages = order.packages
    order.array_schema += (("command_accounts", "uint32", 1, ("account",)),)
    order.command_accounts = np.array([accounts[0], accounts[-1]], dtype=np.uint32)
    buffers = dict(result.observation_history.buffers)
    keys = np.array([(a, c) for a in accounts for c in range(currencies)], dtype=np.uint32)
    if family == "stat_arb_pair":
        wallets = native.balance_counts.reshape(3, 7).copy()
        opening = wallets.copy()
        opening[:, 3:5] = [[131, 141], [132, 142], [133, 143]]
    else:
        wallets = np.array([
            [2**53 + 17, 11, 21, 0, 0, 51, 61],
            [103, 13, 23, 0, 0, 53, 63],
            [211, 31, 41, 0, 0, 71, 81],
            [223, 33, 43, 0, 0, 73, 83],
        ], dtype=np.int64)
        opening = wallets.copy()
        opening[:, 0] -= np.array([1, 2, 3, 4], dtype=np.int64)
        native.nav = 20000.125
        buffers.update(
            nav=np.array([20000., 20000.125]), valid=np.ones(2, dtype=np.bool_),
            account_nav=np.array([10001.25, 9998.75, 10002.5, 9997.625]),
            account_valid=np.ones(4, dtype=np.bool_),
            price_offsets=np.array([0, 1, 2], dtype=np.int64),
            price_keys=np.array([[0, 1], [0, 1]], dtype=np.uint32),
            price_clocks=np.array([[10, 10, 100], [20, 20, 100]], dtype=np.int64),
            price_revisions=np.array([2**63 + 9, 2**63 + 10], dtype=np.uint64),
            price_values=np.array([3.25, 3.5]))
        packages.package_ids = np.array([2**63 + 1, 1, 0, 2**63 + 2, 1, 1], dtype=np.uint64)
        for name in ("package_flags", "package_risk_valid", "leg_values", "trace_valid"):
            setattr(packages, name, np.tile(getattr(packages, name), 2))
        packages.package_risk = np.asfortranarray(np.vstack([packages.package_risk] * 2))
        packages.leg_ids = np.array([2**63 + 1, 1, 2**63 + 2, 2], dtype=np.uint64)
        packages.trace_ids = np.array([2**63 + 1, 1, 2**64 - 1, 2**63 + 2, 2, 2**63 + 1], dtype=np.uint64)
        packages.trace_values = np.array([20, -7, 20, -9], dtype=np.int64)
    native.balance_keys = keys.astype(">u4").ravel()
    native.balance_counts = wallets.ravel().copy()
    packages.balance_ids = np.array([(2**63 + 1 + a, a, c) for a, c in keys.tolist()], dtype=np.uint64).ravel()
    packages.balance_counts = wallets.ravel().copy()
    for name, value in dict(policies="HAND_TRANSPORT_ONLY", loci="STAGE2_HAND_FIXTURE",
            reasons="NOT_EXECUTED", adverse_status="NOT_OBSERVED", leg_dispositions="HAND_ONLY",
            leg_units="lots", trace_kinds="HAND_ONLY", trace_reasons=None).items():
        setattr(packages, name, [value] * len(accounts))
    rows = len(keys)
    buffers.update(
        account_offsets=np.array([0, len(accounts), 2 * len(accounts)], dtype=np.int64),
        account_ids=np.array(accounts * 2, dtype=np.uint32),
        wallet_offsets=np.array([0, rows, 2 * rows], dtype=np.int64),
        wallet_keys=np.tile(keys, (2, 1)), wallet_counts=np.vstack([opening, wallets]))
    header = dict(result.observation_history.header)
    if family == "cross_exchange":
        header["issues"] = ((), ())
    result.observation_history = FinancialObservationHistory(buffers=buffers, header=header)
    return result


def hand_metadata(family: str):
    """Lexically distinct request and JSON metadata, not executable intent."""
    accounts, currencies = _roster(family)
    entry = dict(key="stage2-hand-" + family, facade="hand_fixture_only", family=family,
        accounts=list(accounts), currencies=currencies,
        request=' { "fixture": "' + family + '", "amount": 1.00, "label": "\\u00e9" }\n')
    policy = dict(schema="stage2164.hand_packet_policy.v1", family=family,
        accounts=list(accounts), common_fx=family == "cross_exchange", commands=[],
        decisions=[dict(status="HAND_FIXTURE_ONLY", cutoff=10)],
        finance_executed=False, native_output_claim=False)
    return entry, policy


def _check_fixture(result, family):
    """Reject a self-consistent but narrowed hand roster before qualification."""
    accounts, currencies = _roster(family)
    keys = [[a, c] for a in accounts for c in range(currencies)]
    rows, count = len(keys), len(accounts)
    native, history = result.native, result.observation_history.buffers
    packages = native.order_execution.packages
    schema = {n: (dtype, width, tuple(columns)) for n, dtype, width, columns in packages.array_schema}
    store.require(schema.get("balance_counts") == ("int64", 7, WALLET_BUCKETS),
                  "missing or changed wallet bucket column")
    store.require(native.balance_counts.shape == (rows * 7,)
                  and packages.balance_counts.shape == (rows * 7,)
                  and history["wallet_counts"].shape == (2 * rows, 7), "missing wallet bucket column/row")
    store.require(native.balance_keys.shape == (rows * 2,)
                  and native.balance_keys.reshape(rows, 2).tolist() == keys
                  and history["wallet_keys"].shape == (2 * rows, 2)
                  and history["wallet_keys"].tolist() == keys * 2, "unpooled wallet roster differs")
    store.require(history["account_offsets"].tolist() == [0, count, 2 * count]
                  and history["account_ids"].tolist() == list(accounts) * 2
                  and history["account_nav"].shape == history["account_valid"].shape == (2 * count,),
                  "unpooled account roster/offsets differ")
    store.require(history["wallet_offsets"].tolist() == [0, rows, 2 * rows], "wallet offsets differ")
    store.require(packages.package_ids.shape == (3 * count,)
                  and packages.package_ids.reshape(count, 3)[:, 2].tolist() == list(accounts)
                  and packages.balance_ids.shape == (3 * rows,)
                  and packages.balance_ids.reshape(rows, 3).tolist()
                      == [[2**63 + 1 + a, a, c] for a, c in keys]
                  and native.order_execution.command_accounts.tolist() == [accounts[0], accounts[-1]],
                  "unpooled package/command account roster differs")
    store.require(np.array_equal(native.balance_counts, packages.balance_counts)
                  and np.array_equal(native.balance_counts.reshape(rows, 7), history["wallet_counts"][-rows:]),
                  "terminal wallet sentinels differ")
    if family == "stat_arb_pair":
        store.require(np.all(history["wallet_counts"] != 0), "loan seven-bucket sentinels required")
    else:
        store.require(np.all(history["wallet_counts"][:, 3:5] == 0), "prefunded fixture cannot carry debt")
        store.require(history["price_offsets"].tolist() == [0, 1, 2]
                      and history["price_keys"].tolist() == [[0, 1], [0, 1]]
                      and history["price_values"].tolist() == [3.25, 3.5], "common FX sentinel differs")
    store.require(all(getattr(native, n).size == 0 for n in
        ("position_keys", "position_lots", "position_basis", "position_realized_counts"))
        and history["position_offsets"].tolist() == [0, 0, 0]
        and all(history[n].size == 0 for n in
            ("position_keys", "position_lots", "position_basis", "position_value", "position_valid")),
        "hand fixture must not contain derivatives")


def _header_bytes(result):
    native, order = result.native, result.native.order_execution
    packages = order.packages
    return store.json_bytes(dict(
        native={n: getattr(native, n) for n in packet.NATIVE_FIELDS},
        orders={n: getattr(order, n) for n in packet.ORDER_FIELDS},
        order_array_schema=order.array_schema,
        missing_order_arrays=[n for n, *_ in order.array_schema if getattr(order, n) is None],
        packages={**{n: getattr(packages, n) for n in packet.PACKAGE_FIELDS}, "array_schema": packages.array_schema},
        history_header=dict(result.observation_history.header)))


def qualify_packets(root: Path) -> dict:
    """Create two fresh bounded cold hand packets; return shapes and custody refs.

    The caller owns the pure import boundary and evidence destination. This
    function does not execute pilots or certify accounting/native output parity.
    Failures retain their create-only partial evidence; there is no retry/reset.
    """
    root = store.absolute(root)
    store.require(not root.exists() and not root.is_symlink(), "fresh packet witness directory required")
    root.mkdir(parents=True, exist_ok=False)
    references = []
    for family in FAMILIES:
        original = hand_result(family)
        _check_fixture(original, family)
        entry, policy = hand_metadata(family)
        output = root / family
        packet.write_packet(output, original, store_dir=root / "blobs", entry=entry, policy=policy,
                            max_store_bytes=MAX_BLOB_STORE_BYTES)
        restored = packet.read_packet(output)
        arrays = gate.compare_packet(original, restored)
        _check_fixture(restored, family)
        store.require(packet.read_entry(output) == entry and packet.read_policy(output) == policy,
                      "packet request/entry/policy changed")
        manifest, payloads = store.read_bundle(output)
        store.require(sum(map(len, payloads.values())) <= MAX_PACKET_DECODED_BYTES,
                      "hand packet decoded byte budget exceeded")
        expected = dict(header=_header_bytes(original), request=entry["request"].encode("utf-8"),
                        entry=store.json_bytes(entry), policy=store.json_bytes(policy))
        store.require(_header_bytes(restored) == expected["header"], "packet header bytes changed")
        hashes = {role + "_sha256": sha256(raw).hexdigest() for role, raw in expected.items()}
        store.require(all(payloads[role] == raw and manifest["blobs"][role]["raw_sha256"]
                          == hashes[role + "_sha256"] for role, raw in expected.items()),
                      "original header/request/entry/policy bytes changed")
        history = restored.observation_history.buffers
        accounts, currencies = _roster(family)
        references.append(dict(family=family, status=STATUS, account_count=len(accounts),
            currency_count=currencies, wallet_bucket_width=7, wallet_buckets=list(WALLET_BUCKETS),
            snapshot_count=2, history_buffer_count=len(history), derivative_position_count=0,
            common_fx=family == "cross_exchange", account_ids=history["account_ids"].tolist(),
            offsets={n: history[n].tolist() for n in
                ("account_offsets", "wallet_offsets", "price_offsets", "position_offsets")},
            packet_dir=str(output), manifest=str(output / store.MANIFEST),
            manifest_sha256=sha256(store.read_file(output, store.MANIFEST, store.MAX_MANIFEST)).hexdigest(),
            blobs=manifest["blobs"], arrays=arrays, **hashes))
    blobs = list((root / "blobs").glob("*.blob"))
    blob_bytes = sum(path.stat().st_size for path in blobs)
    store.require(len(references) == MAX_PACKETS and len(blobs) <= MAX_BLOBS
                  and blob_bytes <= MAX_BLOB_STORE_BYTES, "hand packet/blob budget exceeded")
    retained = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
    summary = dict(schema="quantbt.q121164.stage2_packet_gate.v1", status=STATUS,
        packet_refs=references, packet_count=len(references), maximum_packets=MAX_PACKETS,
        blob_count=len(blobs), maximum_blobs=MAX_BLOBS, blob_bytes=blob_bytes,
        maximum_blob_store_bytes=MAX_BLOB_STORE_BYTES, maximum_packet_decoded_bytes=MAX_PACKET_DECODED_BYTES,
        retained_packet_bytes=retained, maximum_witness_bytes=MAX_WITNESS_BYTES,
        new_financial_accounts=0, new_native_sessions=0, native_imports=0, native_restorations=0,
        network_requests=0, builds=0, actual_native_output_packets=0,
        limitations=["HAND TRANSPORT ONLY, NOT actual financial/native parity",
            "Literal sentinels are not pilot outputs, loan accounting or common-FX NAV oracles",
            "No derivatives, live matching, native capture completeness or future-output capability certificate",
            "Caller must supply the approved pure cold-import boundary before importing packet helpers"])
    store.require(retained + len(store.json_bytes(summary)) < MAX_WITNESS_BYTES,
                  "packet witness byte budget exceeded")
    return summary
