"""Current native order obligations, separate from completed quantity ratios."""
import hashlib
import numpy as np
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeInvalid,OutcomeUnavailable


def order_obligations(result,account,*,all_accounts=None,package_plan=None,pages=None):
    if package_plan is not None and (type(result.metadata.get('order_schema')) is not int
            or result.metadata['order_schema'] != 1):
        raise OutcomeUnavailable('native package action requires exact retained order schema V1')
    if result.metadata.get('order_schema') is None: return [],None
    orders=getattr(result.native,'order_execution',None)
    if orders is None or orders.schema_version!=1:
        raise OutcomeUnavailable('current native order state is not retained')
    if orders.algorithms is not None or (orders.packages is not None and package_plan is None):
        raise OutcomeUnavailable('algorithm/package action membership requires its own explicit lifecycle plan')
    schema={name:(dtype,width,tuple(columns)) for name,dtype,width,columns in orders.array_schema}
    facts={}
    for name in ('order_ids','order_ids_valid','order_keys','order_quantities','order_quantities_valid',
                 'order_codes','order_codes_valid','reserve_counts'):
        dtype,width,columns=schema[name]
        value=getattr(orders,name)
        if (type(value) is not np.ndarray or value.dtype!=np.dtype(dtype) or value.ndim!=1
                or len(value)%width or value.flags.writeable):
            raise OutcomeInvalid('exact readonly native order obligation arrays required')
        facts[name]=value.reshape(-1,width).tolist()
    if any(len(facts[name])!=orders.order_count for name in facts if name!='reserve_counts'):
        raise OutcomeInvalid('complete final native order population required')
    enums={name:dict(values) for name,values in orders.enum_schema}
    selected = (account,) if type(account) is int else account
    known = set(selected if all_accounts is None else all_accounts)
    pending=[]
    for i in range(orders.order_count):
        rows={name:dict(zip(schema[name][2],facts[name][i],strict=True)) for name in facts if name!='reserve_counts'}
        q,c=rows['order_quantities'],rows['order_codes']
        if not rows['order_ids_valid']['order_id'] or any(value<0 for value in q.values()):
            raise OutcomeInvalid('exact native order identity/nonnegative quantities required')
        if rows['order_keys']['account'] not in known or not all(rows['order_quantities_valid'].values()):
            raise OutcomeInvalid('order owner or exact quantity authority missing')
        if not rows['order_codes_valid']['lifecycle'] or not rows['order_codes_valid']['pending_action']:
            raise OutcomeInvalid('order lifecycle/pending authority missing')
        lifecycle=enums['lifecycle'].get(c['lifecycle'])
        action=enums['pending_action'].get(c['pending_action'])
        if lifecycle is None or action is None: raise OutcomeInvalid('unknown native lifecycle enum')
        if rows['order_keys']['account'] not in selected:
            continue
        if q['working'] or q['pending_submission'] or lifecycle!='Terminal' or action!='None':
            pending.append('order:'+str(rows['order_ids']['order_id']))
    if any(v[0] for v in facts['reserve_counts']): pending.append('orders:reserved-resources')
    if orders.callback_failed: raise OutcomeUnavailable('failed callback cannot certify complete action membership')
    package_identity=None
    if package_plan is not None:
        from .financial_package_actions import package_obligations
        package_pending,package_identity=package_obligations(result,package_plan,pages,facts,schema)
        pending.extend(p for a in selected for p in package_pending[a])
    identity=[schema,enums,facts]
    if package_identity is not None:identity.append(package_identity)
    return pending,hashlib.sha256(_encode(identity)).hexdigest()
