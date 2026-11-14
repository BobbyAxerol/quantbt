"""Authored finite Packet A facts, not a matcher or policy implementation.

Only the nine named case/variant combinations are defined. Helpers expand
repeated literal table rows; no request or engine object is executed here.
"""
from dataclasses import dataclass, field

CASES = ("G01", "G02", "G03")
GRID = (1, 2, 3, 4, 5, 6, 8, 20, 21, 99)
ROLE = ("Entry", "TakeProfit { target: 0 }", "Stop")
KINDS = {1: "Accepted", 2: "Rejected", 3: "Filled", 7: "Canceled", 10: "Expired"}


@dataclass(frozen=True)
class Command:
    cid: int
    oid: int
    at: int
    lots: int = 0
    price: int = 0
    side: int = 0
    expiry: int | None = None


@dataclass(frozen=True)
class Report:
    label: str
    oid: int
    cid: int
    at: int
    kind: int
    accepted: int
    filled: int
    working: int
    remainder: int
    delta: int = 0
    price: int = 0
    reason: str | None = None


@dataclass(frozen=True)
class Event:
    label: str
    at: int
    step: int
    action: str
    reports: tuple = ()
    commands: tuple = ()
    # Explicit operation rows: (label, ((currency,bucket,before,after), ...)).
    operations: tuple = ()
    # Explicit trace additions: (kind, order, command, report, price, aux, known, text).
    trace: tuple = ()
    stop: str | None = None
    source: tuple | None = None
    observed: tuple | None = None


@dataclass
class Facts:
    case: str
    variant: str
    commands: list = field(default_factory=list)
    events: list = field(default_factory=list)
    responses: list = field(default_factory=list)


def trace(kind, *, oid=None, cid=None, report=None, price=None, aux=None,
          known=None, text=None):
    return (kind, oid, cid, report, price, aux, known, text)


def _reserve(label, currency, free, reserved, amount):
    return (label, ((currency, 0, free, free-amount),
                    (currency, 1, reserved, reserved+amount)))


def _release(label, currency, free, reserved, amount):
    return (label, ((currency, 1, reserved, reserved-amount),
                    (currency, 0, free, free+amount)))


def _trade(label, q, base, side, lots, price):
    rows = ((0, 0, q, q-side*lots*price), (1, 0, base, base+side*lots))
    return (label, rows if side > 0 else rows[::-1])


