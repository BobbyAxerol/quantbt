"""Submitted command facts join; no engine, matching or financial execution."""
from dataclasses import asdict
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.order_execution import OrderExecutionCommand
from tools.q121_runtime.stage3164_policies import place
from tools.q121_runtime.stage3164_command_audit import audit


def witness():
    commands=[asdict(place(201,0,1,200_000_000_000,unit='quote_fee_inclusive',price=400000)),
        asdict(OrderExecutionCommand(command_id=301,order_id=201*256,action='cancel'))]
    order=NS(command_ids=np.array([[51456,51456,201,1],[301,51456,0,0]],dtype=np.uint64),
        command_ids_valid=np.array([[1,1,1,1],[1,1,0,0]],dtype=bool),
        command_keys=np.array([[0,0],[0,0]],dtype=np.uint32),command_keys_valid=np.array([[1,1],[0,0]],dtype=bool),
        command_times=np.array([[10,0],[10,0]],dtype=np.int64),command_times_valid=np.array([[1,0],[1,0]],dtype=bool),
        command_counts=np.array([[200_000_000_000,400000],[0,0]],dtype=np.int64),
        command_counts_valid=np.array([[1,1],[0,0]],dtype=bool),command_codes=np.array([[0,2,1,0],[1,0,0,0]],dtype=np.uint8),
        command_codes_valid=np.array([[1,1,1,1],[1,0,0,0]],dtype=bool),command_sides=np.array([1,0],dtype=np.int8),
        command_sides_valid=np.array([1,0],dtype=bool),command_flags=np.zeros((2,2),dtype=bool),
        command_flags_valid=np.array([[1,1],[0,0]],dtype=bool))
    return NS(order_execution=order),NS(family='portfolio'),dict(records=[dict(received_at=10,commands=commands)])


def test_actual_submitted_place_and_masked_cancel_match_received_facts():
    native,pilot,evidence=witness()
    assert audit(native,pilot,evidence)['callback_commands_checked']==2


@pytest.mark.parametrize('field,index,value',[('command_counts',(0,0),199999999999),
    ('command_ids',(0,2),202),('command_times',(0,0),9),('command_codes',(0,1),1),
    ('command_flags',(0,0),True),('command_keys_valid',(1,0),True),
    ('command_sides_valid',1,True),('command_codes_valid',(1,1),True)])
def test_requested_times_terms_and_masked_cancel_never_inferred_or_changed(field,index,value):
    native,pilot,evidence=witness();getattr(native.order_execution,field)[index]=value
    with pytest.raises(AssertionError):audit(native,pilot,evidence)


def test_recorded_command_must_exist_in_native_submitted_facts():
    native,pilot,evidence=witness();evidence['records'][0]['commands'][0]['command_id']=12
    with pytest.raises(AssertionError):audit(native,pilot,evidence)
