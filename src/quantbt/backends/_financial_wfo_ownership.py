"""Process-local weak ownership of financial callback actor identities."""
from threading import Lock
from weakref import WeakValueDictionary, ref


_LIVE_ACTORS = WeakValueDictionary()
_ACTOR_LOCK = Lock()


class ReusedFinancialCallbackActor(ValueError):
    def __init__(self, actor_index: int) -> None:
        self.actor_index = actor_index
        super().__init__("financial WFO factory reused a live callback actor")


def claim_financial_callback_actors(actors):
    """Atomically claim a batch without retaining actor state after it dies."""
    with _ACTOR_LOCK:
        pending = {}
        for index, actor in enumerate(actors):
            identity = id(actor)
            try:
                ref(actor)
            except TypeError as error:
                raise TypeError(
                    "financial WFO callback ownership unsupported: actor must support weak references"
                ) from error
            if identity in pending or _LIVE_ACTORS.get(identity) is actor:
                raise ReusedFinancialCallbackActor(index)
            pending[identity] = actor
        _LIVE_ACTORS.update(pending)


def claim_financial_wfo_actor(actor, *, callback="on_order_event"):
    """Claim one fresh actor, without retaining its callback or execution state."""
    if not callable(getattr(actor, callback, None)):
        raise TypeError(f"financial WFO callback must implement {callback}")
    claim_financial_callback_actors((actor,))
