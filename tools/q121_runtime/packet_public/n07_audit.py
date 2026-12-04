"""Complete authored-field audit with opaque-ID joins and separate money proof.

No native import, execution, request constructor, second matcher or engine.
The canonical packet reader/controller remain the sole custody authority.
"""
from collections import defaultdict
from types import SimpleNamespace as NS

import numpy as np

from .n07_facts import facts
from .n07_getters import Labels, project, result as expected_result


def need(ok, invariant):
    if not ok:
        raise ValueError("N07 invariant: "+invariant)


def _rows(value, name, width):
    array = getattr(value, name)
    need(type(array) is np.ndarray and array.ndim == 1 and not array.flags.writeable
         and array.size % width == 0, name+" immutable flat width")
    return array.reshape(-1, width).tolist()


def _bind_ids(actual, f, retention):
    seed = Labels()
    projection = project(f, seed)
    reference = expected_result(f.case, variant=f.variant, retention=retention, bindings=seed.values)
    reverse = {(domain, value): label for (domain, label), value in seed.values.items()}
    bindings, occupied = {}, defaultdict(dict)

    def bind(domain, symbolic, value):
        need(type(value) is int and 0 < value < (1 << 64), domain+" positive u64 identity")
        label = reverse.get((domain, symbolic))
        need(label is not None, domain+" registered symbolic identity")
        key = (domain, label)
        need(key not in bindings or bindings[key] == value, domain+" consistent identity "+label)
        need(value not in occupied[domain] or occupied[domain][value] == label,
             domain+" unique identity "+label)
        bindings[key], occupied[domain][value] = value, label

    h = actual.observation_history.buffers
    identities = h["identities"].reshape(-1, 3).tolist()
    events = [identities[i] for i, kind in enumerate(h["kinds"]) if kind == 1]
    need(len(events) == len(f.events), "complete dispatch history cardinality")
    for source, event in zip(events, f.events, strict=True):
        if event.source is None:
            bind("event", seed("event", event.label), source[0])
    o = actual.native.order_execution
    if retention == "audit":
        rows = _rows(o, "report_ids", 6)
        need(len(rows) == len(projection.reports), "complete report cardinality")
        for row, report in zip(rows, projection.reports, strict=True):
            bind("report", seed("report", report.label), row[0])
        need(all(a[0] < b[0] for a, b in zip(rows, rows[1:])), "publisher report order")
        meta = _rows(actual.native, "posting_metadata", 7)
        operations = [row[0] for i, row in enumerate(meta) if i == 0 or meta[i-1][0] != row[0]]
        labels = [label for event in f.events for label, _ in event.operations]
        need(len(operations) == len(labels), "complete canonical journal operation cardinality")
        for operation, label in zip(operations, labels, strict=True):
            bind("operation", seed("operation", label), operation)
    order_ids = _rows(o, "order_ids", 6)
    need(len(order_ids) == len(projection.orders), "complete order cardinality")
    for row, (oid, order) in zip(order_ids, projection.orders.items(), strict=True):
        need(row[0] == oid, "order creation identity")
        bind("ordinal", order.ordinal, row[5])
    # One dispatch may fill several orders with the same ordinal. Distinct
    # dispatches retain their strict order; final/frontier copies still agree.
    by_time = defaultdict(list)
    for row, order in zip(order_ids, projection.orders.values(), strict=True):
        by_time[order.closed_at].append((order.ordinal, row[5]))
    for values in by_time.values():
        values = sorted(set(values), key=lambda row: row[0])
        need(all(a[1] < b[1] for a, b in zip(values, values[1:])), "same-clock terminal ordinal order")
    wanted_frontiers = reference.native.order_execution.report_frontiers
    actual_frontiers = o.report_frontiers
    if wanted_frontiers is None:
        need(actual_frontiers is None, "default does not request frontiers")
    else:
        need(type(actual_frontiers) in (list, tuple) and len(actual_frontiers) == len(wanted_frontiers),
             "complete frontier cardinality")
        for wanted, found in zip(wanted_frontiers, actual_frontiers, strict=True):
            if wanted.report_id is not None:
                bind("report", wanted.report_id, found.report_id)
            if wanted.committed_operation_id is not None:
                bind("operation", wanted.committed_operation_id, found.committed_operation_id)
            need(len(wanted.orders) == len(found.orders), "frontier order cardinality")
            for wo, ao in zip(wanted.orders, found.orders, strict=True):
                if wo[7] is not None:
                    bind("operation", wo[7], ao[7])
    bind("operation", reference.native.last_committed_operation, actual.native.last_committed_operation)
    return bindings


