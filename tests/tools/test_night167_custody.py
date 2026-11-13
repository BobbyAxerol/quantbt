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
