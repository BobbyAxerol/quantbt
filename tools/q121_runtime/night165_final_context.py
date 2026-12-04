"""Final permitted N01 successor: exact negative-error spelling, eight nodes."""
import json

from .night165_successor_context import (
    REGISTRATIONS as PRIOR_REGISTRATIONS, RSS_BYTES, SCRATCH_BYTES, RETAINED_BYTES,
    COMPRESSED_RESULTS, COMPRESS_JUNIT, DURABLE_NODE_RESULTS, after_tests,
)

NAME = LANE = "night-n01-03"
PREDECESSOR = "night-n01-02"
PREDECESSORS = ("night-n01-01",PREDECESSOR)
REGISTRATION = "docs/upgrades/q121-16/NIGHT_N01_SUCCESSOR_02_REGISTRATION.md"
REGISTRATIONS = (*PRIOR_REGISTRATIONS,REGISTRATION)
COMMAND_SECONDS, TOTAL_SECONDS, GRANT_SECONDS = 60, 1153.1328800616669, 180
FILE = "tests/liquidity_q121165/"
TESTS = (FILE+"test_night165_goldens.py::test_night165_targeted_corruption_requires_positive[D09]",)+tuple(
    FILE+"test_night165_slots.py::test_complete_request_and_source_certificate_fit_registered_slots["+case+"]"
    for case in ("D01N","D04","D05","D06","D07","D08","D09"))


def predecessor(root,phase,pins,digest):
    from .actual165_control import load
    old=phase/PREDECESSOR
    entry=load(old/'entry.json'); result=load(old/'tests/result.json'); cleanup=load(old/'cleanup.json')
    passed=[r['nodeid'] for r in result['reports'] if r['when']=='call' and r['outcome']=='passed']
    if len(passed)!=7 or load(old/'tests/receipt.json')['status']!='FAIL_RETAINED' or cleanup['status']!='PASS':
        raise ValueError('NIGHT_FINAL_PREDECESSOR')
    expected={'tools/q121_runtime/actual165_control.py','tools/q121_runtime/night165_native.py',
              'tests/liquidity_q121165/test_night165_goldens.py'}
    changed={n for n,h in entry['pins'].items() if pins.get(n)!=h}
    if changed!=expected:
        raise ValueError('NIGHT_FINAL_SOURCE_SCOPE:'+repr(sorted(changed)))
    evidence={str(p.relative_to(root)):digest(p) for p in old.rglob('*') if p.is_file()}
    return dict(context=NAME,carried_upper_seconds=cleanup['charged_seconds_before_cleanup']+5,
        predecessor_evidence_pins=evidence,reused_passed_cases=25,
        reused_nodes=entry['reused_nodes']+passed,historical_reused_passed_cases=311,
        reviewed_source_delta={n:[entry['pins'][n],pins[n]] for n in sorted(changed)},
        native_calls_authorized=0,successor_number=2,maximum_stage_successors=2,
        execution_upper_seconds_unchanged=577.6772434144054)


def pack_entry(entry,root):
    from .compact165_manifest import pack
    return pack(entry,root,'.maturin/q121-16-5/attempt-001/night-n01-01/entry.json')


def admit_resources(before):
    if before['retained_bytes']+112*1024 > RETAINED_BYTES:
        raise ValueError('NIGHT_FINAL_FULL_EVIDENCE_FORECAST')


def gate_admission(lane):
    from .actual165_control import load
    if load(lane/'entry.json')['tests']!=list(TESTS) or len(TESTS)!=8:
        raise ValueError('NIGHT_FINAL_EXACT_EIGHT_NODES')
