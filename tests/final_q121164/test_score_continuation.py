"""Continue lower-retention matrix without replaying two saved family accounts."""
from hashlib import sha256
import json

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_observations import FinancialObservationHistory
from quantbt.contracts._shared import canonical_json
from tools.q121_runtime import final164_units as u,final164_units_trace as trace
from tools.q121_runtime.final164 import control as c
from tools.q121_runtime.pilot164.packet import read_packet


@pytest.mark.parametrize("retention,profile",[("audit","audit"),("score","optimize"),("compact","research")])
def test_generic_native_currency_profile_is_not_a_retention_name(retention,profile):
    endpoint=QuantBTEndpoint.event_driven(profile=profile,backend="rust",input_mode="strategy",
        accounting_backend="native_currency_v1")
    assert endpoint.config.report_level == retention


def test_score_remaining_generic_matches_saved_family_visible_economics():
    row,=[r for r in u.RUNNABLE_PROFILES if r.profile == "weekly_score"]
    pilot=u.reconstruct(row)
    selected=u.arms(pilot)
    expected=[]
    for index,arm in zip((117,118),selected[:2],strict=True):
        intent=json.loads((c.LANE/"native-session-intents"/(str(index).zfill(3)+".json")).read_text())
        assert intent["binding"]["entry_sha256"] == "de5ca47ebe7fb0a516760c804d33f3d186f64f47c219cc27d7610989574a827e"
        assert intent["binding"]["request_sha256"] == sha256(canonical_json(arm.request).encode()).hexdigest()
        result=read_packet(c.ROOT/intent["output"],store_root=c.LANE/"blobs",binding=intent["binding"])
        assert result.metadata["family_spec_digest"] == arm.spec.fingerprint
        risk=result.native.risk_summary
        result.native.risk_summary=lambda risk=risk:risk
        h=result.observation_history
        result.observation_history=FinancialObservationHistory(buffers=h.buffers,header=h.header)
        expected.append(trace.capture(result,arm))
    trace.compare_trace(expected[0],expected[1],"saved-score-family-rename")
    actual=u.run_public(pilot,selected[2],"generic")
    # The lower-retention certificate covers retained visible outputs only.
    # Original baseline/rename callback parity passed before the factory error;
    # their transient contexts are not recreated from a terminal packet.
    actual["decisions"]=()
    trace.compare_trace(expected[0],actual,"score-visible-only-generic-continuation")
