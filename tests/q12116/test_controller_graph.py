"""Typed graph integrity/alias/resource tests; no financial owner construction."""
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import struct

import numpy as np
import pandas as pd
import pytest

from quantbt.core.controller_graph import encode_graph, decode_graph, MAX_BYTES
from quantbt.core.bar_controller_checkpoint import pack_controller_checkpoint, unpack_controller_checkpoint


class Kind(str, Enum):
    BUY = 'buy'


@dataclass(frozen=True)
class Command:
    identity: str
    quantity: float
    kind: Kind

    def __post_init__(self):
        if self.quantity <= 0: raise ValueError('positive quantity')


REGISTRY = dict(Command=Command, Kind=Kind)


def test_graph_keeps_shared_command_and_container_aliases_and_exact_float_bits():
    command = Command('pending', 1., Kind.BUY)
    mapping = {'entry':command}
    original = dict(sources={3:command}, orders=[command], scheduled={4:[command]}, alias=mapping,
        alias_again=mapping, signed_zero=-0., time=pd.Timestamp('2026-11-27',tz='Asia/Ho_Chi_Minh'))
    output = decode_graph(encode_graph(original, REGISTRY), REGISTRY)
    assert output['sources'][3] is output['orders'][0] is output['scheduled'][4][0]
    assert output['alias'] is output['alias_again']
    assert struct.pack('<d',output['signed_zero'])==struct.pack('<d',-0.)
    assert output['time']==original['time'] and str(output['time'].tz)==str(original['time'].tz)
    assert output['orders'][0].kind is Kind.BUY


@pytest.mark.parametrize('dtype', ['<f8','<i8','<u8','|b1','|u1'])
@pytest.mark.parametrize('writeable', [False,True])
def test_array_storage_type_shape_and_mutability_survive(dtype,writeable):
    a=np.array([[0,1],[1,0]],dtype=dtype)
    if not writeable:a.setflags(write=False)
    b=decode_graph(encode_graph([a,a],{}),{})
    assert b[0] is b[1] and b[0].dtype==a.dtype and np.array_equal(a,b[0])
    assert b[0].flags.writeable is writeable
    if not writeable:
        with pytest.raises(ValueError):b[0].setflags(write=True)


@pytest.mark.parametrize('value', [float('nan'),float('inf'),-float('inf'),np.array([float('nan')]),object(),lambda:None])
def test_unsupported_or_nonfinite_state_is_refused(value):
    with pytest.raises((ValueError,TypeError)):encode_graph(value,{})


def test_cycles_and_oversized_payload_cannot_be_exported():
    value=[];value.append(value)
    with pytest.raises(ValueError,match='cyclic'):encode_graph(value,{})
    with pytest.raises(ValueError,match='budget'):encode_graph(bytes(MAX_BYTES),{})


@pytest.mark.parametrize('corruption', ['forward-cycle','missing-ref','unused','duplicate-key','unregistered','extra-field','nan','array-size'])
def test_forged_graph_cannot_construct_unknown_or_inconsistent_objects(corruption):
    original=encode_graph(dict(command=Command('a',1.,Kind.BUY)),REGISTRY)
    data=json.loads(original)
    if corruption=='forward-cycle':data['objects'][0]=['list',[['ref',0]]]
    elif corruption=='missing-ref':data['root']=['ref',999]
    elif corruption=='unused':data['objects'].append(['list',[]])
    elif corruption=='duplicate-key':data['objects'][0][1].append(data['objects'][0][1][0])
    elif corruption=='unregistered':data['objects'][1][1]='os.system'
    elif corruption=='extra-field':data['objects'][1][2]['execute']='bad'
    elif corruption=='nan':data['objects'][1][2]['quantity']=['f64',struct.pack('<d',float('nan')).hex()]
    elif corruption=='array-size':data['objects'][0]=['array','<f8',[2**62],'',True]
    with pytest.raises((ValueError,TypeError,KeyError)):decode_graph(json.dumps(data).encode(),REGISTRY)


def test_record_validators_run_and_duplicate_json_keys_are_rejected():
    with pytest.raises(ValueError,match='duplicate JSON'):
        decode_graph(b'{"schema":1,"schema":2}',{})
    data=json.loads(encode_graph(Command('a',1.,Kind.BUY),REGISTRY))
    data['objects'][0][2]['quantity']=['f64',struct.pack('<d',-1.).hex()]
    with pytest.raises(ValueError,match='positive quantity'):decode_graph(json.dumps(data).encode(),REGISTRY)


@pytest.mark.parametrize('change', ['digest','component','truncated','trailing','magic','length','short-hash'])
def test_controller_envelope_never_accepts_changed_component_or_wrong_length(change):
    packet=pack_controller_checkpoint(b'QBTBS001 native',b'projection');expected=hashlib.sha256(packet).digest()
    assert unpack_controller_checkpoint(packet,expected)==(b'QBTBS001 native',b'projection')
    if change=='digest':expected=b'x'*32
    elif change=='short-hash':expected=expected[:-1]
    elif change=='component':packet=packet[:-1]+b'x'
    elif change=='truncated':packet=packet[:-1]
    elif change=='trailing':packet+=b'x'
    elif change=='magic':packet=b'QBTBC999'+packet[8:]
    elif change=='length':packet=packet[:8]+struct.pack('<Q',2**63)+packet[16:]
    if change not in ('digest','short-hash'):expected=hashlib.sha256(packet).digest()
    with pytest.raises(ValueError):unpack_controller_checkpoint(packet,expected)
