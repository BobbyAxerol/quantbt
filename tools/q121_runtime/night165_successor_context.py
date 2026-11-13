"""N01 recovery one: retain first failure and qualify only the 15 missing nodes."""
import hashlib
import json

from .night165_context import (REGISTRATIONS as ORIGINAL_REGISTRATIONS, RSS_BYTES,
    SCRATCH_BYTES, COMMAND_SECONDS, TOTAL_SECONDS, COMPRESSED_RESULTS, COMPRESS_JUNIT,
    DURABLE_NODE_RESULTS, after_tests)

NAME = LANE = "night-n01-02"
PREDECESSOR = "night-n01-01"
PREDECESSORS = (PREDECESSOR,)
REGISTRATION = "docs/upgrades/q121-16/NIGHT_N01_SUCCESSOR_01_REGISTRATION.md"
REGISTRATIONS = (*ORIGINAL_REGISTRATIONS, REGISTRATION)
RETAINED_BYTES = 1024**2
GRANT_SECONDS = 235
CHANGED = {"tools/q121_runtime/limited165/combined_oracle.py",
           "tools/q121_runtime/actual165_control.py", "tools/q121_runtime/night165_native.py",
           "tests/liquidity_q121165/test_night165_goldens.py"}
FILE = "tests/liquidity_q121165/"
TESTS = tuple(FILE+"test_night165_goldens.py::test_night165_whole_packet_positive["+case+"]"
              for case in ("D08","D09")) + tuple(
    FILE+"test_night165_goldens.py::test_night165_targeted_corruption_requires_positive["+case+"]"
    for case in ("D01N","D05","D06","D07","D08","D09")) + tuple(
    FILE+"test_night165_slots.py::test_complete_request_and_source_certificate_fit_registered_slots["+case+"]"
    for case in ("D01N","D04","D05","D06","D07","D08","D09"))


def predecessor(root, phase, pins, digest):
    from .actual165_control import load
    old = phase/PREDECESSOR
    entry = load(old/"entry.json")
    result = load(old/"tests/result.json")
    receipt = load(old/"tests/receipt.json")
    cleanup = load(old/"cleanup.json")
    diagnosis = load(old/"cold-diagnosis.json")
    passed = [r['nodeid'] for r in result['reports'] if r['when']=='call' and r['outcome']=='passed']
    if (len(passed)!=18 or receipt['status']!='FAIL_RETAINED' or cleanup['status']!='PASS'
            or diagnosis['reason']!='combined oracle: actual fill has unknown/ambiguous opportunity provenance'):
        raise ValueError('NIGHT_SUCCESSOR_PREDECESSOR_DISPOSITION')
    changed = {n for n,h in entry['pins'].items() if pins.get(n)!=h}
    if changed != CHANGED:
        raise ValueError('NIGHT_SUCCESSOR_SOURCE_SCOPE:'+repr(sorted(changed)))
    original = __import__('subprocess').check_output(['git','show','1a72831:tools/q121_runtime/limited165/combined_oracle.py'],cwd=root)
    wanted = original.replace(b'and q[19] == 6 and any(',b'and q[19] == 5 and any(',1).replace(
        b'and p.available_at <= at and 0 <= at - p.economic_at <= p.maximum_age_ns]',
        b'and p.available_at <= at and 0 <= at - p.economic_at <= p.maximum_age_ns\n'
        b'                    and used[p.liquidity_id] < p.lots]',1)
    if (root/'tools/q121_runtime/limited165/combined_oracle.py').read_bytes()!=wanted:
        raise ValueError('NIGHT_SUCCESSOR_ORACLE_DELTA')
    evidence = {str(p.relative_to(root)):digest(p) for p in old.rglob('*') if p.is_file()}
    charged = cleanup['charged_seconds_before_cleanup']+diagnosis['seconds']+.888559946+5
    if charged > 908:
        raise ValueError('NIGHT_SUCCESSOR_CARRY_RECONCILIATION')
    return dict(context=NAME, baseline='1a72831', carried_upper_seconds=charged,
        predecessor_evidence_pins=evidence, reused_passed_cases=18, reused_nodes=passed,
        historical_reused_passed_cases=311, native_calls_authorized=0,
        successor_number=1, maximum_stage_successors=2,
        execution_upper_seconds_unchanged=577.6772434144054,
        reviewed_source_delta={n:[entry['pins'][n],pins[n]] for n in sorted(changed)})


def gate_admission(lane):
    from .actual165_control import load
    entry=load(lane/'entry.json')
    if entry['tests']!=list(TESTS) or len(TESTS)!=15:
        raise ValueError('NIGHT_SUCCESSOR_EXACT_REMAINING_ROSTER')
