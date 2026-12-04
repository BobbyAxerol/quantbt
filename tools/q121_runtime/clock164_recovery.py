"""Owner-authorized cold successor; never rewrite or rerun the failed account."""
from copy import deepcopy
from dataclasses import asdict
import json
import pickle

from . import clock164_guard as owner

ORIGINAL_AUTHORITY = owner.base.DOCS / 'stage3_shared_clock_recovery.json'
WIRING_AUTHORITY = owner.base.DOCS / 'stage3_shared_clock_recovery_v2.json'
AUTHORITY = owner.base.DOCS / 'stage3_shared_clock_recovery_v3.json'
CASE = 'portfolio-adverse-family'
ORIGINAL_COMMAND = 'reconcile-cancel-01'
WIRING_COMMAND = 'reconcile-cancel-02'
COMMAND = 'reconcile-cancel-03'
PASS = 'PASS_SAVED_SHARED_PENDING_CANCEL_PACKET_NO_RERUN'
CHECKS = ('oracle', 'behavior', 'policy-check', 'command-check')
CASE_FILES = ('entry.json', 'receipt.json', 'packet-manifest.json', 'packet-intent.json',
    'stage3-native-extra.json', 'policy-intent.json', 'callback-on-failure.json',
    'public-metadata.json', 'report-text.json', 'packet-check.json')
COMMAND_FILES = ('entry.json', 'receipt.json', 'source-pins.json', 'test-roster.json', 'command.log')


def protected_paths():
    folder = owner.LANE / CASE
    paths = {folder / n for n in CASE_FILES}
    paths.update(owner.LANE / 'commands' / CASE / n for n in COMMAND_FILES)
    paths.update((owner.LANE / 'native-session-intents/01.json', owner.LANE / 'scope-stop.json'))
    for name in ('packet-manifest.json', 'stage3-native-extra.json'):
        manifest = owner.shared.read_json(folder / name)
        if manifest['store'] != str(owner.LANE / 'blobs'):
            raise ValueError('recovery cannot redirect saved packet store')
        paths.update(owner.LANE / 'blobs' / (r['encoded_sha256'] + '.blob')
                     for r in manifest['blobs'].values())
    return {str(p.relative_to(owner.ROOT)): p for p in paths}


