"""Explicit WFO transport permission; financial execution stays in intrabar."""
from .execution_contract import EntryMarginPolicy


MULTI_TP_POLICY_KEY = "wfo_intrabar_multi_tp_policy"
MULTI_TP_POLICY = "intrabar_multi_tp_v1"


def validate_multi_tp_endpoint(config):
    marker = config.metadata.get(MULTI_TP_POLICY_KEY)
    if marker is None:
        return None
    if type(marker) is not str or marker != MULTI_TP_POLICY:
        raise ValueError("unsupported WFO intrabar multi-TP policy")
    if config.mode != "intrabar_bracket_rust":
        raise NotImplementedError("WFO multi-TP requires the explicit Rust intrabar endpoint")
    from ..endpoint import _execution_contract_from_config
    contract = _execution_contract_from_config(config)
    if (contract.engine_id != "intrabar_bracket_chronological_v1"
            or contract.entry_margin_policy is not EntryMarginPolicy.POST_ENTRY_FEE_V1):
        raise ValueError("WFO multi-TP requires the explicit chronological post-fee contract")
    return marker


def validate_multi_tp_payload(config, window):
    marker = validate_multi_tp_endpoint(config)
    if window.multi_tp is None:
        if marker is not None:
            raise ValueError("WFO multi-TP policy requires a typed plan in every window")
    elif marker is None:
        raise ValueError("WFO multi-TP window requires explicit execution-endpoint policy")


def multi_tp_intent(config, frame, window):
    """Reuse strict endpoint normalization, including signed signal magnitude."""
    from ..endpoint import _intrabar_intent_from_endpoint_input
    from .intrabar_reference import IntrabarLevelMode
    return _intrabar_intent_from_endpoint_input(frame=frame, index=window.index,
        signal=None, signal_col="entry_signal",
        intent_cols={column: column for column in window.intent if column != "entry_signal"},
        level_mode=IntrabarLevelMode(str(config.metadata.get("intrabar_level_mode", IntrabarLevelMode.PERCENT_DISTANCE.value))),
        multi_tp=window.multi_tp)
