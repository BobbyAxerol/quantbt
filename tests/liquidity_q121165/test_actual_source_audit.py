"""Declared synthetic report rows, NOT native execution or source qualification.

No account, packet writer/reader, retained payload or matching helper is used.
Every terminal depth/overlay expectation below is independently declared.
"""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime.limited165 import cold, source_audit as audit
from tools.q121_runtime.limited165.packets import ColdPacket

P = audit.SourcePolicy(0, 0, 9, maximum_levels=2, maximum_age_ns=10,
                       global_age_ns=10, interval_ns=500, submit_ns=1, feedback_ns=1)
E1 = cold.ExpectedOrder(11, 21, 31, 1, 10, 105)
E2 = cold.ExpectedOrder(12, 22, 32, 1, 10, 105)
A1 = audit.Arrival(11, 2, 1)
BASE = ((-1, 100, 10, 4, 6, 0, True),)


def event(i: int, at: int, levels: tuple = (), kind: str = "absolute", **kw) -> audit.SourceEvent:
    return audit.SourceEvent(201 + i, at, 1, i + 1, kind, levels,
                             previous_sequence=None if i == 0 else i, source_row=901 + i, **kw)


SOURCE = (event(0, 0, ((-1, 100, 10),), "snapshot"),)


def buffers(obj: NS, name: str, dtype: str, columns: str, rows: tuple | list) -> None:
    columns = columns.split()
    obj.array_schema.append((name, dtype, len(columns), columns))
    setattr(obj, name, [list(row) for row in rows])


def declared(*, fills=((41, 11, 2, 100, 4),), terminal=BASE, source=SOURCE,
             orders=(E1,), arrivals=(A1,), policy=P, frontier=(1, 1), events=1, gaps=0, resets=0):
    """Construct only caller-declared actual-fill rows, never infer from depth."""
    o = NS(array_schema=[], schema_version=1, reports_available=True, callback_failed=False,
           correction_count=0, original_fill_count=len(fills), report_count=len(fills), command_count=len(orders),
           enum_schema=[("report_kind", [(3, "Filled")]), ("liquidity_role", [(1, "Taker")])])
    wanted = {e.order_id: e for e in orders}
    ids = [(rid, oid, wanted[oid].task_id, wanted[oid].command_id, wanted[oid].revision_id, 0)
           for rid, oid, _, _, _ in fills]
    layouts = {
        "report_ids": ("uint64", "report_id order_id task_id command_id revision_id execution_detail_watermark", ids),
        "report_keys": ("uint32", "symbol account", [(0, 0)] * len(fills)),
        "report_times": ("int64", "economic_at available_at received_at", [(at, at, at + policy.feedback_ns) for _, _, at, _, _ in fills]),
        "report_codes": ("uint8", "report_kind liquidity_role", [(3, 1)] * len(fills)),
        "report_sides": ("int8", "side", [(1,)] * len(fills)),
        "report_fill_delta_lots": ("int64", "fill_delta_lots", [(q,) for _, _, _, _, q in fills]),
        "report_fill_price_ticks": ("int64", "fill_price_ticks", [(p,) for _, _, _, p, _ in fills]),
        "command_ids": ("uint64", "command_id order_id task_id revision_id", [(e.command_id, e.order_id, e.task_id, e.revision_id) for e in orders]),
        "command_times": ("int64", "requested_at expires_at", [(a.at - policy.submit_ns, 0) for a in arrivals]),
        "command_counts": ("int64", "demand_count price_ticks", [(e.lots, e.limit_ticks) for e in orders]),
        "command_codes": ("uint8", "command_kind demand_unit style tif", [(0, 0, 1, 1)] * len(orders)),
    }
    for name, (dtype, columns, rows) in layouts.items():
        buffers(o, name, dtype, columns, rows)
        if name in ("report_ids", "report_keys", "report_codes", "report_sides", "command_ids", "command_counts", "command_codes"):
            buffers(o, name + "_valid", "bool", columns, [[True] * len(columns.split()) for _ in rows])
    buffers(o, "report_fill_price_valid", "bool", "fill_price_ticks", [(True,)] * len(fills))
    for mask in o.report_ids_valid:
        mask[-1] = False  # Optional watermark is absent, not an identity failure.
    liquidity = NS(array_schema=[], schema_version=1, fidelity="synthetic", maximum_levels=policy.maximum_levels,
                   maximum_age_ns=policy.maximum_age_ns, participation_ppm=None,
                   counter_names=["events", "levels_visited", "consumptions", "lots_consumed", "gaps", "resets"],
                   counters=[events, 0, len(fills), sum(f[-1] for f in fills), gaps, resets])
    buffers(liquidity, "level_keys", "uint64", "symbol epoch sequence", [(0, *frontier)] * len(terminal))
    buffers(liquidity, "level_sides", "int8", "side", [(r[0],) for r in terminal])
    buffers(liquidity, "level_values", "int64", "price_ticks displayed_lots consumed_lots available_lots known_at", [r[1:6] for r in terminal])
    buffers(liquidity, "level_valid", "bool", "valid", [(r[6],) for r in terminal])
    o.liquidity = liquidity
    packet = ColdPacket("f" * 64, {"provenance": {"kind": "synthetic_test"}, "complete_output": True, "native_class": "synthetic_fixture"},
                        NS(native=NS(status="COMPLETE", order_execution=o), exception=None, capture_errors=[]))
    return packet, dict(source=source, expected_orders=orders, arrivals=arrivals, policy=policy)


