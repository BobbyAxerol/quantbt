"""Independent arithmetic and cold transport, not actual-output qualification."""
import numpy as np

from tools.q121_runtime.stage3164_goldens import qualify
from tools.q121_runtime.stage3164_packet import qualify_packets,hand_result
from tools.q121_runtime import campaign164_packet as packet


def test_literal_calendar_and_shared_oracles():
    result=qualify()
    assert result['calendar']['net_pnl_count']==2038
    assert result['shared']['weekly_interest_count']==48
    assert result['native_sessions']==0


def test_derivative_hand_packet_roundtrip_preserves_signed_lots_and_large_counts(tmp_path):
    result=qualify_packets(tmp_path/'packets')
    assert len(result['packet_refs'])==2
    assert result['packet_refs'][0]['position_lots']==[7,-3]
    restored=packet.read_packet(tmp_path/'packets'/'calendar_spread')
    assert restored.native.position_realized_counts.tolist()==[2**53+17,-(2**53+19)]
    assert restored.observation_history.buffers['position_valid'].tolist()==[True,True,True,False]
    for array in restored.observation_history.buffers.values():assert not array.flags.writeable


def test_hand_result_is_fresh_owned_state():
    a,b=hand_result(True),hand_result(True)
    a.native.position_lots[0]=0
    assert b.native.position_lots.tolist()==[7,-3]
    assert np.array_equal(a.observation_history.buffers['position_lots'],b.observation_history.buffers['position_lots'])