def facts(case, variant="literal"):
    if case not in CASES or variant not in ("literal", "future", "default"):
        raise ValueError("N07 unregistered case/variant")
    f = Facts(case, variant)
    default, future, race = variant == "default", variant == "future", case == "G03"
    expiry = 5 if case == "G02" else 100
    f.commands = [Command(10000, 10000, 0, 10, 100, 1),
                  Command(10001, 10001, 2, 4, 110, -1, 100),
                  Command(10002, 10002, 4, 6, 94, -1, expiry)]
    e = f.events

    def event(label, at, step, action, **kw):
        row = Event(label, at, step, action, **kw)
        e.append(row)
        return row

    def wake(label, at, step, commands=(), **kw):
        return event(label, at, step, "wake", commands=commands, **kw)

    def publish(label, at, step, action, reports, operations=(), extra=(),
                before=(), stop=None, feedback=True, wake_at=None):
        additions = list(before)
        for report in reports:
            additions.append(trace("report", oid=report.oid, report=report.label,
                                   text=KINDS[report.kind]))
            if report.label == "entry.fill":
                additions.append(trace("protection_activation", text="ProtectionActivated"))
            observation = (20, 120) if future and at >= 20 else (4, 90) if at >= 4 else (2, 110) if at >= 2 else None
            if observation:
                additions.append(trace("protection_evaluation", price=observation[1], known=observation[0]))
        additions.extend(extra)
        event(label, at, step, action, reports=tuple(reports), operations=operations,
              trace=tuple(additions), stop=stop)
        if feedback:
            for report in reports:
                event("feedback."+report.label, at, step+1, "feedback", reports=(report,))
            wake("wake."+label, at, step+1 if wake_at is None else wake_at)

    event("setup.orders", 0, 0, "setup", source=(1 << 56, (1 << 63) | (1 << 56), 0))
    if not default:
        event("setup.business", 0, 0, "setup", source=((1 << 56)+(1 << 51), (1 << 63) | ((1 << 56)+(1 << 51)), 0))
    event("setup.algorithms", 0, 0, "setup", source=((1 << 56)+(1 << 53), (1 << 63) | ((1 << 56)+(1 << 53)), 0))
    wake("wake.initial", 0, 1, (10000,))
    publish("arrival.entry", 0, 2, "arrival",
            (Report("entry.accept", 10000, 10000, 0, 1, 10, 0, 10, 0),),
            (_reserve("entry.reserve", 0, 2000, 0, 1000),))
    event("opportunity.entry", 1, 0, "opportunity", source=(510001, 511, 0))
    publish("match.entry", 1, 1, "match",
            (Report("entry.fill", 10000, 10000, 1, 3, 10, 10, 0, 0, 10, 100),),
            (_release("entry.release", 0, 1000, 1000, 1000),
             _trade("entry.trade", 2000, 0, 1, 10, 100)))
    event("observation.tp", 2, 0, "observation", source=(500002, 502, 0), observed=(110, 2),
          trace=(trace("observation", price=110), trace("trigger", price=110, text=ROLE[1])))
    event("feedback.observation.tp", 2, 1, "observation_feedback")
    wake("wake.tp", 2, 1, (10001,))
    publish("arrival.tp", 2, 2, "arrival",
            (Report("tp.accept", 10001, 10001, 2, 1, 4, 0, 4, 0),),
            (_reserve("tp.reserve", 1, 10, 0, 4),))
    if race:
        event("opportunity.tp", 3, 0, "opportunity", source=(510002, 511, 1))
        publish("match.tp", 3, 1, "match",
                (Report("tp.fill", 10001, 10001, 3, 3, 4, 2, 2, 0, 2, 110),),
                (_release("tp.fill.release", 1, 6, 4, 4), _trade("tp.trade", 1000, 10, -1, 2, 110),
                 _reserve("tp.remainder.reserve", 1, 8, 0, 2)))
    event("observation.stop", 4, 0, "observation", source=(500003, 502, 1), observed=(90, 4),
          trace=(trace("observation", price=90), trace("trigger", price=95, text=ROLE[2])))
    event("feedback.observation.stop", 4, 1, "observation_feedback")
    wake("wake.stop", 4, 1, (10002,))
    if case == "G01" and not default:
        event("arrival.stop.deferred", 4, 2, "arrival")
        r = Report("stop.reject", 10002, 10002, 5, 2, 0, 0, 0, 6,
                   reason="DECLARED_MODELED_PLACE_REJECTED")
        publish("response.stop.reject", 5, 0, "response", (r,))
        # Replace the authored post-report wake with its known retry action.
        e[-1] = Event(e[-1].label, 5, 1, "wake", commands=(10003,))
        f.commands.append(Command(10003, 10003, 5, 6, 94, -1, 100))
        publish("arrival.retry", 5, 2, "arrival",
                (Report("retry.accept", 10003, 10003, 5, 1, 6, 0, 6, 0),),
                (_reserve("retry.reserve", 1, 6, 4, 6),))
        f.responses = [(520001, 521, 0, 10002, 10002, 1, (5,)*4, 0, "place_rejected", False, True)]
    else:
        publish("arrival.stop", 4, 2, "arrival",
                (Report("stop.accept", 10002, 10002, 4, 1, 6, 0, 6, 0),),
                (_reserve("stop.reserve", 1, 6, 2 if race else 4, 6),))
        if race:
            # The prior TP opportunity is price-eligible but stale at4.
            e.insert(len(e)-2, Event("match.stale.tp", 4, 3, "match"))
    if case == "G02":
        publish("expiry.stop", 5, 0, "expiry",
                (Report("stop.expire", 10002, 10002, 5, 10, 6, 0, 0, 6, reason="GTD_EXPIRED"),),
                (_release("stop.expire.release", 1, 0, 10, 6),))
        for index in range(11):
            cid = 10003+index
            f.commands.append(Command(cid, cid, 5, 6, 94, -1, 5))
            previous = e[-1]
            e[-1] = Event(previous.label, 5, 2*index+1, "wake", commands=(cid,))
            publish("arrival.retry."+str(index), 5, 2*index+2, "arrival",
                    (Report("retry.reject."+str(index), cid, cid, 5, 2, 0, 0, 0, 6,
                            reason="EXPIRED_ON_ARRIVAL"),))
        f.commands.append(Command(10014, 10001, 5))
        previous = e[-1]
        e[-1] = Event(previous.label, 5, 23, "wake", commands=(10014,), stop="MAXIMUM_ACTIONS",
                      trace=(trace("stopped", text="MAXIMUM_ACTIONS"),
                             trace("cancel_request", oid=10001, text="MaximumActions")))
        publish("arrival.tp.cancel", 5, 24, "arrival",
                (Report("tp.cancel", 10001, 10014, 5, 7, 4, 0, 0, 4),),
                (_release("tp.cancel.release", 1, 6, 4, 4),))
    if race:
        event("opportunity.stop", 5, 0, "opportunity", source=(510003, 511, 2))
        publish("match.stop", 5, 1, "match",
                (Report("stop.fill", 10002, 10002, 5, 3, 6, 3, 3, 0, 3, 94),),
                (_release("stop.fill.release", 1, 0, 8, 6), _trade("stop.trade", 1220, 6, -1, 3, 94),
                 _reserve("stop.remainder.reserve", 1, 3, 2, 3)),
                before=(trace("cancel_request", oid=10001, text="OcoFill"),))
        e[-1] = Event(e[-1].label, 5, 2, "wake", commands=(10003,))
        f.commands.append(Command(10003, 10001, 5))
        if not default:
            event("arrival.tp.cancel.deferred", 5, 3, "arrival")
            publish("response.tp.cancel.reject", 6, 0, "response",
                    (Report("tp.cancel.reject", 10001, 10003, 6, 2, 4, 2, 2, 0,
                            reason="DECLARED_MODELED_CANCEL_REJECTED"),),
                    before=(trace("stopped", text="KNOWN_CANCEL_REJECTED"),
                            trace("cancel_request", oid=10002, text="ProtectionCorrection")),
                    stop="KNOWN_CANCEL_REJECTED")
            e[-1] = Event(e[-1].label, 6, 1, "wake", commands=(10004,))
            f.commands.append(Command(10004, 10002, 6))
            event("arrival.stop.cancel.deferred", 6, 2, "arrival")
            publish("response.stop.cancel", 8, 0, "response",
                    (Report("stop.cancel", 10002, 10004, 8, 7, 6, 3, 0, 3),),
                    (_release("stop.cancel.release", 1, 0, 5, 3),))
            f.responses = [(520001, 521, 0, 10003, 10001, 1, (6,)*4, 0, "cancel_rejected", False, True),
                           (520002, 521, 1, 10004, 10002, 1, (8,)*4, 0, "cancel_accepted", False, True)]
        else:
            publish("arrival.tp.cancel", 5, 3, "arrival",
                    (Report("tp.cancel", 10001, 10003, 5, 7, 4, 2, 0, 2),),
                    (_release("tp.cancel.release", 1, 0, 5, 2),))
            e[-1] = Event(e[-1].label, 5, 4, "wake", commands=(10004,))
            f.commands.append(Command(10004, 10003, 5, 2, 94, -1, 100))
            publish("arrival.extra.stop", 5, 5, "arrival",
                    (Report("extra.accept", 10003, 10004, 5, 1, 2, 0, 2, 0),),
                    (_reserve("extra.reserve", 1, 2, 3, 2),))
            e.insert(len(e)-2, Event("match.exhausted.stop", 5, 6, "match"))
    if future:
        event("observation.future", 20, 0, "observation", source=(530001, 531, 0),
              observed=(120, 20), trace=(trace("observation", price=120),))
        event("feedback.observation.future", 20, 1, "observation_feedback")
        wake("wake.future", 20, 1)
        event("opportunity.future", 21, 0, "opportunity", source=(530002, 532, 0))
        if case == "G01":
            publish("match.future", 21, 1, "match",
                    (Report("tp.future.fill", 10001, 10001, 21, 3, 4, 4, 0, 0, 4, 120),
                     Report("retry.future.fill", 10003, 10003, 21, 3, 6, 6, 0, 0, 6, 120)),
                    (_release("tp.future.release", 1, 0, 10, 4), _trade("tp.future.trade", 1000, 4, -1, 4, 120),
                     _release("retry.future.release", 1, 0, 6, 6), _trade("retry.future.trade", 1480, 6, -1, 6, 120)),
                    before=(trace("cancel_request", oid=10003, text="OcoFill"),))
        elif race:
            publish("match.future", 21, 1, "match",
                    (Report("tp.future.fill", 10001, 10003, 21, 3, 4, 4, 0, 0, 2, 120),),
                    (_release("tp.future.release", 1, 3, 2, 2), _trade("tp.future.trade", 1502, 5, -1, 2, 120)))
        else:
            event("match.future.empty", 21, 1, "match")
    # Expiry phase precedes the already-scheduled deadline wake at microstep0.
    if case == "G02" or (race and default) or future:
        event("expiry.tp.noop", 100, 0, "expiry")
    else:
        publish("expiry.tp", 100, 0, "expiry",
                (Report("tp.expire", 10001, 10003 if race else 10001, 100, 10,
                        4, 2 if race else 0, 0, 2 if race else 4, reason="GTD_EXPIRED"),),
                (_release("tp.expire.release", 1, 3 if race else 0, 2 if race else 10, 2 if race else 4),),
                feedback=False)
    if case == "G01":
        oid = 10002 if default else 10003
        if future:
            event("expiry.last.stop.noop", 100, 0, "expiry")
        else:
            publish("expiry.last.stop", 100, 0, "expiry",
                    (Report("last.stop.expire", oid, oid, 100, 10, 6, 0, 0, 6, reason="GTD_EXPIRED"),),
                    (_release("last.stop.release", 1, 4, 6, 6),), feedback=False)
    elif race:
        if not default:
            event("expiry.stop.noop", 100, 0, "expiry")
        else:
            publish("expiry.stop", 100, 0, "expiry",
                    (Report("stop.expire", 10002, 10002, 100, 10, 6, 3, 0, 3, reason="GTD_EXPIRED"),),
                    (_release("stop.expire.release", 1, 0, 5, 3),), feedback=False)
            publish("expiry.extra", 100, 0, "expiry",
                    (Report("extra.expire", 10003, 10004, 100, 10, 2, 0, 0, 2, reason="GTD_EXPIRED"),),
                    (_release("extra.expire.release", 1, 3, 2, 2),), feedback=False)
    deadline_stop = None if (case == "G02" or (race and not default) or (case == "G01" and future)) else "DEADLINE_INCOMPLETE"
    wake("wake.deadline", 100, 0, stop=deadline_stop,
         trace=() if deadline_stop is None else (trace("stopped", text=deadline_stop),))
    terminals = [r for row in e if row.at == 100 for r in row.reports]
    for report in terminals:
        event("feedback."+report.label, 100, 1, "feedback", reports=(report,))
    for row in tuple(e):
        if row.at == 100 and row.reports and row.action == "expiry":
            wake("wake."+row.label, 100, 1)
    # The input response event IDs are fixed; generated labels remain symbolic.
    response_ids = {"response.stop.reject": (520001, 521, 0),
                    "response.tp.cancel.reject": (520001, 521, 0),
                    "response.stop.cancel": (520002, 521, 1)}
    f.events = [Event(**(vars(row) | {"source": response_ids[row.label]}))
                if row.label in response_ids else row for row in e]
    return f


def purposes():
    return tuple(dict(case=case, variant=variant, retention=retention,
                      expected_scope="COMPLETE_AUTHORED_GETTER_TREE", native_proof=False)
                 for case in CASES for variant, retention in (
                     ("literal", "audit"), ("future", "audit"), ("default", "audit"),
                     ("literal", "score"), ("literal", "compact")))