def check(**kw) -> dict:
    packet, args = declared(**kw)
    return audit.audit_source_fills(packet, **args)


def test_declared_ids_provenance_independent_reset_and_immutable_inputs():
    packet, args = declared(fills=((2**63 + 7, 11, 2, 100, 4),))
    before = deepcopy(packet.result)
    first = audit.audit_source_fills(packet, **args)
    assert audit.audit_source_fills(packet, **args) == first
    assert packet.result == before
    assert first["proof"] == "SYNTHETIC_TEST_ONLY" and first["native_qualification"] == "NOT_CLAIMED"
    assert first["monetary_validation"] == "NOT_PERFORMED"
    assert first["fills"] == [dict(report_id=2**63 + 7, order_id=11, source_prefix=1,
                                   source_cursor=201, source_row=901, price_ticks=100, lots=4, source_at=0, eligible_before=10)]


def test_price_lineage_is_not_replaced_by_newer_other_price_update():
    result = check(source=SOURCE + (event(1, 1, ((1, 90, 2),)),), events=2, frontier=(1, 2),
                   arrivals=(replace(A1, source_prefix=2),),
                   terminal=((-1, 100, 10, 4, 6, 0, True), (1, 90, 2, 0, 2, 1, True)))
    assert result["fills"][0]["source_cursor"] == 202 and result["fills"][0]["source_row"] == 901


def test_same_session_pair_shares_depth_in_actual_report_order():
    result = check(fills=((41, 11, 2, 100, 4), (47, 12, 2, 100, 6)), orders=(E1, E2),
                   arrivals=(A1, audit.Arrival(12, 2, 1)), terminal=((-1, 100, 10, 10, 0, 0, True),))
    assert [f["eligible_before"] for f in result["fills"]] == [10, 6]
    with pytest.raises(ValueError, match="shared consumption"):
        check(fills=((41, 11, 2, 100, 4), (47, 12, 2, 100, 7)), orders=(E1, E2), arrivals=(A1, audit.Arrival(12, 2, 1)))


