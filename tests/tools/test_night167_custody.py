"""Source/custody tests only: no endpoint or native account construction."""
from pathlib import Path

import pytest

from tools.q121_runtime.wfo163_study import output_path


def test_registered_custody_root_changes_only_output_location(tmp_path):
    parent=tmp_path/'retained'; parent.mkdir()
    path=parent/'new-study'
    assert output_path(path,custody_root=parent)==path
    path.mkdir()
    with pytest.raises(ValueError,match='new direct subdirectory'):
        output_path(path,custody_root=parent)


def test_custody_refuses_symlink_or_cross_root(tmp_path):
    first=tmp_path/'first'; first.mkdir()
    second=tmp_path/'second'; second.mkdir()
    alias=tmp_path/'alias'; alias.symlink_to(first,target_is_directory=True)
    with pytest.raises(ValueError,match='custody root'):
        output_path(alias/'new',custody_root=alias)
    with pytest.raises(ValueError,match='new direct subdirectory'):
        output_path(first/'new',custody_root=second)
    with pytest.raises(ValueError,match='custody root'):
        output_path(Path('relative')/'new',custody_root=Path('relative'))


def test_benchmark_receipt_keys_are_safe_unique_and_keep_workload_identity():
    from tools.q121_runtime.night167 import receipt_key
    from tools.q121_runtime.night167_worker import WORKLOADS
    names=[receipt_key('benchmark',cell) for cell in WORKLOADS]
    assert len(names)==len(set(names))==17
    assert all(name.replace('-','').isalnum() for name in names)
    assert receipt_key('benchmark','generic_callback')=='benchmark-generic-callback'
    assert 'generic_callback' in WORKLOADS


@pytest.mark.parametrize('cell',['../generic_callback','generic-callback','generic_callback/','',None])
def test_receipt_mapping_rejects_unregistered_workload(cell):
    from tools.q121_runtime.night167 import receipt_key
    with pytest.raises(ValueError,match='EXPLICIT_WORKLOAD'):
        receipt_key('benchmark',cell)


def test_revision_four_requires_exact_stage_and_owner_exception():
    from tools.q121_runtime.night_stage import NightStage
    common=dict(started=1794562680,wall_seconds=21600,command_seconds=21600,
        retained_mib=224,scratch_mib=4096,revision=4)
    with pytest.raises(ValueError,match='exact owner exception'): NightStage(4,**common)
    with pytest.raises(ValueError,match='exact owner exception'):
        NightStage(5,**common,successor_grant='N04_RECEIPT_KEY_RECOVERY_20261113')
    stage=NightStage(4,**common,successor_grant='N04_RECEIPT_KEY_RECOVERY_20261113')
    assert stage.deadline==1794584280


def test_cache_successor_has_exact_owner_exception_and_unchanged_deadline():
    from tools.q121_runtime.night_stage import NightStage
    common=dict(started=1794562680,wall_seconds=21600,command_seconds=21600,
        retained_mib=224,scratch_mib=4096,revision=5)
    for number,grant in ((4,None),(4,'N04_RECEIPT_KEY_RECOVERY_20261113'),
                         (5,'N04_NUMBA_INVENTORY_RECOVERY_20261113')):
        with pytest.raises(ValueError,match='exact owner exception'):
            NightStage(number,**common,successor_grant=grant)
    stage=NightStage(4,**common,successor_grant='N04_NUMBA_INVENTORY_RECOVERY_20261113')
    assert stage.deadline==1794584280 and stage.command_seconds==21600


@pytest.mark.parametrize('action',['study','control','stage','forecast','hash-benchmark'])
def test_receipt_successor_cannot_repeat_completed_scientific_work(action):
    from tools.q121_runtime.night167 import receipt_key
    with pytest.raises(ValueError,match='MEASUREMENT_ONLY'): receipt_key(action)
