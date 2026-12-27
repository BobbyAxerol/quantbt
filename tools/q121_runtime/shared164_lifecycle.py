"""Cold joins for this fixed shared pilot, not a general lifecycle simulator."""
from collections import defaultdict

from .family164_oracle import _array,_require
from .stage3164_shared_actual import reports
from .shared164_entry_reports import validate_entries
from .shared164_exit_reports import validate_exits


def source_order(pilot):
    """Necessary external-source clock condition, not a full scheduler oracle."""
    streams=defaultdict(list)
    for event in (*pilot.request.carry_bundle.events,*pilot.request.order_bundle.opportunities):
        streams[event.source_id].append((event.source_sequence,event.available_at,event.microstep,event.event_id))
    violations=[]
    for source,rows in sorted(streams.items()):
        ordered=sorted(rows)
        for previous,current in zip(ordered,ordered[1:]):
            if previous[0]==current[0] or previous[1:3]>current[1:3]:
                violations.append(dict(source_id=source,previous_sequence=previous[0],previous_event=previous[3],
                    previous_available_at=previous[1],next_sequence=current[0],next_event=current[3],
                    next_available_at=current[1]))
    return dict(status='INVALID_SOURCE_SEQUENCE_TIME_ORDER' if violations else 'PASS_NECESSARY_EXTERNAL_SOURCE_ORDER',
        violations=violations,events_checked=sum(map(len,streams.values())),
        limitation='External source monotonicity only; does not certify generated scheduler/callback behavior')


def audit(result,pilot):
    request=pilot.request;order=result.native.order_execution;profile=request.order_bundle.profile
    ids=_array(order,'report_ids',6,kind='iu');masks=_array(order,'report_ids_valid',6,kind='b')
    codes=_array(order,'report_codes',2,kind='iu');times=_array(order,'report_times',3,kind='i')
    code_masks=_array(order,'report_codes_valid',2,kind='b')
    _, fills = reports(result.native, request)
    report_ids, columns = validate_entries(order, request, fills)
    validate_exits(order, request, fills, report_ids, columns)
    cancel=[]
    for symbol in (0,1):
        command=301+symbol
        rows=[i for i,row in enumerate(ids) if masks[i,3] and int(row[3])==command
            and int(codes[i,0]) in (2,7)]
        _require(len(rows)==1,'one effective response per explicit cancel required')
        i=rows[0];effective=pilot.policy_setup.cancel_at+profile.cancel_latency_ns
        _require(masks[i,0] and masks[i,1] and code_masks[i,0] and int(ids[i,1])==(201+symbol)*256
            and int(codes[i,0]) in (2,7),'cancel response parent/identity/kind differs')
        _require(tuple(map(int,times[i]))==(effective,effective,effective+profile.feedback_latency_ns),
            'cancel effective/feedback clock differs')
        cancel.append(dict(command_id=command,order_id=int(ids[i,1]),report_id=int(ids[i,0]),
            kind=int(codes[i,0]),economic_at=effective,received_at=int(times[i,2])))
    b=result.observation_history.buffers;previous={};transitions=defaultdict(list);generated=0
    carry={e.event_id for e in request.carry_bundle.events}
    quotes={e.event_id:e for e in request.order_bundle.opportunities}
    setup=1<<56
    internal={setup:request.order_bundle.started_at,setup+(1<<52):request.order_bundle.started_at}
    internal.update({setup+i+1:at for i,at in enumerate(request.order_bundle.decision_times)})
    for i,kind in enumerate(b['kinds']):
        sampled,economic,available,received=map(int,b['clocks'][i])
        ident,source,sequence=map(int,b['identities'][i])
        if kind==1 and ident not in carry:
            if ident in quotes:
                quote=quotes[ident]
                _require((economic,available,received,source,sequence)==(quote.economic_at,
                    quote.available_at,quote.received_at,quote.source_id,quote.source_sequence),
                    'shared opportunity observation source/clock differs')
            else:
                _require((ident in internal or 1<<57<=ident<1<<58)
                    and source==(1<<63)|ident and sequence==0,
                    'generated shared event identity/source differs')
                if ident in internal:
                    _require((economic,available,received)==(internal[ident],)*3,
                        'setup/decision observation clock differs')
            _require(received==sampled,'generated shared observation receive/sample clock differs')
            generated+=1
        lo,hi=map(int,b['wallet_offsets'][i:i+2]);wallet={}
        for key,counts in zip(b['wallet_keys'][lo:hi],b['wallet_counts'][lo:hi],strict=True):
            wallet[tuple(map(int,key))]=int(counts[0])+int(counts[1])
        if previous:
            for symbol in (0,1):
                key=(0,symbol+1);delta=wallet.get(key,0)-previous.get(key,0)
                if delta:transitions[symbol,delta].append((i,sampled,economic,available,received))
        previous=wallet
    joined=[];used=set()
    for fill in fills:
        symbol=fill.task%100-1;delta=fill.fill.lots*(10000 if symbol==0 else 100)*(1 if fill.task<400 else -1)
        rows=[row for row in transitions[symbol,delta] if row[1]==fill.available and row[2]<=fill.economic
            and row[3]<=fill.available and row[4]==row[1] and row[0] not in used]
        _require(len(rows)==1,'actual fill must join one generated physical base-count transition')
        _require(fill.received==fill.available+profile.feedback_latency_ns,'fill feedback latency differs')
        used.add(rows[0][0]);joined.append(dict(task=fill.task,lots=fill.fill.lots,history_index=rows[0][0],
            physical_at=rows[0][1],report_received_at=fill.received))
    return dict(status='RECONCILED_SHARED_CANCEL_AND_PHYSICAL_FILL_CLOCKS',
        cancel_responses=cancel,fill_observations=joined,generated_observations=generated,
        limits=['Fixed ordinary opportunity/spot profile only; not a generic exchange queue model',
            'Exchange physical observations may precede client fill receipt'])