@pytest.mark.parametrize("updates,second,remaining,frontier", [
    ((event(1, 3, ((-1, 100, 10),), "snapshot"),), (4, 6), (10, 10, 0, 3), (1, 2)),
    ((event(1, 3, ((-1, 100, 3),)), event(2, 4, ((-1, 100, 8),))), (5, 5), (8, 8, 0, 4), (1, 3)),
    ((event(1, 3, ((-1, 100, 0),)), event(2, 4, ((-1, 100, 6),))), (5, 6), (6, 6, 0, 4), (1, 3)),
])
def test_repeated_snapshot_absolute_clipping_and_delete_readd(updates, second, remaining, frontier):
    at, lots = second
    result = check(source=SOURCE + updates, fills=((41, 11, 2, 100, 4), (47, 12, at, 100, lots)),
                   orders=(E1, E2), arrivals=(A1, audit.Arrival(12, at, 1 + len(updates))),
                   terminal=((-1, 100, *remaining, True),), frontier=frontier, events=1 + len(updates))
    assert result["filled_lots"] == {11: 4, 12: lots}


def test_snapshot_omission_retains_invalid_zero_tombstone():
    check(source=SOURCE + (event(1, 3, ((-1, 101, 7),), "snapshot"),),
          fills=((41, 11, 2, 100, 4), (47, 12, 4, 101, 3)), orders=(E1, E2),
          arrivals=(A1, audit.Arrival(12, 4, 2)), frontier=(1, 2), events=2,
          terminal=((-1, 100, 0, 0, 0, 3, False), (-1, 101, 7, 3, 4, 3, True)))


def test_gap_quarantine_has_no_commands_no_fills_and_no_resurrection():
    source = SOURCE + (event(1, 3, kind="gap"), event(2, 4, ((-1, 100, 20),)),
                       event(3, 5, ((-1, 100, 20),), "snapshot"))
    packet, args = declared(source=source, fills=(), orders=(), arrivals=(), events=4, gaps=3, frontier=(1, 4),
                            terminal=((-1, 100, 10, 0, 10, 0, False),))
    result = audit.audit_source_fills(packet, **args)
    assert result["fills"] == [] and result["filled_lots"] == {}
    assert not hasattr(packet.result.native, "balance_keys") and not hasattr(packet.result.native, "balance_counts")
    with pytest.raises(ValueError, match="GAP"):
        check(source=source, fills=((41, 11, 6, 100, 1),), arrivals=(audit.Arrival(11, 6, 4),))


def test_explicit_new_epoch_reset_is_not_gap_refill():
    reset = audit.SourceEvent(203, 5, 2, 1, "snapshot", ((-1, 100, 2),), reset=True)
    check(source=SOURCE + (event(1, 3, kind="gap"), reset), events=3, gaps=1, resets=1, frontier=(2, 1),
          fills=((41, 11, 2, 100, 4), (47, 12, 6, 100, 2)), orders=(E1, E2),
          arrivals=(A1, audit.Arrival(12, 6, 3)), terminal=((-1, 100, 2, 2, 0, 5, True),))


def test_consumed_or_stale_top_level_cannot_expose_inaccessible_tail():
    source = (event(0, 0, ((-1, 100, 2), (-1, 101, 7)), "snapshot"),)
    with pytest.raises(ValueError, match="eligible depth"):
        check(source=source, policy=replace(P, maximum_levels=1), orders=(E1, E2),
              arrivals=(A1, audit.Arrival(12, 2, 1)), fills=((41, 11, 2, 100, 2), (47, 12, 2, 101, 1)))
    with pytest.raises(ValueError, match="eligible depth"):
        check(source=source + (event(1, 9, ((-1, 101, 7),)),), policy=replace(P, maximum_levels=1, as_of=13),
              fills=((41, 11, 11, 101, 1),), arrivals=(audit.Arrival(11, 11, 2),))


def test_fill_cannot_skip_better_fresh_accessible_price():
    with pytest.raises(ValueError, match="skips better fresh eligible source price"):
        check(source=(event(0, 0, ((-1, 100, 3), (-1, 101, 7)), "snapshot"),),
              fills=((41, 11, 2, 101, 4),),
              terminal=((-1, 100, 3, 0, 3, 0, True), (-1, 101, 7, 4, 3, 0, True)))


