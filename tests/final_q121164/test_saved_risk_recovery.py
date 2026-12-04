"""Cold completion of a saved financial attempt; no account retry."""
from hashlib import sha256
import json

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import canonical_json
from tools.q121_runtime.final164 import control as c
from tools.q121_runtime.pilot164.packet import read_packet

import test_risk_carry_branches as branch


def test_saved_fee_only_provenance_and_remaining_accounting(monkeypatch):
    intent_path=c.LANE/"native-session-intents/017.json"
    intent=json.loads(intent_path.read_text())
    assert intent["binding"]["entry_sha256"] == "72855f7b31d62c82effbde037ec7ea0f76829126916ee13c8538fab657d86ab7"
    assert intent["binding"]["request_sha256"] == "cf81646349b223aede4783708038f1ce3101fa7ed14cd63a8793fd605d8bd3dd"
    result=read_packet(c.ROOT/intent["output"],store_root=c.LANE/"blobs",binding=intent["binding"])
    assert json.loads((c.ROOT/intent["output"]/"outcome.json").read_text())["status"] == "COMPLETED_PACKET_SAVED_BEFORE_ASSERTIONS"
    risk=result.native.risk_summary
    result.native.risk_summary=lambda:risk
    result.nav=result.native.nav
    calls=[]

    def cold_complete(endpoint,request):
        calls.append(sha256(canonical_json(request).encode()).hexdigest())
        assert calls == [intent["binding"]["request_sha256"]]
        return result

    def forbidden(*args,**kwargs):
        raise AssertionError("cold recovery must not execute any account")

    monkeypatch.setattr(QuantBTEndpoint,"simulate",forbidden)
    monkeypatch.setattr(branch,"_complete",cold_complete)
    branch.test_u07_successor_second_actual_fill_uses_only_available_fee_and_risk(
        "fee-only-fill",200,"22",2)
    assert calls == [intent["binding"]["request_sha256"]]
