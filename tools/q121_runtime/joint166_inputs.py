"""Compose native inputs and fresh original policies, never execute an account."""
from dataclasses import dataclass
from types import SimpleNamespace

from examples._q121_carry_inputs import make_request
from examples._q121_carry_policy import CarryPolicy

from .apf166_coordinator import JointCoordinator
from .joint166_facts import JointFacts, SCHEDULE_SHA, fx_inputs, initial_ta_mark
from .joint166_request import build_joint_request, source_preflight
from .joint166_schedule import bind_schedules
from .joint166_tape import build_tape


@dataclass(frozen=True, slots=True)
class JointInputs:
    request: object
    schedules: object
    case: object
    tape: object
    source_counts: object
    carry_facts: object

    def strategy(self):
        """One fresh coordinator and original carry policy, not a second owner."""
        return JointCoordinator(self.case,
            carry_factory=lambda:CarryPolicy(self.carry_facts, self.schedules.carry_policies),
            native_ta_request=self.request.financial if self.tape is not None else None)


def make_case(facts, name, *, opening_at_ns, closing_at_ns, generate):
    if type(facts) is not JointFacts:
        raise TypeError("qualified original joint facts required")
    schedules = bind_schedules(facts.schedule_raw, expected_sha256=SCHEDULE_SHA,
        opening_at_ns=opening_at_ns, closing_at_ns=closing_at_ns)
    case, initial_fx, fx_events = fx_inputs(facts.fx_raw, name=name,
        opening_at_ns=opening_at_ns, closing_at_ns=closing_at_ns)
    base = make_request(facts.carry, SimpleNamespace(period=schedules.period,
        policies=schedules.carry_policies, retention="audit"))
    tape = None
    if case.entry_caps["ta_usd"]:
        tape = build_tape(facts.frame(), facts.ohlc_rows, schedules.ta_policies,
            opening_at_ns=opening_at_ns, closing_at_ns=closing_at_ns,
            budget_count=case.entry_caps["ta_usd"]*10**8, generate=generate)
    arguments = dict(ta_events=() if tape is None else tape.events,
        initial_ta_mark=initial_ta_mark(facts.ohlc_rows, opening_at_ns),
        initial_usd_fx=initial_fx, usd_fx_events=fx_events)
    request = build_joint_request(base, case, **arguments)
    counts = source_preflight(base, case, **arguments)
    return JointInputs(request, schedules, case, tape, counts, facts.carry)
