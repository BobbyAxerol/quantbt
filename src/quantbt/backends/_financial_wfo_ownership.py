"""Process-local weak ownership of financial WFO callback actor identities."""
from threading import Lock
from weakref import WeakValueDictionary


_LIVE_ACTORS = WeakValueDictionary()
_ACTOR_LOCK = Lock()


def claim_financial_wfo_actor(actor, *, callback="on_order_event"):
    """Claim one fresh actor, without retaining its callback or execution state."""
    if not callable(getattr(actor, callback, None)):
        raise TypeError(f"financial WFO callback must implement {callback}")
    identity = id(actor)
    with _ACTOR_LOCK:
        if _LIVE_ACTORS.get(identity) is actor:
            raise ValueError("financial WFO factory reused a live callback actor")
        try:
            _LIVE_ACTORS[identity] = actor
        except TypeError as error:
            raise TypeError(
                "financial WFO callback ownership unsupported: actor must support weak references"
            ) from error
