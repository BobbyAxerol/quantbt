"""Old artifact receipts cannot certify changed source or missing data."""
import json
import pytest
from tools.q121_runtime import stage2164_preflight as preflight, stage2164_guard as guard
from tools.q121_runtime import qualify as q


def test_component_qualification_is_exact_not_just_a_green_old_receipt(tmp_path,monkeypatch):
    monkeypatch.setattr(guard,'PARENT',tmp_path)
    current={'src/a.py':'a'*64,'rust/a.rs':'b'*64}
    monkeypatch.setattr(guard,'source_pins',lambda:current)
    for folder,prefix in (('observation-v2-native-build-01','rust/'),('observation-v2-native-regression-01','src/')):
        path=tmp_path/folder;path.mkdir()
        source=path/'source-pins.json'
        source.write_text(json.dumps({n:sha for n,sha in current.items() if n.startswith(prefix)}))
        (path/'receipt.json').write_text(json.dumps(dict(status='PASS',source_unchanged=True,source_pins_sha256=q.digest(source))))
    assert preflight.qualified_sources()['files']==2
    current['src/quantbt_engine.egg-info/PKG-INFO']='d'*64
    checked=preflight.qualified_sources()
    assert checked['generated_metadata_not_runtime_qualification']=={'src/quantbt_engine.egg-info/PKG-INFO':'d'*64}
    current['src/new.py']='c'*64
    with pytest.raises(ValueError,match='component source changed'):
        preflight.qualified_sources()


def test_current_pure_roster_is_nonempty_and_excludes_old_unaffected_suites():
    names=guard.roster()
    assert names and names==sorted(names)
    assert all(name.startswith('tests/tools/test_stage2164_') for name in names)
