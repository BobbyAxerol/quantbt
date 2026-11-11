"""Recover remaining U02 monetary assertions from three committed packets."""
from decimal import Decimal
from hashlib import sha256
import json

from quantbt.contracts._shared import canonical_json
from quantbt.backends.financial_observations import FinancialObservationHistory
from quantbt import QuantBTEndpoint
from tools.q121_runtime.final164 import control as c
from tools.q121_runtime.pilot164.packet import read_packet

import test_public_causality as causal


def test_three_successor_packets_complete_funding_money_without_rerun(monkeypatch):
    def denied(*args,**kwargs):
        raise AssertionError("saved U02 recovery cannot execute an account")
    monkeypatch.setattr(QuantBTEndpoint,"simulate",denied)
    facts,raw=causal._retained_week()
    requests,binding=causal._funding_cases(facts,raw)
    expected=tuple(causal._weekly_expected(r,facts,binding["lots"]) for r in requests)
    runs,checkpoints=[],[]
    old,new,corrected=binding["amounts"]
    boundary=binding["boundary"]
    for i,(request,oracle) in enumerate(zip(requests,expected,strict=True),39):
        intent=json.loads((c.LANE/"native-session-intents"/(str(i).zfill(3)+".json")).read_text())
        assert intent["binding"]["entry_sha256"] == "59f3c202d12420b7864c89d602d7b243040a58f5cf5786ab67a77db2499a3f8f"
        assert intent["binding"]["request_sha256"] == sha256(canonical_json(request).encode()).hexdigest()
        result=read_packet(c.ROOT/intent["output"],store_root=c.LANE/"blobs",binding=intent["binding"])
        result.nav=result.native.nav
        history=result.observation_history
        result.observation_history=FinancialObservationHistory(buffers=history.buffers,header=history.header)
        runs.append((result,None))
        cash_before=20_000*100_000_000-oracle["fees"][0]
        upl=Decimal(binding["lots"])*causal.LOT*(Decimal(binding["entitlement"].reference)-oracle["entry_price"])
        paid=cash_before+(old if i==39 else new)
        after=paid+(corrected-new if i==41 else 0)
        checkpoints.append({at:(cash,Decimal(cash)*causal._MONEY+upl) for at,cash in (
            (boundary-1,cash_before),(boundary,paid),(boundary+1,after))})
    # All actor/decision/prefix assertions had already passed before the old
    # duplicate-posting-key assertion. This cold test qualifies money only.
    causal._assert_funding_accounting(tuple(runs),expected,requests,checkpoints,binding)


def test_same_operation_same_bucket_keeps_both_ordered_postings():
    import numpy as np
    from types import SimpleNamespace
    native=SimpleNamespace(posting_metadata=np.array([[7,7,1,1,0,0,0]]*2,dtype="int64"),
        posting_counts=np.array([[100,99],[99,101]],dtype="int64"))
    rows=causal._postings(native,2)
    assert list(rows.items()) == [((7,7,1,1,0,0,0,0),(100,99)),((7,7,1,1,0,0,0,1),(99,101))]
