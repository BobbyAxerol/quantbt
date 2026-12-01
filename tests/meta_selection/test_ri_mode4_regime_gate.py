"""Independent causal controls for the opt-in Mode 4 application gate."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.optimization.meta_selection.common import MetaRecordError
from quantbt.optimization.meta_selection.config import MetaSelectionConfig
from quantbt.optimization.meta_selection.regime_gate import Mode4EfficiencyGateV1


GATE = Mode4EfficiencyGateV1("a" * 64)


def market_pattern(pattern):
    index = pd.date_range("2021-01-01", periods=24, freq="D", tz="UTC")
    return pd.DataFrame({"close": pattern}, index=index)


def test_efficiency_uses_only_completed_grid_and_ignores_future_mutation():
    frame = market_pattern(np.arange(100., 124.))
    cutoff = frame.index[21]
    observed = GATE.state_at(frame, cutoff)
    assert observed["label"] == "EFFICIENT"
    assert observed["efficiency"] == 1
    assert observed["sample_count"] == 21
    assert observed["last_close_bar_ns"] == frame.index[20].value
    changed = frame.copy()
    changed.loc[cutoff:, "close"] = [400., 4., 8.]
    assert GATE.state_at(changed, cutoff) == observed
    assert GATE.state_at(frame.drop(frame.index[14]), cutoff)["label"] == "UNKNOWN"
    assert GATE.state_at(frame, frame.index[20])["reason"] == "INCOMPLETE_COMPLETED_CLOSE_PREFIX"


def test_chop_and_flat_undefined():
    frame = market_pattern(np.tile([100., 101.], 12))
    cutoff = frame.index[21]
    result = GATE.state_at(frame, cutoff)
    # Twenty alternating movements and no endpoint displacement.
    assert (result["label"], result["efficiency"]) == ("CHOP_LIKE", 0)
    frame["close"] = 100
    assert GATE.state_at(frame, cutoff)["reason"] == "FLAT_UNDEFINED"


def test_gate_keeps_original_proposal_and_uses_explicit_anchor_on_fallback():
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Proposal:
        proposed_evaluation_id: str = "challenger"
        proposed_params: dict = None
        status: str = "META_MODEL_PROPOSAL"
        predictions: tuple = ({"value": 2},)
        tie_set: tuple = ("challenger",)
        ranked_ids: tuple = ("challenger",)
        guard: dict = None
        decision_id: str = "original"

    task = SimpleNamespace(anchor=SimpleNamespace(evaluation_id="anchor", effective_params={"window": 7}))
    proposal = Proposal(proposed_params={"window": 3})
    for label in ("UNKNOWN", "CHOP_LIKE", "MIXED_EFFICIENCY"):
        selected, audit = GATE.apply(task, proposal, {"label": label})
        assert selected.proposed_evaluation_id == "anchor"
        assert selected.proposed_params == {"window": 7}
        assert selected.status == "RI_REGIME_ANCHOR_FALLBACK"
        assert audit["unfiltered_proposal"]["proposed_evaluation_id"] == "challenger"
        assert audit["unfiltered_proposal_id"] == proposal.decision_id
    selected, audit = GATE.apply(task, proposal, {"label": "EFFICIENT"})
    assert selected is proposal and audit["disposition"] == "PROPOSAL_ALLOWED"


def test_gate_refuses_unsupported_route_and_registration():
    route = dict(optimization_mode="mode_4_is_only_robust", target_mode="order_commands",
                 optimization_schedule="per_fold_causal", fold_account_policy="carry_position",
                 meta_selection=MetaSelectionConfig(mode="active", label_observer=True))
    GATE.validate_route(SimpleNamespace(**route), timeframe="1D")
    for options in ({"target_mode": "intrabar"}, {"fold_account_policy": "reset_flat"},
                    {"meta_selection": replace(route["meta_selection"], mode="shadow")},
                    {"meta_selection": replace(route["meta_selection"], label_observer=False)}):
        with pytest.raises(MetaRecordError, match="RI_REGIME_POLICY_UNSUPPORTED"):
            GATE.validate_route(SimpleNamespace(**(route | options)), timeframe="1D")
    with pytest.raises(MetaRecordError, match="RI_REGIME_POLICY_UNSUPPORTED"):
        GATE.validate_route(SimpleNamespace(**route), timeframe="1H")
    with pytest.raises(MetaRecordError, match="RI_REGISTRATION_REQUIRED"):
        Mode4EfficiencyGateV1("unregistered")