def authority():
    grant = owner.shared.read_json(ORIGINAL_AUTHORITY)
    expected = dict(schema='quantbt.q121164.shared_clock_recovery.v1',
        status='OWNER_APPROVED_COLD_RECOVERY_THEN_ONE_GENERIC_IF_PASS', case=CASE,
        failed_command=CASE, reconciliation_command=ORIGINAL_COMMAND, no_financial_rerun=True,
        maximum_cumulative_stage3_sessions=10, maximum_total_seconds=600,
        read_only_diagnosis_charge_seconds=30,
        prior_admission_sha256=owner.q.digest(owner.ADMISSION))
    if (set(grant) != set(expected) | {'protected_pins'}
        or any(type(grant.get(k)) is not type(v) or grant[k] != v for k, v in expected.items())):
        raise ValueError('exact owner-approved pending-cancel recovery authority required')
    pins, paths = grant['protected_pins'], protected_paths()
    if (type(pins) is not dict or pins.keys() != paths.keys() or len(pins) != 24
        or any(owner.q.digest(owner.shared.safe_path(paths[n])) != sha for n, sha in pins.items())):
        raise ValueError('complete original failed packet/command/blob/stop custody changed')
    child = owner.shared.read_json(owner.LANE / CASE / 'receipt.json')
    parent = owner.shared.read_json(owner.LANE / 'commands' / CASE / 'receipt.json')
    if (child.get('status') != 'FAIL_RETAINED' or parent.get('status') != 'FAIL_RETAINED'
        or child.get('error') != dict(type='AssertionError',
            message='shared fill differs from bounded callback identity/side')):
        raise ValueError('only the exact saved command-provenance failure is authorized')
    amendment = owner.shared.read_json(WIRING_AUTHORITY)
    expected_v2 = dict(schema='quantbt.q121164.shared_clock_recovery.v2',
        status='OWNER_APPROVED_SCOPE_COLD_WIRING_SUCCESSOR_NO_NEW_FINANCE',
        prior_authority_sha256=owner.q.digest(ORIGINAL_AUTHORITY),
        failed_cold_command=ORIGINAL_COMMAND, reconciliation_command=WIRING_COMMAND,
        new_financial_sessions=0, maximum_cumulative_stage3_sessions=10, maximum_total_seconds=600)
    if (set(amendment) != set(expected_v2) | {'protected_pins'}
        or any(type(amendment.get(k)) is not type(v) or amendment[k] != v for k, v in expected_v2.items())):
        raise ValueError('exact owner-approved cold wiring successor authority required')
    failed_out = owner.LANE / 'commands' / ORIGINAL_COMMAND
    paths = {str((failed_out / n).relative_to(owner.ROOT)): failed_out / n
             for n in (*COMMAND_FILES, 'pure-boundary.json')}
    extra = amendment['protected_pins']
    if (type(extra) is not dict or extra.keys() != paths.keys()
        or any(owner.q.digest(owner.shared.safe_path(paths[n])) != sha for n, sha in extra.items())
        or owner.shared.read_json(failed_out / 'receipt.json').get('status') != 'FAIL_RETAINED'):
        raise ValueError('failed cold preparation custody changed')
    budget = owner.shared.read_json(AUTHORITY)
    expected_v3 = dict(schema='quantbt.q121164.shared_clock_recovery.v3',
        status='OWNER_APPROVED_SCOPE_BUDGET_CUSTODY_REQUALIFICATION_NO_NEW_FINANCE',
        prior_authority_sha256=owner.q.digest(WIRING_AUTHORITY),
        prior_cold_command=WIRING_COMMAND, reconciliation_command=COMMAND,
        new_financial_sessions=0, maximum_cumulative_stage3_sessions=10, maximum_total_seconds=600)
    if (set(budget) != set(expected_v3) | {'protected_pins'}
        or any(type(budget.get(k)) is not type(v) or budget[k] != v for k, v in expected_v3.items())):
        raise ValueError('exact owner-approved budget-custody requalification required')
    debits = budget['protected_pins']
    paths = {str(p.relative_to(owner.ROOT)): p for p in (
        *(owner.LANE / f'cleanup-{i:02}/receipt.json' for i in (1, 2, 3)),
        owner.LANE / 'commands' / WIRING_COMMAND / 'receipt.json')}
    if (type(debits) is not dict or debits.keys() != paths.keys()
        or any(owner.q.digest(owner.shared.safe_path(paths[n])) != sha for n, sha in debits.items())
        or owner.shared.read_json(owner.LANE / 'commands' / WIRING_COMMAND / 'receipt.json')['status'] != 'PASS'):
        raise ValueError('spent cleanup debit or prior cold receipt custody changed')
    return grant | dict(reconciliation_command=COMMAND, protected_pins=pins | extra | debits)


def audit_saved():
    from .campaign164_packet import read_entry, read_policy
    from .clock164_inputs import corrected
    from .stage3164_native_inputs import reconcile_policy
    from .stage3164_native_packet import read_packet
    from .stage3164_native_oracle import audit, require_behavior
    from .stage3164_command_audit import audit as commands_audit
    folder = owner.LANE / CASE
    market, pilot, encoded = corrected('portfolio', 'adverse')
    entry, policy = read_entry(folder), read_policy(folder)
    expected = json.loads(json.dumps(dict(setup=asdict(pilot.policy_setup),
        decisions=[dict(view=asdict(v), fingerprint=f) for v, f in pilot.decisions])))
    if (entry['request'].encode() != encoded or entry['market_identity'] != market.identity
        or entry['family_digest'] != pilot.spec.fingerprint
        or entry['native_wheel_sha256'] != owner.shared.read_json(owner.ADMISSION)['native_wheel_sha256']
        or any(policy.get(k) != v for k, v in expected.items())):
        raise ValueError('saved full request/market/spec/policy/native identity differs')
    result = read_packet(folder)
    oracle = audit(result, pilot.request, 'portfolio'); require_behavior(oracle, pilot)
    for history in (result.observation_history, deepcopy(result.observation_history),
                    pickle.loads(pickle.dumps(result.observation_history))):
        for array in history.buffers.values():
            if array.flags.writeable: raise ValueError('cold/copied history lost immutability')
            try: array.setflags(write=True)
            except ValueError: continue
            raise ValueError('cold/copied history write flag can be restored')
    if owner.shared.read_json(folder / 'packet-check.json')['status'] != 'PASS_LOSSLESS_LIVE_TO_COLD_FULL_PACKET':
        raise ValueError('saved live-to-cold transport proof missing')
    return dict(oracle=oracle, behavior=owner.qualify_behavior(result, pilot),
        **{'policy-check': reconcile_policy(pilot, policy['received_policy']),
           'command-check': commands_audit(result.native, pilot, policy['received_policy'])})


