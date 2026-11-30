import pytest

from tools.q121_runtime import artifact_regression as reuse


def test_direct_receipt_requires_passed_exact_roster(tmp_path):
    junit = tmp_path / 'direct.xml'
    junit.write_text('<testsuite><testcase classname="account" name="partial"/></testsuite>')
    expected = [('account', 'partial')]
    key = {'core': 'original'}
    receipt = reuse.installed_regression_receipt(key, key, junit, exit_code=0, expected_cases=expected)
    assert receipt['cases'] == 1
    with pytest.raises(ValueError, match='roster changed'):
        reuse.installed_regression_receipt(key, key, junit, exit_code=0, expected_cases=[('account', 'cancel')])
    with pytest.raises(ValueError, match='inputs changed'):
        reuse.installed_regression_receipt(key, {'core': 'changed'}, junit, exit_code=0, expected_cases=expected)
    junit.write_text('<testsuite><testcase classname="account" name="partial"><skipped/></testcase></testsuite>')
    with pytest.raises(ValueError, match='failed, skipped or duplicate'):
        reuse.installed_regression_receipt(key, key, junit, exit_code=0, expected_cases=expected)


@pytest.mark.parametrize('field', ('core', 'native', 'test_inputs'))
def test_join_rejects_changed_inputs_before_install(monkeypatch, field):
    key = {'core': 'core hash', 'native': 'native hash', 'test_inputs': 'suite key'}
    changed = {**key, field: 'different'}
    monkeypatch.setattr(reuse, 'regression_inputs', lambda *args: key)
    with pytest.raises(ValueError, match='run the rebuilt wheel regression'):
        reuse.join_rebuilt_wheel({}, {}, {'inputs': changed, 'cases': 1}, {},
                                direct_junit=None, uv=None, scratch_parent=None)


def test_join_rejects_changed_junit_before_install(tmp_path, monkeypatch):
    key = {'core': 'core hash'}
    junit = tmp_path / 'report.xml'
    junit.write_text('changed report')
    monkeypatch.setattr(reuse, 'regression_inputs', lambda *args: key)
    with pytest.raises(ValueError, match='direct regression report changed'):
        reuse.join_rebuilt_wheel({}, {}, {'inputs': key, 'cases': 1, 'junit_sha256': 'old report'}, {},
                                direct_junit=junit, uv=None, scratch_parent=None)
