"""Lossless derivative/shared-wallet sentinels; explicitly not financial outputs."""
from hashlib import sha256

import numpy as np

from quantbt.backends.financial_observations import FinancialObservationHistory
from . import campaign164_packet as packet,campaign164_store as store,spot164_packet_gate as shared


def hand_result(calendar):
    result=shared.hand_result(3)
    native=result.native
    if calendar:
        keys=np.array([[0,0],[0,1]],dtype=np.uint32)
        native.position_keys=keys.ravel()
        native.position_lots=np.array([7,-3],dtype=np.int64)
        native.position_basis=np.array([2504.25,2522.5])
        native.position_realized_counts=np.array([2**53+17,-(2**53+19)],dtype=np.int64)
        buffers=dict(result.observation_history.buffers)
        buffers.update(position_offsets=np.array([0,2,4],dtype=np.int64),position_keys=np.tile(keys,(2,1)),
            position_lots=np.array([7,-3,7,-3],dtype=np.int64),position_basis=np.tile(native.position_basis,2),
            position_value=np.array([1.25,-2.5,3.25,-4.5]),position_valid=np.array([True,True,True,False]))
        result.observation_history=FinancialObservationHistory(buffers=buffers,header=dict(result.observation_history.header))
    return result


def qualify_packets(root):
    root=store.absolute(root)
    store.require(not root.exists(),'fresh Stage3 hand packet root required')
    root.mkdir(parents=True,exist_ok=False)
    refs=[]
    for calendar,family in ((True,'calendar_spread'),(False,'portfolio')):
        original=hand_result(calendar)
        entry=dict(key='stage3-hand-'+family,family=family,request=' {"hand_only":true,"amount":1.00}\n')
        policy=dict(schema='stage3164.hand.v1',family=family,financial_execution=False)
        out=root/family
        packet.write_packet(out,original,store_dir=root/'blobs',entry=entry,policy=policy,max_store_bytes=256*1024)
        restored=packet.read_packet(out)
        arrays=shared.compare_packet(original,restored)
        store.require(packet.read_entry(out)==entry and packet.read_policy(out)==policy,'hand metadata changed')
        manifest,payloads=store.read_bundle(out)
        store.require(payloads['request']==entry['request'].encode(),'lexical request changed')
        refs.append(dict(family=family,packet_dir=str(out),manifest_sha256=sha256((out/store.MANIFEST).read_bytes()).hexdigest(),
            blobs=manifest['blobs'],arrays=arrays,position_lots=restored.native.position_lots.tolist(),
            status='PASS_HAND_TRANSPORT_NOT_ACCOUNTING'))
    return dict(status='PASS_STAGE3_HAND_PACKETS_ONLY',packet_refs=refs,native_sessions=0,
        limitations=['Literal sentinel fixtures are not actual native packets or accounting certificates',
            'Calendar sentinel intentionally uses three currencies to stress transport, not the real one-currency request'])
