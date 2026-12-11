"""Compare two normalized execution captures without placing or replaying orders."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re


SCHEMA = "quantbt.execution_receipts.v1"
HASH = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
PROFILE = {"venue", "product", "account_mode", "quote", "contract", "clock_policy",
           "instrument_sha256", "policy_sha256", "market_sha256", "intents_sha256"}
KINDS = {"opening", "submit", "accept", "reject", "trigger", "amend", "cancel",
         "expire", "fill", "funding", "liquidation", "disconnect", "reconnect", "terminal"}
SNAPSHOTS = {"opening", "reconnect", "terminal"}
ORDER_EVENTS = {"submit", "accept", "reject", "trigger", "amend", "cancel", "expire", "fill", "liquidation"}
ORDER_EFFECTS = {"accept", "trigger", "amend", "cancel", "expire"}
INSTRUMENT_EVENTS = ORDER_EVENTS | {"funding"}
SOURCES = {"modeled", "paper", "venue_demo", "venue_live"}
EVENT = {"source_id", "key", "kind", "economic_at", "available_at", "received_at", "receive_sequence", "facts"}


def _dict(values):
    result = {}
    for key, value in values:
        if key in result:
            raise ValueError("duplicate JSON key " + key)
        result[key] = value
    return result


def _nonempty(value):
    return type(value) is str and 0 < len(value) <= 256 and value.isascii()


def _digest(value):
    return type(value) is str and HASH.fullmatch(value) is not None


def _facts(value):
    if value is None or type(value) in (str, bool, int):
        return True
    if type(value) is list:
        return all(_facts(item) for item in value)
    return type(value) is dict and all(_nonempty(key) and _facts(item) for key, item in value.items())


def _counts(value):
    return type(value) is dict and all(_nonempty(key) and type(count) is int for key, count in value.items())


def _capture(value, raw_hash):
    if type(value) is not dict or value.keys() != {"schema", "profile", "source", "raw_sha256", "events"}:
        raise ValueError("exact execution receipt capture required")
    if (value["schema"] != SCHEMA or not _nonempty(value["source"]) or value["source"] not in SOURCES
            or not _digest(value["raw_sha256"])
            or value["raw_sha256"] != raw_hash):
        raise ValueError("capture source and preserved raw SHA-256 required")
    profile = value["profile"]
    if (type(profile) is not dict or profile.keys() != PROFILE
            or not all(_digest(v) if k.endswith("_sha256") else _nonempty(v) for k, v in profile.items())):
        raise ValueError("full comparable profile and input identity required")
    if type(value["events"]) is not list or not value["events"]:
        raise ValueError("missing lifecycle event population")
    timeline, sources, seen_keys = [], {}, set()
    native_orders, logical_orders, order_instruments = {}, {}, {}
    trades, funding_revisions, instrument_presence = set(), set(), set()
    previous = None
    for event in value["events"]:
        if (type(event) is not dict or event.keys() != EVENT or not _nonempty(event["kind"]) or event["kind"] not in KINDS
                or not all(_nonempty(event[k]) for k in ("source_id", "key"))):
            raise ValueError("invalid order, funding or snapshot receipt")
        eo, av, rx, seq = (event[name] for name in ("economic_at", "available_at", "received_at", "receive_sequence"))
        if (any(type(x) is not int or not 0 <= x < 1 << 63 for x in (eo, av, rx, seq)) or not eo <= av <= rx
                or previous is not None and (rx < previous[0] or seq <= previous[1])):
            raise ValueError("invalid economic, availability or receive sequence at " + event["key"])
        previous = rx, seq
        facts = event["facts"]
        if type(facts) is not dict or not facts or not _facts(facts):
            raise ValueError("receipt facts require exact counts, text identifiers and named fields")
        kind = event["kind"]
        if kind in SNAPSHOTS and not (_counts(facts.get("cash_counts"))
                and _counts(facts.get("position_lots")) and _counts(facts.get("working_orders"))):
            raise ValueError("snapshot requires cash, positions and working orders")
        value_key = (event["key"], kind, eo, av, json.dumps(facts, sort_keys=True))
        if event["source_id"] in sources:
            if sources[event["source_id"]] != value_key:
                raise ValueError("conflicting duplicate source receipt at " + event["key"])
            continue
        sources[event["source_id"]] = value_key
        instrument = None
        if kind in INSTRUMENT_EVENTS:
            declared = "instrument" in facts
            instrument = facts.get("instrument")
            if declared and not _nonempty(instrument):
                raise ValueError("instrument must be a nonempty text identifier")
            instrument_presence.add(declared)
            if len(instrument_presence) > 1:
                raise ValueError("instrument is required on every order and funding receipt in this capture")
        if kind in ORDER_EVENTS:
            key, native = facts.get("order_key"), facts.get("order_id")
            if not _nonempty(key) or order_instruments.setdefault(key, instrument) != instrument:
                raise ValueError("order must bind to one instrument and logical lifecycle in the capture")
            if native is not None and (not _nonempty(native) or native_orders.setdefault((instrument, native), key) != key
                                       or logical_orders.setdefault(key, native) != native):
                raise ValueError("order must bind to one logical lifecycle in the capture")
        trade_identity = (instrument, facts.get("trade_id"))
        if kind in {"fill", "liquidation"} and not (
            {"order_id", "trade_id", "side", "lots", "price_ticks", "liquidity_role", "fee_counts"} <= facts.keys()
            and all(_nonempty(facts[key]) for key in ("order_id", "trade_id"))
            and type(facts["lots"]) is int and facts["lots"] > 0
            and type(facts["price_ticks"]) is int and facts["price_ticks"] > 0
            and facts["side"] in ("buy", "sell") and facts["liquidity_role"] in ("maker", "taker")
            and _counts(facts["fee_counts"]) and trade_identity not in trades
        ):
            raise ValueError("fill requires exact trade linkage, executable price, lots and fees")
        if kind in {"fill", "liquidation"}:
            trades.add(trade_identity)
        if kind == "funding":
            if not (_nonempty(facts.get("bill_id"))
                    and type(facts.get("eligible_lots")) is int and _counts(facts.get("amount_counts"))
                    and type(facts.get("fixing_at")) is int and 0 <= facts["fixing_at"] <= eo
                    and type(facts.get("revision")) is int and facts["revision"] >= 0):
                raise ValueError("funding requires an exact bill, fixing, eligible lots and settlement amounts")
            revision = (instrument, facts["bill_id"], facts["revision"])
            if revision in funding_revisions:
                raise ValueError("duplicate funding bill revision at " + event["key"])
            funding_revisions.add(revision)
        if event["key"] in seen_keys:
            raise ValueError("duplicate logical event key " + event["key"])
        seen_keys.add(event["key"])
        timeline.append(event)
    if (timeline[0]["kind"] != "opening" or timeline[-1]["kind"] != "terminal"
            or sum(row["kind"] in ("opening", "terminal") for row in timeline) != 2):
        raise ValueError("complete opening and terminal snapshots required")
    disconnected = False
    for row in timeline:
        if row["kind"] == "disconnect":
            if disconnected:
                raise ValueError("disconnect without its prior reconnect snapshot")
            disconnected = True
        if row["kind"] == "reconnect":
            if not disconnected:
                raise ValueError("reconnect without a preceding disconnect")
            disconnected = False
    if disconnected:
        raise ValueError("missing reconnect snapshot")
    return timeline


def _normalized(row, funding_bill_keys):
    # Keep physical venue IDs in the source packet. Match the logical event
    # identity across runs, with chronological and economic fields intact.
    output = {name: row[name] for name in ("key", "kind", "economic_at", "available_at", "received_at")}
    output["facts"] = {key: val for key, val in row["facts"].items() if key not in ("order_id", "trade_id", "bill_id")}
    if row["kind"] in ORDER_EFFECTS:
        output["order_id_present"] = row["facts"].get("order_id") is not None
    if row["kind"] == "funding":
        # Link every revision to the same logical first receipt across physical IDs.
        bill = (row["facts"].get("instrument"), row["facts"]["bill_id"])
        output["funding_bill_key"] = funding_bill_keys.setdefault(bill, row["key"])
    return output


def compare(expected, observed, *, expected_raw_sha256, observed_raw_sha256):
    left = _capture(expected, expected_raw_sha256)
    right = _capture(observed, observed_raw_sha256)
    if expected["profile"] != observed["profile"]:
        return {"status": "PROFILE_MISMATCH", "fields": sorted(key for key in PROFILE
                    if expected["profile"][key] != observed["profile"][key])}
    result = {"expected_source": expected["source"], "observed_source": observed["source"],
              "expected_events": len(left), "observed_events": len(right)}
    left_bill_keys, right_bill_keys = {}, {}
    for index, (one, two) in enumerate(zip(left, right)):
        one, two = _normalized(one, left_bill_keys), _normalized(two, right_bill_keys)
        # Preserve JSON scalar types, including nested terms and snapshots.
        if json.dumps(one, sort_keys=True) != json.dumps(two, sort_keys=True):
            return result | {"status": "DIVERGENCE", "index": index, "expected": one, "observed": two}
    if len(left) != len(right):
        return result | {"status": "POPULATION_MISMATCH", "first_missing_index": min(len(left), len(right))}
    return result | {"status": "MATCH_NORMALIZED_CAPTURE", "reconnects": sum(row["kind"] == "reconnect" for row in right)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expected", type=Path)
    parser.add_argument("observed", type=Path)
    parser.add_argument("--expected-raw", required=True, type=Path)
    parser.add_argument("--observed-raw", required=True, type=Path)
    args = parser.parse_args()

    def sha(path):
        with path.open("rb") as stream:
            return file_digest(stream, "sha256").hexdigest()

    try:
        result = compare(json.loads(args.expected.read_text(), object_pairs_hook=_dict),
                         json.loads(args.observed.read_text(), object_pairs_hook=_dict),
                         expected_raw_sha256=sha(args.expected_raw), observed_raw_sha256=sha(args.observed_raw))
    except (OSError, TypeError, ValueError) as error:
        result = {"status": "INCOMPLETE_OR_INVALID_CAPTURE", "reason": str(error)}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["status"] == "MATCH_NORMALIZED_CAPTURE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
