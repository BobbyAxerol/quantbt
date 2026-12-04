"""Typed handoff eligibility compiled into the existing callback scheduler."""
from dataclasses import dataclass
from functools import partial
from typing import Callable
import weakref

import pandas as pd

from ..optimization.meta_selection.common import MetaRecordError, digest
from ..optimization.meta_selection.handoff import DecisionHandoff


def _construct(factory, handoff, at):
    return factory(handoff.read_params(available_as_of=at))


class _FreshCallbackActors:
    """Per-run identity guard; normal actors are retained only weakly."""

    def __init__(self):
        self._seen = []

    def claim(self, actor):
        live = []
        for weak, reference in self._seen:
            previous = reference() if weak else reference
            if previous is actor:
                raise ValueError("callback activation factory reused a policy actor")
            if previous is not None:
                live.append((weak, reference))
        try:
            live.append((True, weakref.ref(actor)))
        except TypeError:
            # Slot-only actors cannot be observed weakly; retain identity until
            # this finite run ends instead of accepting a stale policy instance.
            live.append((False, actor))
        self._seen = live


@dataclass(frozen=True, slots=True)
class WfoCallbackActivationPlanV1:
    """One eligible incumbent plus explicitly applied, clocked replacements.

    The factory receives detached selected params only at activation. It must
    return a fresh callback strategy; no training account or policy state is
    imported. The host retains its existing account and outstanding orders.
    """

    initial: DecisionHandoff
    pending: tuple[DecisionHandoff, ...]
    strategy_factory: Callable
    schema: str = "wfo-callback-activation-v1"

    def __post_init__(self):
        object.__setattr__(self, "pending", tuple(self.pending))
        if self.schema != "wfo-callback-activation-v1" or not callable(self.strategy_factory):
            raise ValueError("callback activation requires a registered schema and factory")
        previous = None
        for handoff in (self.initial, *self.pending):
            if type(handoff) is not DecisionHandoff or handoff.effective_at is None:
                raise TypeError("callback activation requires DecisionHandoff with explicit effective_at")
            if (handoff.decision.actual_evaluation_id is None
                    or handoff.decision.mode not in {"active", "shadow"}):
                raise MetaRecordError("unapplied proposal cannot activate a WFO callback")
            if previous is not None and (
                handoff.task.family.family_id != previous.task.family.family_id
                or handoff.effective_at <= previous.effective_at
                or handoff.task.data_cutoff < previous.task.data_cutoff
            ):
                raise MetaRecordError("callback activation requires same-family chronological handoffs")
            previous = handoff

    def validate_start(self, start):
        start = pd.Timestamp(start)
        if (start.tzinfo is None or self.initial.effective_at > start
                or self.initial.decision.ready_at > start):
            raise MetaRecordError("initial incumbent is not eligible at account start")

    @staticmethod
    def actor_owner():
        return _FreshCallbackActors()

    def bind(self, index, window_type):
        """Compile typed eligibility, without reading params or creating actors."""
        self.validate_start(index[0])
        handoffs = (self.initial, *self.pending)
        offsets = [0] + [int(index.searchsorted(h.effective_at, side="left")) for h in self.pending]
        parts, bindings = [], []
        for number, (handoff, start) in enumerate(zip(handoffs, offsets, strict=True)):
            stop = offsets[number + 1] if number + 1 < len(offsets) else len(index)
            if start >= stop:
                continue
            calendar = index[start:stop]
            parts.append(window_type("event_driven", calendar,
                strategy_factory=partial(_construct, self.strategy_factory, handoff, calendar[0])))
            bindings.append(handoff)
        return tuple(parts), tuple(bindings)

    @staticmethod
    def activation_record(handoff, at):
        d = handoff.decision
        return dict(schema="wfo-callback-activation-event-v1", handoff_id=handoff.handoff_id,
            decision_id=d.decision_id, information_as_of=d.information_as_of.isoformat(),
            fit_completed_at=None if d.fit_completed_at is None else d.fit_completed_at.isoformat(),
            ready_at=d.ready_at.isoformat(), effective_at=handoff.effective_at.isoformat(),
            activated_at=pd.Timestamp(at).isoformat(), params_digest=digest(handoff.selected_params),
            mode=d.mode, account_state_imported=False)
