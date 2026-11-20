"""Outer Python report attribution to existing reactive physical sources."""


def join_outer_reports(plan, reactive, metric):
    tasks = {task.id: task for task in plan.logical_tasks}
    spans = {span.id: span for span in plan.source_spans}
    physical = {}
    for row in reactive.records:
        for task in row.task_ids:
            physical.setdefault(task, []).append(row)
    joined, unbound, unresolved, parents = [], [], [], {}

    def need(condition, reason):
        if not condition:
            raise ValueError("reactive outer report join: " + reason)

    for record in metric.records:
        context = dict(record.context)
        ids, span = context.get("task_ids"), context.get("source_span_id")
        need(set(context) == {"source_span_id", "task_ids"} and type(ids) is tuple
             and len(set(ids)) == len(ids) and all(type(i) is int and i in tasks for i in ids)
             and (span is None or type(span) is int and span in spans),
             "foreign/missing outer report source context")
        ancestry = set()
        current = span
        while current is not None:
            need(current in spans and current not in ancestry, "foreign/cyclic report source ancestry")
            ancestry.add(current)
            current = spans[current].parent_id
        rows, requests, status = [], [], "UNATTRIBUTED_NO_TASK"
        for task_id in ids:
            task = tasks[task_id]
            origin = task if task.disposition == "PHYSICAL" else tasks.get(task.source_task_id)
            need(origin is not None and origin.disposition == "PHYSICAL"
                 and (task is origin or origin.id < task.id and origin.outcome == "COMPLETE"
                      and task.outcome == "REUSED"), "unresolved original report task")
            if task is not origin:
                if task.disposition == "CACHE_HIT":
                    from .reactive_work_ledger import _cache_relation

                    need(_cache_relation(task, origin), "report cache execution identity differs")
                else:
                    need(task.disposition == "ALIAS" and task.execution_attempt_id is None
                         and task.execution_key in (None, origin.execution_key)
                         and task.reused_from_execution_attempt_id in (None, origin.execution_attempt_id),
                         "report alias execution identity differs")
            source = physical.get(origin.id, ())
            need(len(source) <= 1, "ambiguous original report physical invocation")
            if source:
                row = source[0]
                need(origin.generations_bound and row.source_span_id in origin.generation_ids,
                     "report task does not own the physical strategy generation")
                need(span is None or row.source_span_id in ancestry,
                     "report source belongs to a different strategy generation")
                slot = row.task_ids.index(origin.id)
                request = row.binding.request_fingerprints[slot]
                shared = set(ids) == set(row.task_ids)
                need(record.binding is None or record.binding == request
                     or shared and record.binding == row.binding.batch_fingerprint,
                     "report request belongs to a different physical invocation")
                rows.append(row)
                requests.append(request)
        unique = {row.invocation: row for row in rows}
        if ids:
            status = "BOUND_PHYSICAL_TASK" if len(ids) == 1 else "BOUND_SHARED_TASK_POPULATION"
            if len(rows) != len(ids) or any(not row.closed or row.capture_status != "CAPTURED"
                    or row.capture_errors or row.native_work is None for row in rows):
                status = "UNRESOLVED_PHYSICAL_CUSTODY"
        else:
            unbound.append(record.id)
            need(record.binding is None, "unbound outer report cannot claim a request")
        if record.parent_id is not None:
            parent = parents[record.parent_id]
            need(parent[0] == ids and (parent[1] is None or span is None or parent[1] in ancestry)
                 and (parent[2] is None or record.binding is None or parent[2] == record.binding),
                 "report child belongs to a different source/task/request")
        parents[record.id] = ids, span, record.binding
        if status.startswith("UN"):
            unresolved.append(record.id)
        joined.append(dict(record_id=record.id, task_ids=list(ids), source_span_id=span,
            physical_invocations=list(unique), request_fingerprints=list(dict.fromkeys(requests)),
            attribution=status, outcome=record.outcome))
    terminal = (metric.capture_closed and metric.capture_error_type is None
                and all(record.outcome != "PARTIAL" for record in metric.records))
    return dict(schema="quantbt.actual_work.reactive_report_join.v1", records=joined,
        report_dispatches_without_financial_task=unbound, unresolved_record_ids=unresolved,
        attribution_complete=terminal and not unresolved,
        meaning="ORIGINAL_REPORT_DISPATCHES_NOT_ACCOUNTS_SCORED_BARS_OR_UNIQUE_SAMPLES",
        whole_study_qualified=False)
