"""Owner-authorized cold reconciliation; never rerun or rewrite failed finance."""
import argparse
import json
from pathlib import Path
import sys
import time

from . import qualify as q
from . import stage2164_native_guard as guard

AUTHORITY = q.ROOT / 'docs/upgrades/q121-16-4/stage2_native_recovery_v2.json'
PASS = 'PASS_SAVED_STAGE2_PACKET_RECONCILED_NO_RERUN'


def authority():
    grant = guard.shared.read_json(AUTHORITY)
    expected = dict(schema='quantbt.q121164.stage2_native_recovery.v2',
        status='OWNER_APPROVED_FULL_COLD_RECONCILIATION_THEN_SEVEN_IF_PASS',
        case='stat_arb_pair-base-family', failed_command='pair-base-family',
        reconciliation_command='reconcile-first-02', maximum_cumulative_native_sessions=8,
        maximum_total_seconds=1200, read_only_diagnosis_charge_seconds=5, no_financial_rerun=True)
    if any(type(grant.get(k)) is not type(v) or grant[k] != v for k, v in expected.items()):
        raise ValueError('exact owner-approved cold recovery required')
    old=q.ROOT/'docs/upgrades/q121-16-4/stage2_native_recovery.json'
    if q.digest(old)!=grant.get('prior_authority_sha256'):
        raise ValueError('previous clock-recovery authority changed')
    pins = grant.get('protected_pins')
    if not isinstance(pins, dict) or len(pins) != 14:
        raise ValueError('complete first-failure custody required')
    prior=grant.get('protected_prior_reconciliation_pins')
    if not isinstance(prior,dict) or len(prior)!=5:
        raise ValueError('failed previous reconciliation custody required')
    for name, sha in (pins|prior).items():
        path = guard.shared.safe_path(q.ROOT / name)
        if not path.is_relative_to(guard.LANE) or q.digest(path) != sha:
            raise ValueError('protected first failure changed')
    return grant


def recovered(folder, pins=None):
    """A separate PASS never changes the failed child or parent receipt."""
    if folder != guard.LANE / 'stat_arb_pair-base-family':
        return False
    output = guard.LANE / 'commands/reconcile-first-02'
    if not (output / 'receipt.json').is_file():
        return False
    grant = authority()
    parent = guard.shared.read_json(output / 'receipt.json')
    cold = guard.shared.read_json(output / 'cold.json')
    source = output / 'source-pins.json'
    current = guard.source_pins() if pins is None else pins
    if (parent.get('status') != 'PASS' or parent.get('source_unchanged') is not True
        or parent.get('new_native_sessions') != 0 or cold.get('status') != PASS
        or parent.get('source_pins_sha256') != q.digest(source)
        or guard.shared.read_json(source) != current
        or parent.get('output_sha256', {}).get('cold.json') != q.digest(output / 'cold.json')
        or cold.get('authority_sha256') != q.digest(AUTHORITY)
        or cold.get('protected_pins') != grant['protected_pins']
        or cold.get('oracle_sha256') != q.digest(output / 'oracle.json')
        or cold.get('pure_boundary', {}).get('status') != 'PASS_PURE_BOUNDARY'):
        raise ValueError('cold recovery/source/output custody incomplete')
    # Manifest verification also binds every shared blob without executing an account.
    from .campaign164_store import read_bundle
    read_bundle(folder)
    return True


def oracle_path(folder):
    if (folder / 'receipt.json').is_file() and guard.shared.read_json(folder / 'receipt.json')['status'] == guard.FINANCE_PASS:
        return folder / 'oracle.json'
    if not recovered(folder):
        raise ValueError('saved case not independently reconciled')
    return guard.LANE / 'commands/reconcile-first-02/oracle.json'


def run(output):
    guard.configure()
    from . import spot164_pure as pure
    pure.COLD_BACKENDS.add('quantbt.backends.financial_observations')
    boundary = pure.PureBoundary()
    boundary.install()
    started = time.monotonic()
    grant = authority()
    if output != guard.LANE / 'commands' / grant['reconciliation_command'] / 'cold.json':
        raise ValueError('registered create-only reconciliation output required')
    records=[]
    for parent in (guard.LANE/'commands').iterdir():
        if (parent/'receipt.json').is_file():
            records.append((parent,guard.shared.read_json(parent/'entry.json'),guard.shared.read_json(parent/'receipt.json')))
    records.sort(key=lambda row:row[1]['ordinal'])
    guard.shared.latest_pass(records, 'tests', guard.source_pins())
    guard.shared.latest_pass(records, 'preflight', guard.source_pins())
    from .stage2164_native_inputs import sources_and_pilot
    from .campaign164_packet import read_packet, read_entry
    from .stage2164_native_oracle import audit
    from .stage2164_native_execute import require_behavior
    _, _, pilot, encoded = sources_and_pilot('stat_arb_pair', 'base')
    folder = guard.LANE / grant['case']
    if read_entry(folder)['request'].encode() != encoded:
        raise ValueError('original saved request differs')
    result = read_packet(folder)
    oracle = audit(result, pilot.request, 'stat_arb_pair')
    require_behavior(oracle, pilot)
    boundary.inspect_loaded(sys.modules)
    q.save(output.with_name('oracle.json'), oracle)
    q.save(output, dict(status=PASS, protected_pins=grant['protected_pins'],
        authority_sha256=q.digest(AUTHORITY), oracle_sha256=q.digest(output.with_name('oracle.json')),
        pure_boundary=boundary.report(), new_native_sessions=0,
        failed_receipts_preserved=True, seconds=time.monotonic()-started,
        limitation='Saved financial packet reconciled; remaining seven pilots are still conditional'))
    print(json.dumps(dict(status=PASS, new_native_sessions=0, seconds=time.monotonic()-started)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    run(parser.parse_args().output)