def validate_cold(out):
    grant = authority(); cold = owner.shared.read_json(out / 'cold.json')
    boundary = owner.shared.read_json(out / 'pure-boundary.json')
    if (out != owner.LANE / 'commands' / COMMAND or cold.get('status') != PASS
        or type(cold.get('new_native_sessions')) is not int or cold['new_native_sessions'] != 0
        or type(cold.get('native_imports')) is not int or cold['native_imports'] != 0
        or cold.get('failed_receipts_preserved') is not True
        or cold.get('authority_sha256') != owner.q.digest(AUTHORITY)
        or cold.get('protected_pins') != grant['protected_pins']
        or boundary.get('status') != 'PASS_PURE_BOUNDARY'
        or type(boundary.get('violation_count')) is not int or boundary['violation_count'] != 0
        or any(cold.get(n + '_sha256') != owner.q.digest(out / (n + '.json')) for n in CHECKS)):
        raise ValueError('current cold recovery output/boundary/custody incomplete')
    return cold


def recovered(folder, pins=None):
    out = owner.LANE / 'commands' / COMMAND
    if folder != owner.LANE / CASE or not (out / 'receipt.json').is_file(): return False
    validate_cold(out)
    parent = owner.shared.read_json(out / 'receipt.json')
    entry = owner.shared.read_json(out / 'entry.json')
    source = out / 'source-pins.json'
    if (parent.get('status') != 'PASS' or any(parent.get(k) is not True for k in
        ('source_unchanged', 'financial_intents_unchanged', 'roster_unchanged'))
        or type(parent.get('new_native_sessions')) is not int or parent['new_native_sessions'] != 0
        or any(type(parent.get(k)) is not int or parent[k] != value for k, value in
            (('original_native_sessions', 8), ('successor_native_sessions', 1), ('cumulative_native_sessions', 9)))
        or parent.get('entry_sha256') != owner.q.digest(out / 'entry.json')
        or entry.get('role') != 'readback' or entry.get('admission_sha256') != owner.q.digest(owner.ADMISSION)
        or parent.get('source_pins_sha256') != owner.q.digest(source)
        or owner.shared.read_json(source) != (owner.source_pins() if pins is None else pins)
        or any(parent.get('output_sha256', {}).get(n) != owner.q.digest(out / n)
               for n in ('cold.json', 'pure-boundary.json'))):
        raise ValueError('same-source owner recovery receipt incomplete')
    return True


def checks_path(folder):
    if folder == owner.LANE / CASE:
        if not recovered(folder): raise ValueError('saved adverse packet has no authorized cold successor')
        return owner.LANE / 'commands' / COMMAND
    return folder


def run(output):
    owner.configure()
    authority()
    if output != owner.LANE / 'commands' / COMMAND / 'cold.json':
        raise ValueError('registered create-only reconciliation output required')
    records = [(p, owner.shared.read_json(p / 'entry.json'), owner.shared.read_json(p / 'receipt.json'))
               for p in (owner.LANE / 'commands').iterdir() if p != output.parent]
    records.sort(key=lambda row: row[1]['ordinal'])
    for role in ('tests', 'preflight'): owner.shared.latest_pass(records, role, owner.source_pins())
    checks = audit_saved(); authority()
    for name, value in checks.items(): owner.q.save(output.with_name(name + '.json'), value)
    owner.q.save(output, dict(status=PASS, authority_sha256=owner.q.digest(AUTHORITY),
        protected_pins=authority()['protected_pins'],
        **{n + '_sha256': owner.q.digest(output.with_name(n + '.json')) for n in CHECKS},
        failed_receipts_preserved=True, new_native_sessions=0, native_imports=0,
        builds=0, network_requests=0))
