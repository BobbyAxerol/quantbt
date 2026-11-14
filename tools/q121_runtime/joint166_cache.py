"""Bounded derived-input custody; no pickle, financial output or account cache."""
from . import campaign164_store as store
from .joint166_facts import JointFacts
from examples._q121_carry_inputs import CarryFacts

SCHEMA = "quantbt.joint166.original_decimal_inputs.v1"
RAW_CAP, ENCODED_CAP = 32*1024**2, 16*1024**2


def write_inputs(root, facts):
    if type(facts) is not JointFacts:
        raise TypeError("typed joint facts required")
    value = dict(schema=SCHEMA, spot=facts.carry.spot, perpetual=facts.carry.perpetual,
        funding=facts.carry.funding, carry_identity=facts.carry.source_identity,
        ohlc=facts.ohlc_rows, market_identity=facts.market_identity, custody_identity=facts.custody_identity,
        fx_sha256=store.digest(facts.fx_raw), schedule_sha256=store.digest(facts.schedule_raw))
    raw = store.json_bytes(value)
    store.require(len(raw) <= RAW_CAP, "joint input raw budget")
    ref = store.BlobStore(root, max_store_bytes=ENCODED_CAP).put(raw)
    store.require(ref["encoded_bytes"] <= ENCODED_CAP, "joint input encoded budget")
    return ref


def read_inputs(root, ref, *, fx_raw, schedule_raw):
    store.validate_ref(ref, "request")
    store.require(ref["raw_bytes"] <= RAW_CAP and ref["encoded_bytes"] <= ENCODED_CAP,
                  "joint input read budget")
    value = store.json_object(store.get_blob(root, ref, "request"))
    store.require(set(value) == {"schema", "spot", "perpetual", "funding", "carry_identity", "ohlc",
        "market_identity", "custody_identity", "fx_sha256", "schedule_sha256"}
        and value["schema"] == SCHEMA, "joint input cache schema")
    store.require(value["fx_sha256"] == store.digest(fx_raw)
        and value["schedule_sha256"] == store.digest(schedule_raw), "joint input qualified source changed")
    for name, width, maximum in (("spot", 3, 40000), ("perpetual", 3, 40000),
                                 ("funding", 2, 10000), ("ohlc", 5, 40000)):
        rows = value[name]
        store.require(type(rows) is list and 0 < len(rows) <= maximum
            and all(type(row) is list and len(row) == width for row in rows), "joint input row shape/budget")
        value[name] = tuple(tuple(row) for row in rows)
    carry = CarryFacts(value["spot"], value["perpetual"], value["funding"], value["carry_identity"])
    store.require(len(value["ohlc"]) == len(carry.perpetual)
        and all(row[0] == original[0] and row[1] == original[1] and row[4] == original[2]
                for row,original in zip(value["ohlc"], carry.perpetual, strict=True)),
        "joint original OHLC/carry source population differs")
    for name in ("market_identity", "custody_identity"):
        text = value[name]
        store.require(type(text) is str and len(text) == 64
            and all(c in "0123456789abcdef" for c in text), "joint input market/custody identity")
    return JointFacts(carry, value["ohlc"], fx_raw, schedule_raw,
                      value["market_identity"], value["custody_identity"])