def _equal(actual, expected, path):
    if type(expected) is np.ndarray:
        need(type(actual) is np.ndarray and not actual.flags.writeable, path+" immutable ndarray")
        need(actual.dtype == expected.dtype and actual.shape == expected.shape, path+" dtype/shape")
        need(np.array_equal(actual, expected), path+" values")
    elif type(expected) is NS:
        need(type(actual) is NS, path+" canonical getter namespace")
        need(set(vars(actual)) == set(vars(expected)), path+" complete getter roster")
        for name, value in vars(expected).items():
            _equal(getattr(actual, name), value, path+"."+name)
    elif type(expected) is dict:
        need(type(actual) is dict and actual.keys() == expected.keys(), path+" complete keys")
        for name, value in expected.items():
            _equal(actual[name], value, path+"."+name)
    elif type(expected) in (tuple, list):
        need(type(actual) in (tuple, list) and len(actual) == len(expected), path+" cardinality")
        for i, (a, e) in enumerate(zip(actual, expected, strict=True)):
            _equal(a, e, f"{path}[{i}]")
    else:
        need(type(actual) is type(expected) and actual == expected, path+" value")


def audit(case, value, *, variant="literal", retention="audit", request=None):
    """Audit a decoded packet or direct canonical result without running it."""
    if hasattr(value, "manifest"):
        need(value.manifest.get("complete_output") is True, "complete saved packet prerequisite")
        value = value.result
    need(value.exception is None and not value.capture_errors, "complete saved result prerequisite")
    need(value.observation_history is not None and value.native.observation_history is not None,
         "mandatory requested observation history")
    f = facts(case, variant)
    if request is not None:
        r = request.financial
        task = r.order_bundle.algorithm_bundle.tasks[0]
        need((r.as_of, task.deadline_at, task.maximum_actions, task.template.demand_count,
              task.template.price_ticks, r.retention) == (100, 100, 16, 10, 100, retention),
             "frozen request clocks/actions/entry/retention")
        need(task.policy.stop_expires_at == (5 if case == "G02" else None), "frozen stop expiry")
        need((r.order_bundle.business_response_plan is None) == (variant == "default"), "request variant")
    bindings = _bind_ids(value, f, retention)
    expected = expected_result(case, variant=variant, retention=retention, bindings=bindings)
    _equal(value.native, expected.native, "native")
    _equal(value.observation_history, expected.observation_history, "observation_history")
    # Separate established account oracle: arithmetic and causal received
    # prefixes are checked from actual reports/postings, not fixture metadata.
    money = dict(status="AUDIT_POSTINGS_OMITTED_BY_DECLARED_RETENTION")
    if retention == "audit":
        from .oracle import audit_journal, received_prefixes
        frozen = NS(financial=NS(as_of=100, opening_balances=((0, 0, (2000, 0, 0, 0, 0, 0, 0)),
                                                            (0, 1, (0, 0, 0, 0, 0, 0, 0)))))
        journal = audit_journal(value.native, frozen)
        if variant != "default":
            received_prefixes(value.native.order_execution.report_frontiers, journal,
                              {0: (2000, 0, 0, 0, 0, 0, 0), 1: (0,)*7})
        money = {k: v for k, v in journal.items() if k not in ("operations", "operation_clocks", "fill_facts")}
    from .n07_bounds import counts, explanation_bounds
    a = value.native.order_execution.algorithms
    return dict(status="PASS_COMPLETE_AUTHORED_GETTER_TREE", case=case, variant=variant,
        retention=retention, counts=counts(case, variant), money=money,
        known_status=a.known_status[0], known_reason=a.reasons[0], actual_status=a.actual_status[0],
        expanded_report=explanation_bounds(case, variant),
        whole_packet_native_qualified=False, inherited_unmatched_fields=[],
        unqualified_gates=["native ownership/account", "public rendering/custody", "partial/error output bounds"],
        native_admission="HELD_EXPANDED_REPORT_CAP" if case == "G02" and variant != "default" else
                         "NOT_ESTABLISHED_BY_SYNTHETIC_AUDIT")
