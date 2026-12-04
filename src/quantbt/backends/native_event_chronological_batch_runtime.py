"""Existing static adapter transport; all financial stepping stays in Rust."""
from time import perf_counter_ns
import numpy as np

from ._native_event_rust import compile_rust_full_reactive_batch
from .native_event_chronology_batch import decode_chronological_batch_v1


def process_static_batch(owner, first, end):
    if (owner.chronology is None or owner._chronology_projection is None
            or owner.closed or owner.poisoned or first != owner.processed_bar + 1
            or not first < end <= len(owner.idx) or end - first > 16):
        raise ValueError("chronological static batch requires the next 1..16 prepared bars on a ready owner")
    if (owner.emit_context_fills or owner.emit_context_events or owner.emit_context_active_orders
            or owner.emit_context_positions or owner.emit_context_margin):
        raise ValueError("static batching cannot expose future account state to a callback context")
    if not owner._batch_chronology_capable:
        raise NotImplementedError("installed wheel lacks native_event_chronological_batch_v1")
    started = perf_counter_ns()
    groups=[];ptr=[0]
    for bar in range(first,end):
        if owner._scheduled_primitive.get(bar):
            raise NotImplementedError("chronological static batch requires the qualified object-tape identity")
        commands=owner._quantize_r2_commands(bar,owner.scheduled.pop(bar,()))
        owner._require_r2_for_commands(commands)
        groups.append(commands);ptr.append(ptr[-1]+len(commands))
    commands=tuple(command for group in groups for command in group)
    codes,values,expiry=compile_rust_full_reactive_batch(commands,symbols=owner.symbols,
        intern_id=owner._intern_id,idx=owner.idx,buffer=owner._full_command_buffer)
    projection=owner._chronology_projection
    projection.prepare(commands,codes,values,expiry)
    pointers=np.asarray(ptr,dtype=np.int64)
    owner._chronology_last_batch_input=(first,pointers,codes,values,expiry)
    counters=owner.execution_counters
    counters["native_batch_invocations"]=counters.get("native_batch_invocations",0)+1
    counters["pyo3_calls"]+=1
    try:
        scope=getattr(projection,"cancel_scope",None)
        options={};scope_nbytes=0
        if scope is not None:
            from .native_chronological_cancel_scope import scope_kwargs,scope_bytes
            options=scope_kwargs(scope,owner._module);scope_nbytes=scope_bytes(scope)
        payload=owner._core.advance_chronological_v1(first,pointers,codes,values,expiry,
            **options)
        owner._chronology_last_batch=payload
        counters["gil_reacquisitions"]+=1
        counters["native_batches_completed"]=counters.get("native_batches_completed",0)+1
        batch=decode_chronological_batch_v1(payload,first_bar=first,
            command_counts=tuple(len(group) for group in groups),profile=owner.chronology,
            idx=owner.idx,n_symbols=len(owner.symbols),semantic_event_begin=projection.native_cursor)
        projection.defer_compaction=True
        for bar,group,row in zip(range(first,end),groups,batch.steps):
            projection.commands=tuple(group)
            owner._chronology_last_payload=(payload['steps'][bar-first]['step'],
                payload['steps'][bar-first]['orders'],payload['steps'][bar-first]['journal'])
            projection._consume_decoded(bar,row.step,row.orders,row.journal)
            owner.processed_bar=bar
            owner.release_bar_payload(bar)
            counters["bars_processed"]+=1
            counters["bars_with_commands"]+=int(bool(group))
        projection.defer_compaction=False
        projection._compact()
        counters["commands_compiled"]+=len(commands)
        counters["command_buffer_growths"]=owner._full_command_buffer.growth_count
        byte_count=int(pointers.nbytes+codes.nbytes+values.nbytes+expiry.nbytes+scope_nbytes)
        counters["bytes_copied_to_rust"]+=byte_count
        counters["command_bytes_copied"]=counters["bytes_copied_to_rust"]
        counters["native_batch_tuple_cells"]=counters.get("native_batch_tuple_cells",0)+batch.tuple_cells
        counters["native_step_ns"]=counters.get("native_step_ns",0)+perf_counter_ns()-started
    except BaseException as error:
        owner.poisoned=True
        retained=getattr(error,"quantbt_chronology_batch_snapshot",None)
        if retained is not None:owner._chronology_last_batch=retained
        error.quantbt_partial_owner=owner
        raise
