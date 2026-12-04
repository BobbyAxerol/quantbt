"""Immutable primary-matcher history, separate from eventual fill ambiguity."""
from dataclasses import asdict, dataclass

import numpy as np


NATIVE_ORDER_AMBIGUITY_LIMIT_V1 = 65_536


def validate_native_order_ambiguity_limit(value):
    if value is not None and (type(value) is not int or not 1 <= value <= NATIVE_ORDER_AMBIGUITY_LIMIT_V1):
        raise ValueError("native_order_ambiguity_capture_limit requires None or an exact int in 1..65536")
    return value


def native_order_ambiguity_request_metadata(value):
    limit = validate_native_order_ambiguity_limit(value)
    return {} if limit is None else {"native_order_ambiguity_capture_v1": {"limit": limit}}


@dataclass(frozen=True, slots=True)
class OrderAmbiguityObservationV1:
    order_instance: int
    order_id: str | None
    evaluated: bool
    first_bar: int | None
    first_code: int | None

    def __post_init__(self):
        if type(self.order_instance) is not int or self.order_instance < 0:
            raise ValueError("nonnegative exact order-instance index required")
        if self.order_id is not None and (type(self.order_id) is not str or not self.order_id):
            raise ValueError("optional nonempty source order identity required")
        if type(self.evaluated) is not bool:
            raise ValueError("exact matcher-observed flag required")
        if not self.evaluated:
            if self.first_bar is not None or self.first_code is not None:
                raise ValueError("unobserved order cannot claim a measured ambiguity code")
        elif type(self.first_code) is not int or self.first_code not in (0, 1, 2):
            raise ValueError("known versioned ambiguity code required")
        elif self.first_code == 0:
            if self.first_bar is not None:
                raise ValueError("no ambiguity has no first-ambiguity bar")
        elif type(self.first_bar) is not int or self.first_bar < 0:
            raise ValueError("positive ambiguity requires its actual first bar")


@dataclass(frozen=True, slots=True)
class OrderAmbiguityHistoryV1:
    status: str
    source: str
    identity_kind: str
    start_bar: int
    end_bar: int
    records: tuple[OrderAmbiguityObservationV1, ...] = ()

    def __post_init__(self):
        if type(self.status) is not str or self.status not in ("AVAILABLE", "OMITTED_BY_RETENTION", "UNAVAILABLE"):
            raise ValueError("explicit ambiguity-history support status required")
        if type(self.source) is not str or not self.source:
            raise ValueError("primary producer or missing-support reason required")
        if type(self.identity_kind) is not str or self.identity_kind not in ("static_command_slot", "reactive_creation_sequence", "native_creation_sequence", "unavailable"):
            raise ValueError("explicit source order-instance coordinate required")
        if (type(self.start_bar) is not int or type(self.end_bar) is not int
                or not 0 <= self.start_bar <= self.end_bar):
            raise ValueError("explicit half-open executed bar support required")
        if type(self.records) is not tuple or any(type(r) is not OrderAmbiguityObservationV1 for r in self.records):
            raise TypeError("immutable typed primary observations required")
        if len({r.order_instance for r in self.records}) != len(self.records):
            raise ValueError("duplicate order-instance observation")
        if self.status != "AVAILABLE" and self.records:
            raise ValueError("missing or omitted history cannot contain measured observations")
        if self.status == "AVAILABLE" and self.identity_kind == "unavailable":
            raise ValueError("available observations require source identity")
        if self.start_bar == self.end_bar and any(r.evaluated for r in self.records):
            raise ValueError("empty executed window cannot claim a matching decision")
        if any(r.first_bar is not None and not self.start_bar <= r.first_bar < self.end_bar for r in self.records):
            raise ValueError("first ambiguity outside the declared executed window")

    def metadata(self):
        value=asdict(self)
        value.update(schema="quantbt.order_ambiguity_history.v1",scope="PRIMARY_MATCHER_ORDER_INSTANCES_IN_EXECUTED_WINDOW",
            fill_ambiguity_replaced=False)
        for record in value["records"]:
            record["observation_status"]=("NOT_OBSERVED" if not record["evaluated"] else
                "OBSERVED_NO_AMBIGUITY" if record["first_code"] == 0 else "FIRST_AMBIGUITY_RETAINED")
        return value


def history_from_buffers(*, order_ids, actions, evaluated, first_bar, first_code,
                         start_bar, end_bar):
    """Validate detached output buffers; never infer matching from order/fill IDs."""
    values=((evaluated,np.dtype(bool)),(first_bar,np.dtype("int64")),(first_code,np.dtype("int64")))
    if type(order_ids) is not tuple or type(actions) is not tuple or len(order_ids)!=len(actions):
        raise ValueError("immutable full command identity and action roster required")
    if any(type(a) is not int or a not in range(5) for a in actions):
        raise ValueError("exact command action codes required")
    if any(type(a) is not np.ndarray or a.dtype!=dtype or a.ndim!=1 or a.size!=len(order_ids) for a,dtype in values):
        raise ValueError("exact native boolean/int64 one-dimensional history buffers required")
    records=[]
    for index,(identity,action) in enumerate(zip(order_ids,actions,strict=True)):
        observed=bool(evaluated[index]);bar=int(first_bar[index]);code=int(first_code[index])
        if (not observed and (bar!=-1 or code!=0)) or (code==0 and bar!=-1):
            raise ValueError("unknown or zero-code history has invalid producer sentinels")
        if action not in (0,2):
            if observed or bar!=-1 or code!=0:raise ValueError("non-order command cannot claim a matching decision")
            continue
        records.append(OrderAmbiguityObservationV1(index,identity,observed,None if bar==-1 else bar,
            code if observed else None))
    return OrderAmbiguityHistoryV1("AVAILABLE","python_static_primary_matcher_v1","static_command_slot",
        start_bar,end_bar,tuple(records))
