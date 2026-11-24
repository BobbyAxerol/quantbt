"""Explicit listing eligibility is missing evidence, never a flat return."""
from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.diagnostics.apf.errors import EvidenceError
from quantbt.diagnostics.apf.normalization import normalize
from tests.apf_q12113.fixtures import DAY, bundle, manifest, plan, reseal


def retain(name, source, result):
    root = os.environ.get('Q121_EVIDENCE_DIR')
    if root:
        with (Path(root) / (name + '.json')).open('x') as stream:
            json.dump(dict(input=source, result=result), stream, sort_keys=True, allow_nan=False)
            stream.write('\n')


@pytest.mark.parametrize('index', (0, 2, 4))
@pytest.mark.parametrize('indicative', (None, 100.))
def test_not_listed_opening_interior_terminal_is_not_a_zero_return(index, indicative):
    times = tuple(i * DAY for i in range(5))
    original = bundle((100.,) * 5, times=times, meta=manifest(end=4 * DAY))
    data = original.record.data
    data['tables']['economic_path'][index].update(status='NOT_LISTED', equity=indicative)
    evidence = reseal(data)
    before = deepcopy(evidence.record.data)
    actual = normalize(evidence, plan(asof_ns=4 * DAY, frequency_ns=DAY)).data
    retain('not-listed-' + str(index) + '-' + ('null' if indicative is None else 'indicative'), before, actual)
    row = actual['rows'][index]
    assert evidence.record.data == before
    assert row['valuation_status'] == 'NOT_LISTED'
    assert row['physical_equity'] is None
    assert row['simple_net_return'] is None and row['log_net_return'] is None
    assert row['normalization'] == 'BLOCKED'
    assert 'VALUATION_NOT_LISTED' in row['reasons']
    assert any('VALUATION_NOT_LISTED' in mark['reasons'] for mark in actual['invalidity'])
    assert actual['metrics']['total_return']['value'] is None
    assert actual['metrics']['total_return']['reason']
    assert all(r['simple_net_return'] is None for r in actual['rows'][index:])


def test_explicit_listing_segment_does_not_stitch_prelisting_gap():
    original = bundle((100.,) * 5, times=tuple(i * DAY for i in range(5)), meta=manifest(end=4 * DAY))
    data = original.record.data
    for index, row in enumerate(data['tables']['economic_path']):
        if index < 2:
            row.update(status='NOT_LISTED', equity=None, segment_id='before_listing')
        else:
            row['segment_id'] = 'listed_account'
    evidence = reseal(data)
    actual = normalize(evidence, plan(asof_ns=4 * DAY, frequency_ns=DAY)).data
    retain('listing-segment', evidence.record.data, actual)
    assert [row['simple_net_return'] for row in actual['rows']] == [None, None, None, 0., 0.]
    assert actual['qualified_intervals'] == 2
    assert actual['rows'][2]['units'] == 100.
    assert 'EXPLICIT_SEGMENT_BOUNDARY_NO_STITCHING' in actual['rows'][2]['reasons']
    assert actual['metrics']['total_return']['value'] is None
    assert actual['metrics']['total_return']['reason']
    assert actual['rows'][3]['valuation_status'] == 'VALID'
    assert actual['rows'][3]['simple_net_return'] == 0.


def test_unknown_listing_state_still_fails_before_normalization():
    original = bundle((100., 100.))
    data = original.record.data
    data['tables']['economic_path'][0]['status'] = 'ASSUME_LISTED'
    evidence = reseal(data)
    before = deepcopy(evidence.record.data)
    with pytest.raises(EvidenceError, match='explicit mark validity required'):
        normalize(evidence, plan())
    assert evidence.record.data == before
