"""Read primary retained order state; no OHLC matching or financial replay."""
from ..core.order_ambiguity import OrderAmbiguityHistoryV1, OrderAmbiguityObservationV1


def reactive_history(session):
    end=min(session.window.end,max(session.window.start,int(session.processed_bar)+1))
    if not session.retain_terminal_orders:
        return OrderAmbiguityHistoryV1("OMITTED_BY_RETENTION","terminal_order_state_not_retained",
            "unavailable",session.window.start,end)
    rows=[]
    for state in session.orders:
        value=state.ambiguity_history
        rows.append(OrderAmbiguityObservationV1(int(state.command_index),state.command.order_id,value is not None,
            None if value is None or value[0]<0 else value[0],None if value is None else value[1]))
    return OrderAmbiguityHistoryV1("AVAILABLE","python_reactive_primary_matcher_v1","reactive_creation_sequence",
        session.window.start,end,tuple(rows))


def unavailable_history(start_bar,end_bar,*,omitted=False):
    if type(omitted) is not bool:
        raise ValueError("exact omitted-history flag required")
    return OrderAmbiguityHistoryV1("OMITTED_BY_RETENTION" if omitted else "UNAVAILABLE",
        "history_not_retained" if omitted else "native_primary_history_transport_not_qualified",
        "unavailable",start_bar,end_bar)