def test_age_boundary_global_per_price_and_unknown_bootstrap():
    check(policy=replace(P, as_of=11), fills=((41, 11, 10, 100, 4),), arrivals=(audit.Arrival(11, 10, 1),),
          terminal=((-1, 100, 10, 4, 6, 0, False),))
    with pytest.raises(ValueError, match="global age"):
        check(policy=replace(P, global_age_ns=1))
    with pytest.raises(ValueError, match="per-price age"):
        check(source=SOURCE + (event(1, 9, ((1, 90, 1),)),), policy=replace(P, as_of=13),
              fills=((41, 11, 11, 100, 1),), arrivals=(audit.Arrival(11, 11, 2),))
    with pytest.raises(ValueError, match="unconfirmed"):
        check(source=(replace(SOURCE[0], confirmed=False),))


def test_exact_retry_neither_refills_nor_renews_age_and_conflict_fails():
    retry = replace(SOURCE[0], row=202, at=9)
    check(source=SOURCE + (retry,), events=1)
    with pytest.raises(ValueError, match="global age"):
        check(source=SOURCE + (retry,), policy=replace(P, as_of=13),
              fills=((41, 11, 11, 100, 1),), arrivals=(audit.Arrival(11, 11, 2),))
    with pytest.raises(ValueError, match="conflicting source"):
        check(source=SOURCE + (replace(retry, levels=((-1, 100, 11),)),))


def test_closed_group_and_future_mutation_cannot_change_earlier_audit():
    future = event(1, 100, ((-1, 100, 20),))
    assert check(source=SOURCE + (future,)) == check(source=SOURCE + (replace(future, levels=((-1, 100, 999999),)),))
    with pytest.raises(ValueError, match="group not closed"):
        check(source=SOURCE + (event(1, 2, ((-1, 100, 0),)),))
    with pytest.raises(ValueError, match="eligible depth"):
        check(source=SOURCE + (event(1, 2, ((-1, 100, 0),)),), arrivals=(replace(A1, source_prefix=2),))


@pytest.mark.parametrize("name,row,col,value", [
    ("report_ids", 0, 1, 999), ("report_ids_valid", 0, 2, False), ("report_codes_valid", 0, 1, False),
    ("report_keys_valid", 0, 0, False), ("report_fill_price_valid", 0, 0, False), ("report_sides", 0, 0, -1),
    ("report_times", 0, 0, 1), ("report_times", 0, 2, 4), ("report_fill_price_ticks", 0, 0, 106),
    ("report_fill_delta_lots", 0, 0, 11), ("report_keys", 0, 1, 7), ("report_codes", 0, 0, 5),
    ("command_ids_valid", 0, 0, False), ("command_counts", 0, 0, 9), ("command_codes", 0, 3, 0),
    ("command_times", 0, 0, 0),
])
def test_orphan_mask_terms_and_clock_corruption(name, row, col, value):
    packet, args = declared()
    getattr(packet.result.native.order_execution, name)[row][col] = value
    with pytest.raises(ValueError):
        audit.audit_source_fills(packet, **args)


@pytest.mark.parametrize("name,col,value", [("level_values", 1, 11), ("level_values", 2, 5), ("level_values", 3, 5),
                                          ("level_values", 4, 1), ("level_valid", 0, False), ("level_keys", 2, 2)])
def test_native_overlay_source_and_validity_corruption(name, col, value):
    packet, args = declared()
    getattr(packet.result.native.order_execution.liquidity, name)[0][col] = value
    with pytest.raises(ValueError, match="native source/consumption/mask"):
        audit.audit_source_fills(packet, **args)


@pytest.mark.parametrize("name", ["level_keys", "level_values", "level_valid"])
@pytest.mark.parametrize("mode", ["missing", "null"])
def test_missing_valid_source_output_is_not_defaulted(name, mode):
    packet, args = declared()
    liquidity = packet.result.native.order_execution.liquidity
    if mode == "missing":
        delattr(liquidity, name)
    else:
        setattr(liquidity, name, None)
    with pytest.raises(ValueError):
        audit.audit_source_fills(packet, **args)


