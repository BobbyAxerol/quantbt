import json
import pytest
from tools.q121_runtime import stage2164_closeout as closeout


def test_successor_receipts_are_create_only_and_do_not_reset_old_inventory(tmp_path,monkeypatch):
    monkeypatch.setattr(closeout.gate,'LANE',tmp_path)
    assert closeout.next_output('cleanup')==tmp_path/'cleanup-01'
    path=tmp_path/'cleanup-01';path.mkdir();(path/'receipt.json').write_text(json.dumps(dict(status='PASS_EXACT_HOST_CLEANUP')))
    assert closeout.next_output('cleanup')==tmp_path/'cleanup-02'
    assert closeout.next_output('readback')==tmp_path/'readback-01'


def test_unfinished_prior_closeout_cannot_be_reset_by_new_number(tmp_path,monkeypatch):
    monkeypatch.setattr(closeout.gate,'LANE',tmp_path)
    (tmp_path/'cleanup-01').mkdir()
    with pytest.raises(ValueError,match='missing regular evidence'):closeout.next_output('cleanup')
