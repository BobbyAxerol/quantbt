"""Visible execution assumptions; no matching or accounting inference."""
from collections.abc import Mapping
import warnings


LEGACY = frozenset(('event_lifecycle_v2_next_bar_close', 'event_lifecycle_v3_next_open'))
V4 = 'event_lifecycle_v4_chronological'


class UnorderedOHLCVWarning(UserWarning):
    """A legacy candle-range model cannot establish joint intrabar order."""


def sequence_assumptions(contract_id, *, path=None):
    if not isinstance(contract_id, str):
        return None
    if contract_id in LEGACY:
        basis = 'UNORDERED_BAR_RANGE'
        summary = ('Unordered OHLCV: same-bar limit entry and TP/SL can reuse pre-entry extremes. '
                   'Use event_driven_chronological with explicit opening clocks/path; '
                   'candles alone do not establish observed intrabar order.')
        limit_entry = True
    elif contract_id == V4:
        basis = 'DECLARED_OHLC_PATH'
        summary = ('Entry, activation and exits follow the declared candle path. '
                   'This is a modeled scenario, not observed intrabar order.')
        limit_entry = True
    elif contract_id in ('intrabar_bracket_v1', 'intrabar_bracket_chronological_v1'):
        basis = 'MARKET_ENTRY_AT_OPEN_WITH_DECLARED_PROTECTION_POLICY'
        summary = ('Bracket entry is at the eligible open; protection follows its declared policy. '
                   'This endpoint does not model a limit entry or certify observed intrabar order.')
        limit_entry = False
    else:
        return None
    return dict(schema='quantbt.ohlcv.execution-assumptions.v1', contract_id=contract_id,
        sequence_basis=basis, path=path, observed_intrabar_order=False,
        joint_sequence_certified=contract_id in (V4, 'intrabar_bracket_chronological_v1'),
        certification_scope='DECLARED_MODEL_ONLY', supports_limit_entry=limit_entry,
        individual_fill_ambiguity_is_joint_sequence_proof=False, summary=summary)


def assumptions_from_result(result):
    metadata = getattr(result, 'metadata', None)
    if not isinstance(metadata, Mapping):
        return None
    contract = metadata.get('execution_contract')
    contract = contract if isinstance(contract, Mapping) else {}
    profile = metadata.get('chronological_profile_v1')
    profile = profile if isinstance(profile, Mapping) else {}
    contract_id = metadata.get('execution_contract_id') or contract.get('engine_id') or metadata.get('engine_id')
    path = profile.get('path') or contract.get('same_bar_policy')
    return sequence_assumptions(contract_id, path=path)


def warn_legacy_sequence(contract_id):
    if contract_id in LEGACY:
        warnings.warn(sequence_assumptions(contract_id)['summary'], UnorderedOHLCVWarning, stacklevel=3)
