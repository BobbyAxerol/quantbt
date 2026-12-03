"""Cold original packet proves joins and deliberate corruption, no new account."""
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory
from tools.q121_runtime.stage3164_native_inputs import sources_and_pilot
from tools.q121_runtime.stage3164_native_packet import read_packet
from tools.q121_runtime.shared164_guard import original
from tools.q121_runtime.shared164_lifecycle import audit


def witness():
    result=read_packet(original.LANE/'portfolio-base-family')
    _,pilot,_=sources_and_pilot('portfolio','base')
    return result,pilot


def test_original_packet_lifecycle_keeps_physical_before_client_receipt():
    result,pilot=witness();answer=audit(result,pilot)
    assert len(answer['cancel_responses'])==2
    assert len(answer['fill_observations'])==2
    assert all(row['physical_at']<row['report_received_at'] for row in answer['fill_observations'])


@pytest.mark.parametrize('scenario,status',[('base','PASS_NECESSARY_EXTERNAL_SOURCE_ORDER'),
    ('adverse','INVALID_SOURCE_SEQUENCE_TIME_ORDER')])
def test_registered_source_order_contradiction_is_preserved_not_silently_repaired(scenario,status):
    from tools.q121_runtime.shared164_lifecycle import source_order
    from tools.q121_runtime.stage3164_shared import make_shared
    from tests.tools.test_spot164_facts import market

    pilot = make_shared(market(), scenario)
    answer = source_order(pilot)
    assert answer['status']==status
    if scenario=='adverse':
        assert answer['violations']==[dict(source_id=2,previous_sequence=30001,previous_event=30001,
            previous_available_at=pilot.policy_setup.cancel_at+3_000_000,next_sequence=40001,next_event=40001,
            next_available_at=pilot.policy_setup.cancel_at+500_000)]


@pytest.mark.parametrize('fault',['cancel-parent','cancel-command','cancel-clock','fill-feedback','source','receive'])
def test_cancel_fill_and_generated_source_clocks_are_not_just_inequalities(fault):
    import numpy as np
    result,pilot=witness();order=result.native.order_execution
    cancel=int(np.flatnonzero(order.report_ids.reshape(-1,6)[:,3]==301)[0])
    if fault=='cancel-parent':order.report_ids.reshape(-1,6)[cancel,1]+=1
    elif fault=='cancel-command':order.report_ids.reshape(-1,6)[cancel,3]=999
    elif fault=='cancel-clock':order.report_times.reshape(-1,3)[cancel]+=1
    elif fault=='fill-feedback':
        index=int(np.flatnonzero(order.report_codes.reshape(-1,2)[:,0]==3)[0])
        order.report_times.reshape(-1,3)[index,2]+=1
    else:
        history=result.observation_history;buffers={n:a.copy() for n,a in history.buffers.items()}
        index=12
        if fault=='source':buffers['identities'][index,1]+=1
        else:buffers['clocks'][index,3]+=1
        result.observation_history=FinancialObservationHistory(buffers=buffers,header=dict(history.header))
    with pytest.raises((AssertionError,ValueError)):audit(result,pilot)
