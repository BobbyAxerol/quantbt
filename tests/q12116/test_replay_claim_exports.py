"""Complete explanatory replay exports; these controls execute no account."""
from copy import deepcopy
from hashlib import sha256
import json

import pytest

from quantbt.diagnostics.apf import reconcile_execution, replay_request_manifest
from quantbt.diagnostics.apf.bridge import validate_execution_bridge
from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.mode5.dossier.records import Record
from tests.apf_q12114.test_bridge import bindings, evidence


RECORDER = None


def record(name, **values):
    if RECORDER is not None:
        RECORDER(dict(name=name, **values))


def test_complete_replay_claim_exports_remain_separate_without_execution():
    for mode in ('recorded_fill_accounting', 'observed_intent_execution', 'policy_replay'):
        expected, observed = evidence(mode), evidence('observed_record')
        before = (expected.record.payload, observed.record.payload)
        record('bridge-input', mode=mode, expected=expected.record.data, observed=observed.record.data,
               expected_payload=before[0], observed_payload=before[1])
        result = reconcile_execution(expected, observed, mode=mode, asof_ns=10)
        record('bridge-output', mode=mode, data=result.data, payload=result.payload, identity=result.identity)
        report = validate_execution_bridge(result)
        assert json.loads(result.payload) == report == result.data
        assert report['mode'] == mode and report['status'] == 'EXPLANATORY_COMPARISON'
        assert report['evidence_class'] == 'MODELED_CONTROL'
        assert report['claims'] == dict(
            financial_reconciliation=mode == 'recorded_fill_accounting',
            simulator_fill_generation_verified=False, policy_rerun_question=mode == 'policy_replay',
            actual_venue_parity=False, automatic_account_or_score_writes=False)
        assert report['observed_events_retained'] == 1
        assert report['discrepancies'] == report['blockers'] == []
        assert report['expected_id'] == expected.record.identity
        assert report['observed_id'] == observed.record.identity
        assert (expected.record.payload, observed.record.payload) == before
        if mode != 'recorded_fill_accounting':
            with pytest.raises(EvidenceError, match='fixed intents/accounting cannot certify a policy replay'):
                reconcile_execution(evidence(), observed, mode=mode, asof_ns=10)
        for flag in ('simulator_fill_generation_verified', 'actual_venue_parity', 'automatic_account_or_score_writes'):
            forged = deepcopy(report)
            forged['claims'][flag] = True
            record('forged-bridge', mode=mode, flag=flag, data=forged)
            with pytest.raises(EvidenceError, match='does not certify matching/venue parity or authorize writes'):
                validate_execution_bridge(Record.of(forged))
        forged = deepcopy(report)
        forged['claims']['policy_rerun_question'] = mode != 'policy_replay'
        record('forged-bridge', mode=mode, flag='policy_rerun_question', data=forged)
        with pytest.raises(EvidenceError, match='policy claim must match the declared bridge question'):
            validate_execution_bridge(Record.of(forged))
        if mode != 'recorded_fill_accounting':
            forged = deepcopy(report)
            forged['claims']['financial_reconciliation'] = True
            record('forged-bridge', mode=mode, flag='financial_reconciliation', data=forged)
            with pytest.raises(EvidenceError, match='positive financial bridge claim contradicts retained evidence'):
                validate_execution_bridge(Record.of(forged))
    for mode in ('observed_intent_execution', 'policy_replay'):
        record('request-input', mode=mode, bindings=bindings(), state_dependent=True)
        request = replay_request_manifest(bindings=bindings(), mode=mode,
            request_digest=sha256(b'SYNTHETIC_REQUEST_ONLY').hexdigest(),
            native_artifact_digest=sha256(b'SYNTHETIC_ARTIFACT_ID_NOT_AN_EXECUTED_WHEEL').hexdigest(),
            state_dependent=True)
        record('request-output', mode=mode, data=request.data, payload=request.payload, identity=request.identity)
        assert request.data['automatic_execution'] is False
        assert request.data['mode'] == mode and request.data['state_dependent'] is True
        assert request.data['status'] == ('EXOGENOUS_INTENTS_ONLY_POLICY_RERUN_REQUIRED_FOR_CHANGED_STATE'
            if mode == 'observed_intent_execution' else 'REQUEST_ONLY_NOT_EXECUTION_VERIFIED')
