"""Current native order obligations, separate from completed quantity ratios."""
import hashlib

import numpy as np

from .financial_outcome_pages import _encode
from .outcome_source import OutcomeInvalid, OutcomeUnavailable

_ORDER_FACTS = (
    'order_ids', 'order_ids_valid', 'order_keys', 'order_quantities',
    'order_quantities_valid', 'order_codes', 'order_codes_valid',
)
_RESERVE_LAYOUT = {
    'reserve_ids': ('uint64', 2, ('order_id', 'reservation_id')),
    'reserve_ids_valid': ('bool', 2, ('order_id', 'reservation_id')),
    'reserve_currencies': ('uint32', 1, ('currency',)),
    'reserve_counts': ('int64', 1, ('count',)),
}


def _array_rows(orders, schema, name):
    if name not in schema:
        raise OutcomeInvalid('native order obligation layout missing: ' + name)
    dtype, width, columns = schema[name]
    value = getattr(orders, name, None)
    if (type(width) is not int or width <= 0 or len(columns) != width
            or type(value) is not np.ndarray or value.dtype != np.dtype(dtype)
            or value.ndim != 1 or len(value) % width or value.flags.writeable):
        raise OutcomeInvalid('exact readonly native order obligation arrays required')
    return value.reshape(-1, width).tolist()


def _reserve_obligations(orders, schema, count_rows, order_owners):
    if any(schema.get(name) != expected for name, expected in _RESERVE_LAYOUT.items()):
        raise OutcomeInvalid('exact native order resource layout required')
    columns = {name: _array_rows(orders, schema, name) for name in _RESERVE_LAYOUT
               if name != 'reserve_counts'}
    if any(len(rows) != len(count_rows) for rows in columns.values()):
        raise OutcomeInvalid('complete native order resource rows required')
    reserved_orders = {}
    seen = set()
    for ids, valid, currency, count in zip(columns['reserve_ids'], columns['reserve_ids_valid'],
                                          columns['reserve_currencies'], count_rows, strict=True):
        order_id, reservation_id = ids
        order = order_owners.get(order_id)
        key = (order_id, currency[0])
        if (not all(valid) or order is None or order[1] != reservation_id
                or currency[0] >= 1 << 16 or count[0] <= 0 or key in seen):
            raise OutcomeInvalid('native order resource owner, identity or count is invalid')
        seen.add(key)
        reserved_orders[key] = (reservation_id, count[0])
    return reserved_orders, columns


def order_obligations(result, account, *, all_accounts=None, package_plan=None, pages=None):
    order_schema = result.metadata.get('order_schema')
    orders = getattr(result.native, 'order_execution', None)
    if package_plan is not None and (type(order_schema) is not int or order_schema != 1):
        raise OutcomeUnavailable('native package action requires exact retained order schema V1')
    if order_schema is None and orders is None:
        return [], None
    if type(order_schema) is not int or order_schema != 1 or orders is None or orders.schema_version != 1:
        raise OutcomeUnavailable('current native order state is not retained')
    if orders.algorithms is not None or (orders.packages is not None and package_plan is None):
        raise OutcomeUnavailable('algorithm/package action membership requires its own explicit lifecycle plan')
    schema = {name: (dtype, width, tuple(columns)) for name, dtype, width, columns in orders.array_schema}
    facts = {name: _array_rows(orders, schema, name) for name in (*_ORDER_FACTS, 'reserve_counts')}
    if any(len(facts[name]) != orders.order_count for name in _ORDER_FACTS):
        raise OutcomeInvalid('complete final native order population required')
    enums = {name: dict(values) for name, values in orders.enum_schema}
    selected = (account,) if type(account) is int else account
    known = set(selected if all_accounts is None else all_accounts)
    working = []
    owners = {}
    for i in range(orders.order_count):
        rows = {name: dict(zip(schema[name][2], facts[name][i], strict=True)) for name in _ORDER_FACTS}
        ids, valid_ids = rows['order_ids'], rows['order_ids_valid']
        order_id = ids['order_id']
        q, c = rows['order_quantities'], rows['order_codes']
        if not valid_ids['order_id'] or order_id in owners or any(value < 0 for value in q.values()):
            raise OutcomeInvalid('exact native order identity/nonnegative quantities required')
        physical = rows['order_keys']['account']
        if physical not in known or not all(rows['order_quantities_valid'].values()):
            raise OutcomeInvalid('order owner or exact quantity authority missing')
        valid_codes = rows['order_codes_valid']
        if not valid_codes['lifecycle'] or not valid_codes['pending_action']:
            raise OutcomeInvalid('order lifecycle/pending authority missing')
        lifecycle = enums['lifecycle'].get(c['lifecycle'])
        action = enums['pending_action'].get(c['pending_action'])
        if lifecycle is None or action is None:
            raise OutcomeInvalid('unknown native lifecycle enum')
        owners[order_id] = (physical, ids.get('reservation_id') if valid_ids.get('reservation_id') else None)
        if q['working'] or q['pending_submission'] or lifecycle != 'Terminal' or action != 'None':
            working.append(order_id)
    reserves, reserve_facts = _reserve_obligations(orders, schema, facts['reserve_counts'], owners)
    pending = ['order:' + str(order) for order in working if owners[order][0] in selected]
    if any(owners[order][0] in selected for order, _ in reserves):
        pending.append('orders:reserved-resources')
    if orders.callback_failed:
        raise OutcomeUnavailable('failed callback cannot certify complete action membership')
    identity = [schema, enums, facts]
    if package_plan is not None:
        from .financial_action_plan import FinancialActionPlanV4, FinancialActionPlanV5
        from .financial_package_actions import package_obligations
        package_pending, package_identity, members, received = package_obligations(
            result, package_plan, pages, facts, schema)
        identity.append(package_identity)
        if type(package_plan) in (FinancialActionPlanV4, FinancialActionPlanV5):
            for order in working:
                package_pending[members[order][0]].append('order:' + str(order))
            for order in {order for order, _ in reserves}:
                package_pending[members[order][0]].append('order-reservation:' + str(order))
            identity.append(('order_reserve_owner_v1', reserve_facts))
            return package_pending, hashlib.sha256(_encode(identity)).hexdigest(), members, received, reserves
        pending.extend(p for scope in package_plan.actions if scope.accounts[0] in selected
                       for p in package_pending[scope.package_id])
    if facts['reserve_counts']:
        identity.append(('order_reserve_owner_v1', reserve_facts))
    return pending, hashlib.sha256(_encode(identity)).hexdigest()
