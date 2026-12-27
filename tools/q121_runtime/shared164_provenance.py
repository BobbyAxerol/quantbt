"""Strict latest-command lineage for the registered shared cancel-race witness."""
from .family164_oracle import _array, _require


def submitted_pair(order, request, *, task, order_id, command_id, revision, account, symbol, side):
    """Bind an entry and its explicit cancel even when neither generated a fill."""
    schema = (
        ('command_ids', 4, 'iu'), ('command_ids_valid', 4, 'b'),
        ('command_keys', 2, 'iu'), ('command_keys_valid', 2, 'b'),
        ('command_times', 2, 'i'), ('command_times_valid', 2, 'b'),
        ('command_codes', 4, 'iu'), ('command_codes_valid', 4, 'b'),
        ('command_counts_valid', 2, 'b'), ('command_flags_valid', 2, 'b'),
        ('command_sides', 1, 'i'), ('command_sides_valid', 1, 'b'))
    _require(all(hasattr(order, name) for name, _, _ in schema),
             'missing pending-cancel submitted command facts')
    columns = {name: _array(order, name, width, kind=kind) for name, width, kind in schema}
    ids = columns['command_ids']
    _require(0 < len(ids) <= 128 and all(len(v) == len(ids) for v in columns.values()),
             'bounded complete pending-cancel command facts required')
    _require(columns['command_ids_valid'][:, 0].all(), 'masked submitted command ID')
    by_id = {int(row[0]): i for i, row in enumerate(ids)}
    _require(len(by_id) == len(ids), 'duplicate submitted command ID')
    _require(task in (201, 202) and (order_id, revision, account, symbol, side)
             == (task * 256, 1, 0, task - 201, 1)
             and command_id == task + 100 and command_id in by_id and order_id in by_id,
             'pending-cancel fill parent/task/side differs')
    place, cancel = by_id[order_id], by_id[command_id]
    _require(columns['command_ids_valid'][place].all()
             and tuple(map(int, ids[place])) == (order_id, order_id, task, revision)
             and columns['command_keys_valid'][place].all()
             and tuple(map(int, columns['command_keys'][place])) == (account, symbol)
             and columns['command_codes_valid'][place].all()
             and int(columns['command_codes'][place, 0]) == 0
             and bool(columns['command_sides_valid'][place])
             and int(columns['command_sides'][place]) == side,
             'pending-cancel original place provenance differs')
    _require(tuple(map(bool, columns['command_ids_valid'][cancel])) == (True, True, False, False)
             and tuple(map(int, ids[cancel, :2])) == (command_id, order_id)
             and tuple(map(bool, columns['command_codes_valid'][cancel])) == (True, False, False, False)
             and int(columns['command_codes'][cancel, 0]) == 1
             and not columns['command_keys_valid'][cancel].any()
             and not columns['command_counts_valid'][cancel].any()
             and not columns['command_flags_valid'][cancel].any()
             and not bool(columns['command_sides_valid'][cancel]),
             'pending-cancel submitted action/parent/masks differ')
    _, entry, requested, _, _ = request.order_bundle.decision_times
    profile = request.order_bundle.profile
    _require(all(tuple(map(bool, columns['command_times_valid'][i])) == (True, False)
                 for i in (place, cancel))
             and int(columns['command_times'][place, 0]) == entry
             and int(columns['command_times'][cancel, 0]) == requested,
             'pending-cancel request clock differs')
    return place, requested


def pending_cancel(order, request, *, task, order_id, command_id, revision,
                   account, symbol, side, economic, available, received):
    """Validate submitted facts; a pending cancel does not itself cause a fill."""
    _, requested = submitted_pair(order, request, task=task, order_id=order_id,
        command_id=command_id, revision=revision, account=account, symbol=symbol, side=side)
    profile = request.order_bundle.profile
    effective = requested + profile.cancel_latency_ns
    _require(requested < economic <= available < effective
             and received == available + profile.feedback_latency_ns,
             'fill is outside the strict pending-cancel/feedback window')
    return dict(command_id=command_id, order_id=order_id, task_id=task,
                requested_at=requested, effective_at=effective, economic_at=economic,
                available_at=available, received_at=received)