@pytest.mark.parametrize("mode", ["duplicate", "counter", "null", "schema", "provenance", "partial", "lot", "grid", "cursor", "interval", "bool_counter", "enum", "no_source"])
def test_fail_closed_cases(mode):
    packet, args = declared()
    o = packet.result.native.order_execution
    if mode == "duplicate":
        packet, args = declared(fills=((41, 11, 2, 100, 2), (41, 11, 2, 100, 2)))
    elif mode == "counter":
        o.liquidity.counters[3] += 1
    elif mode == "bool_counter":
        o.report_count = True
    elif mode == "enum":
        o.enum_schema[0] = ("report_kind", [(3, "Canceled")])
    elif mode == "no_source":
        args["source"] = ()
    elif mode == "null":
        o.report_fill_price_valid = None
    elif mode == "schema":
        o.array_schema[0][3].reverse()
    elif mode == "provenance":
        packet.manifest["provenance"]["kind"] = "actual_native"
    elif mode == "partial":
        packet.result.exception = {"type": "CommittedPartial"}
    elif mode in ("lot", "grid"):
        args["policy"] = replace(P, **({"lot_multiple": 3} if mode == "lot" else {"price_multiple": 3}))
    elif mode == "cursor":
        args["source"] = SOURCE + (event(2, 3, ((-1, 100, 10),)),)
    else:
        args["source"] = SOURCE + (event(1, 6, ((-1, 100, 10),)),)
        args["policy"] = replace(P, interval_ns=5)
    with pytest.raises(ValueError):
        audit.audit_source_fills(packet, **args)


def test_parent_hook_keeps_money_receipt_unchanged_without_running_money(monkeypatch):
    packet, args = declared()
    money = {"status": "PASS", "filled_lots": {11: 4}, "source_and_liquidity_validation": "NOT_PERFORMED"}
    calls = []
    def stub(received, **kwargs):
        calls.append((received, kwargs))
        return money
    monkeypatch.setattr(cold, "validate_spot", stub)
    result = audit.validate_spot_with_source(packet, units=NS(account_id=0, symbol_id=0, horizon_ns=P.as_of), **args)
    assert result["accounting"] is money and money["source_and_liquidity_validation"] == "NOT_PERFORMED"
    assert len(calls) == 1 and calls[0][0] is packet and result["source"]["proof"] == "SYNTHETIC_TEST_ONLY"
    assert "zero_base_policy" not in calls[0][1]
    money["filled_lots"] = {11: 5}
    with pytest.raises(ValueError, match="money/source fill join"):
        audit.validate_spot_with_source(packet, units=NS(account_id=0, symbol_id=0, horizon_ns=P.as_of), **args)


@pytest.mark.parametrize("zero_base_policy", ["require_explicit", "native_absent_zero_v1"])
def test_parent_hook_propagates_missing_base_rejection_without_defaulting(monkeypatch, zero_base_policy):
    packet, args = declared(fills=(), orders=(), arrivals=(), terminal=((-1, 100, 10, 0, 10, 0, True),))
    assert audit.audit_source_fills(packet, **args)["fills"] == []
    def missing_base(*_args, **_kwargs):
        assert _kwargs.get("zero_base_policy", "require_explicit") == zero_base_policy
        assert ("zero_base_policy" in _kwargs) == (zero_base_policy != "require_explicit")
        raise ValueError("both explicit terminal currency balances required")
    monkeypatch.setattr(cold, "validate_spot", missing_base)
    with pytest.raises(ValueError, match="explicit terminal currency balances"):
        audit.validate_spot_with_source(packet, units=NS(account_id=0, symbol_id=0, horizon_ns=P.as_of), zero_base_policy=zero_base_policy, **args)
    assert not hasattr(packet.result.native, "balance_keys")
