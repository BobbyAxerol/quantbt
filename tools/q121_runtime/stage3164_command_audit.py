"""Join saved received decisions to actual native command facts, not fills."""
from .family164_oracle import _array,_require


def audit(native,pilot,evidence):
    columns={name:_array(native.order_execution,name,width,kind=kind) for name,width,kind in (
        ('command_ids',4,'iu'),('command_ids_valid',4,'b'),('command_keys',2,'iu'),
        ('command_keys_valid',2,'b'),('command_times',2,'i'),('command_times_valid',2,'b'),
        ('command_counts',2,'i'),('command_counts_valid',2,'b'),('command_codes',4,'iu'),
        ('command_codes_valid',4,'b'),('command_sides',1,'i'),('command_sides_valid',1,'b'),
        ('command_flags',2,'b'),('command_flags_valid',2,'b'))}
    ids=columns['command_ids'];n=len(ids)
    _require(n<=128 and all(len(v)==n for v in columns.values()),'bounded complete actual command columns required')
    by_id={int(row[0]):i for i,row in enumerate(ids)}
    _require(len(by_id)==n,'duplicate actual command ID')
    checked=set()
    for record in evidence['records']:
        for command in record['commands']:
            cid=command['command_id'];_require(cid in by_id and cid not in checked,'missing/duplicate received command')
            checked.add(cid);i=by_id[cid]
            _require(tuple(map(bool,columns['command_times_valid'][i]))==(True,False)
                and int(columns['command_times'][i,0])==record['received_at'],'native command requested clock differs')
            if command['action']=='cancel':
                _require(tuple(map(bool,columns['command_ids_valid'][i]))==(True,True,False,False)
                    and tuple(map(int,ids[i,:2]))==(cid,command['order_id'])
                    and tuple(map(bool,columns['command_codes_valid'][i]))==(True,False,False,False)
                    and int(columns['command_codes'][i,0])==1
                    and not columns['command_keys_valid'][i].any()
                    and not columns['command_counts_valid'][i].any()
                    and not columns['command_flags_valid'][i].any()
                    and not bool(columns['command_sides_valid'][i]),'cancel fields must remain masked, not inferred')
                continue
            _require(command['action']=='place','only registered place/cancel callbacks')
            _require(columns['command_ids_valid'][i].all() and columns['command_keys_valid'][i].all()
                and columns['command_codes_valid'][i].all() and columns['command_flags_valid'][i].all()
                and bool(columns['command_sides_valid'][i]),'masked actual place command')
            _require(tuple(map(int,ids[i]))==(cid,command['order_id'],command['task_id'],command['revision_id'])
                and tuple(map(int,columns['command_keys'][i]))==(command['account'],command['symbol'])
                and int(columns['command_sides'][i])==command['side'],'received/native place identity differs')
            codes=(0,{'lots':0,'quote_notional':1,'quote_fee_inclusive':2}[command['demand_unit']],
                {'market':0,'limit':1}[command['style']],{'gtc':0,'ioc':1}[command['tif']])
            _require(tuple(map(int,columns['command_codes'][i]))==codes
                and tuple(map(bool,columns['command_flags'][i]))==(command['reduce_only'],command['post_only']),
                'received/native place economics differs')
            _require(tuple(map(bool,columns['command_counts_valid'][i]))==(True,command['price_ticks'] is not None)
                and int(columns['command_counts'][i,0])==command['demand_count'],'received/native demand differs')
            if command['price_ticks'] is not None:
                _require(int(columns['command_counts'][i,1])==command['price_ticks'],'received/native price differs')
    remaining=by_id.keys()-checked
    if pilot.family=='calendar_spread':
        plan=pilot.request.order_bundle.package_bundle.plans[0];primary=plan.nodes[0].command
        _require(all(primary.command_id<=cid<=primary.command_id+plan.maximum_steps+plan.maximum_attempts+32
            for cid in remaining),'unregistered command outside native package/received callbacks')
    else:_require(not remaining,'unregistered shared-account command')
    return dict(status='RECONCILED_NATIVE_COMMANDS_WITH_RECEIVED_INTENTS',callback_commands_checked=len(checked),
        native_package_commands=len(remaining),limits=['Native submitted command facts, not proof of acceptance/fill'])
