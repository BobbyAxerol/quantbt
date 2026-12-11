"""Exercise the offline receipt gate with independently named source IDs."""

from copy import deepcopy

import pytest

from tools.compare_execution_receipts import PROFILE, SCHEMA, compare


RAW = "b" * 64


def _capture(source="modeled", order="4046638291302936577", trade="9007199254740993"):
    def row(key, kind, at, received, seq, facts):
        return dict(source_id=f"{source}-{key}", key=key, kind=kind, economic_at=at, available_at=at,
                    received_at=received, receive_sequence=seq, facts=facts)
    opening = dict(cash_counts={"USDT": 1000}, position_lots={"BTC": 0}, working_orders={})
    closing = dict(cash_counts={"USDT": 998}, position_lots={"BTC": 1}, working_orders={})
    lineage = dict(order_key="entry", order_id=order)
    return dict(schema=SCHEMA, source=source, raw_sha256=RAW,
        profile={key: "a" * 64 if key.endswith("_sha256") else "fixture" for key in PROFILE},
        events=[row("open", "opening", 1, 1, 1, opening), row("submit", "submit", 2, 2, 2, lineage),
                row("ack", "accept", 3, 3, 3, lineage),
                row("disconnect", "disconnect", 4, 4, 4, {"session": "a"}),
                row("reconnect", "reconnect", 6, 6, 5, opening),
                row("trade", "fill", 5, 7, 6, lineage | dict(trade_id=trade, side="buy", lots=1,
                    price_ticks=100, liquidity_role="taker", fee_counts={"USDT": 1})),
                row("funding", "funding", 8, 8, 7, dict(bill_id="500", eligible_lots=1, fixing_at=7,
                                                       revision=0, amount_counts={"USDT": -1})),
                row("end", "terminal", 9, 9, 8, closing)])


def _compare(expected, observed):
    return compare(expected, observed, expected_raw_sha256=RAW, observed_raw_sha256=RAW)


def test_logical_lineage_and_late_fill_join_across_different_venue_ids():
    model = _capture()
    observed = _capture("venue_demo", order="4056638291302936577", trade="9007199254740995")
    duplicate = deepcopy(observed["events"][5])
    duplicate["receive_sequence"] = 7
    observed["events"].insert(6, duplicate)
    for i in (7, 8):
        observed["events"][i]["receive_sequence"] += 1
    result = _compare(model, observed)
    assert result["status"] == "MATCH_NORMALIZED_CAPTURE"
    assert (result["reconnects"], result["expected_events"], result["observed_events"]) == (1, 8, 8)


@pytest.mark.parametrize("changed", ("lots", "price_ticks", "liquidity_role", "fee_counts", "received_at"))
def test_same_nav_does_not_mask_first_execution_divergence(changed):
    other = _capture("paper")
    replacement = {"lots": 2, "price_ticks": 101, "liquidity_role": "maker", "fee_counts": {"USDT": -1}}
    row = other["events"][5]
    if changed == "received_at":
        row[changed] = 8
    else:
        row["facts"][changed] = replacement[changed]
    result = _compare(_capture(), other)
    assert result["status"] == "DIVERGENCE" and result["index"] == 5
    assert result["expected"]["key"] == result["observed"]["key"] == "trade"


def test_normalized_receipts_compare_json_types_inside_order_facts():
    model = _capture()
    observed = _capture("paper")
    model["events"][1]["facts"]["terms"] = {"reduce_only": True}
    observed["events"][1]["facts"]["terms"] = {"reduce_only": 1}
    result = _compare(model, observed)
    assert result["status"] == "DIVERGENCE"
    assert result["index"] == 1


@pytest.mark.parametrize("failure", ("raw", "float_id", "misbound_order", "missing_reconnect", "conflict", "future_quote"))
def test_capture_rejects_unqualified_ownership_and_provenance(failure):
    other = _capture()
    trade = other["events"][5]
    if failure == "raw":
        other["raw_sha256"] = "d" * 64
    elif failure == "float_id":
        trade["facts"]["trade_id"] = float(2**53 + 1)
    elif failure == "misbound_order":
        trade["facts"]["order_id"] = "8300001"
    elif failure == "missing_reconnect":
        other["events"].pop(4)
    elif failure == "conflict":
        duplicate = deepcopy(trade)
        duplicate["receive_sequence"] = 7
        duplicate["facts"]["lots"] = 2
        other["events"].insert(6, duplicate)
    else:
        trade["available_at"] = 8
    with pytest.raises(ValueError):
        _compare(_capture(), other)


def test_explicit_profile_diff_cannot_be_certified_by_same_economics():
    observed = _capture("venue_demo")
    observed["profile"]["policy_sha256"] = "f" * 64
    assert _compare(_capture(), observed) == {"status": "PROFILE_MISMATCH", "fields": ["policy_sha256"]}


def test_matching_captures_cannot_book_the_same_funding_bill_revision_twice():
    model = _capture()
    bill = model["events"][-2]
    repeated = deepcopy(bill)
    repeated.update(source_id="bill-reingested", key="funding-again", receive_sequence=bill["receive_sequence"] + 1)
    model["events"].insert(-1, repeated)
    model["events"][-1]["receive_sequence"] += 1
    with pytest.raises(ValueError, match="duplicate funding bill revision"):
        _compare(model, deepcopy(model))

    # A distinct correction is a different economic fact. Redelivery of that
    # same source receipt does not create another economic row.
    repeated["facts"]["revision"] = 1
    repeated["facts"]["amount_counts"]["USDT"] = -2
    observed = deepcopy(model)
    redelivery = deepcopy(repeated)
    redelivery["receive_sequence"] += 1
    observed["events"].insert(-1, redelivery)
    observed["events"][-1]["receive_sequence"] += 1
    report = _compare(model, observed)
    assert report["status"] == "MATCH_NORMALIZED_CAPTURE"
    assert (report["expected_events"], report["observed_events"]) == (9, 9)


def test_funding_correction_must_refer_to_the_same_logical_bill():
    model = _capture()
    first = model["events"][-2]
    second = deepcopy(first)
    second.update(key="next-fixing", source_id="next-fixing", economic_at=9, available_at=9,
                  received_at=9, receive_sequence=8)
    second["facts"].update(bill_id="501", fixing_at=8)
    correction = deepcopy(first)
    correction.update(key="funding-correction", source_id="funding-correction", economic_at=10,
                      available_at=10, received_at=10, receive_sequence=9)
    correction["facts"].update(revision=1, amount_counts={"USDT": 1})
    model["events"][-1].update(economic_at=11, available_at=11, received_at=11, receive_sequence=10)
    model["events"][-1:-1] = [second, correction]

    observed = deepcopy(model)
    observed["source"] = "paper"
    aliases = {"500": "paper-initial", "501": "paper-next"}
    for event in observed["events"]:
        if event["kind"] == "funding":
            event["facts"]["bill_id"] = aliases[event["facts"]["bill_id"]]
    assert _compare(model, observed)["status"] == "MATCH_NORMALIZED_CAPTURE"

    # The visible amounts, clocks and terminal snapshot still agree.
    observed["events"][-2]["facts"]["bill_id"] = aliases["501"]
    result = _compare(model, observed)
    assert result["status"] == "DIVERGENCE"
    assert result["expected"]["funding_bill_key"] == "funding"
    assert result["observed"]["funding_bill_key"] == "next-fixing"
