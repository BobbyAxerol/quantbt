"""Synthetic artifact/capture boundaries; no build, native import or account."""
import base64
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from tools.q121_runtime import night168_package as package
from tools.q121_runtime.night168_consumer import full_value,retain_result


def members():
    payload=b'public source\n'; fingerprint=base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode().rstrip('=')
    return {'public.py':payload,'x.dist-info/RECORD':
        ('public.py,sha256='+fingerprint+','+str(len(payload))+'\nx.dist-info/RECORD,,\n').encode()}


def test_record_requires_complete_unique_exact_bytes():
    value=members()
    assert package.verify_record(value,'x.dist-info/RECORD')==set(value)
    value['public.py']=b'changed'
    with pytest.raises(ValueError,match='hash/size'):
        package.verify_record(value,'x.dist-info/RECORD')


@pytest.mark.parametrize('mutation',('extra','duplicate','missing_self','self_hash'))
def test_record_negative_controls_never_accept_incomplete_artifact(mutation):
    value=members(); key='x.dist-info/RECORD'
    if mutation=='extra': value['unrecorded.py']=b'not admitted'
    elif mutation=='duplicate': value[key]+=value[key].splitlines(keepends=True)[0]
    elif mutation=='missing_self': value[key]=value[key].splitlines(keepends=True)[0]
    else: value[key]=value[key].replace(b'RECORD,,',b'RECORD,sha256=bad,0')
    with pytest.raises(ValueError): package.verify_record(value,key)


@pytest.mark.parametrize('name',('../escape','/absolute','a\\b','a:b','a/../b','a//b',''))
def test_archive_member_spelling_fails_closed(name):
    with pytest.raises(ValueError): package.member_name(name)


def test_lossless_numeric_capture_keeps_dtype_shape_and_exact_bits():
    array=np.array([0.,-0.,np.nan,np.inf],dtype='<f8').reshape(2,2)
    value=full_value(array)
    raw=base64.b64decode(value['bytes_base64'])
    assert raw==array.tobytes() and value['sha256']==hashlib.sha256(raw).hexdigest()
    assert value['dtype']==array.dtype.str and value['shape']==[2,2]
    assert np.frombuffer(raw,dtype=value['dtype']).reshape(value['shape']).tobytes()==array.tobytes()


def test_save_first_capture_preserves_other_fields_when_one_is_unsupported(tmp_path):
    @dataclass
    class Result:
        good: object
        unsupported: object
    with pytest.raises(ValueError,match='incomplete output'):
        retain_result(package,tmp_path,'case',Result(np.array([3,4]),object()))
    root=tmp_path/'case-full-output'
    manifest=json.loads((root/'manifest.json').read_bytes())
    assert manifest['status']=='FAIL_RETAINED' and 'good' in manifest['fields']
    assert 'unsupported' in manifest['errors']
    saved=json.loads(Path(manifest['fields']['good']['path']).read_bytes())
    assert base64.b64decode(saved['value']['bytes_base64'])==np.array([3,4]).tobytes()


def test_all_n05_sources_compile_without_importing_production():
    root=Path(__file__).resolve().parents[2]
    for path in (root/'tools/q121_runtime').glob('night168*.py'):
        compile(path.read_bytes(),str(path),'exec')


def tooling_metadata(root, name, version, *, dirname=None):
    directory = root / (dirname or f'{name}-{version}.dist-info')
    directory.mkdir(parents=True)
    (directory / 'METADATA').write_text(
        f'Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n', encoding='utf-8')
    (directory / 'RECORD').write_text(
        f'{directory.name}/METADATA,,\n{directory.name}/RECORD,,\n', encoding='utf-8')
    return directory


@pytest.fixture
def offline_tools(tmp_path, monkeypatch):
    site = tmp_path / 'admitted/site-packages'
    vendor = site / 'setuptools/_vendor'
    stage = tmp_path / 'phase/scratch/core-build'
    stage.mkdir(parents=True)
    requirements = ['setuptools>=82,<83', 'wheel>=0.46,<0.47']
    (stage / 'pyproject.toml').write_text(
        '[build-system]\nrequires = ' + json.dumps(requirements)
        + '\nbuild-backend = "setuptools.build_meta"\n', encoding='utf-8')
    for path in (site / 'setuptools/__init__.py', site / 'setuptools/build_meta.py',
                 site / '_distutils_hack/__init__.py', vendor / 'wheel/__init__.py'):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('raise AssertionError("tooling must not be imported")\n', encoding='utf-8')
    infos = {name: tooling_metadata(root, name, package.OFFLINE_TOOLING_VERSIONS[name])
             for name, root in (('setuptools', site), ('wheel', vendor))}
    # The real setuptools RECORD also owns its nested vendored distributions.
    own_record = infos['setuptools'] / 'RECORD'
    own_record.write_text(own_record.read_text(encoding='utf-8')
        + 'setuptools/_vendor/wheel-0.46.3.dist-info/METADATA,,\n', encoding='utf-8')
    cache = vendor / 'wheel/__pycache__/ignored.pyc'
    cache.parent.mkdir()
    cache.write_bytes(b'not an input')
    calls = []
    discover = package.metadata.distributions

    def explicit_distributions(*, path):
        assert path in ([str(site)], [str(vendor)])
        calls.append(path)
        return discover(path=path)

    def forbidden(*args, **kwargs):
        raise AssertionError('ambient lookup, hook or command is forbidden')

    monkeypatch.setattr(package, 'OFFLINE_TOOLING_ROOTS', {'setuptools': site, 'wheel': vendor})
    monkeypatch.setattr(package, 'PHASE', tmp_path / 'phase')
    monkeypatch.setattr(package.metadata, 'distributions', explicit_distributions)
    monkeypatch.setattr(package.metadata, 'distribution', forbidden)
    monkeypatch.setattr(package, 'build_hook', forbidden)
    monkeypatch.setattr(package, 'logged', forbidden)
    return dict(site=site, vendor=vendor, stage=stage, infos=infos, calls=calls,
                discover=discover, destination=stage.parent / 'build-dependencies')


def test_offline_tooling_identity_is_read_only_explicit_and_hashes_selected_inputs(offline_tools):
    tools = offline_tools
    before = {str(p): p.read_bytes() for p in tools['site'].rglob('*') if p.is_file()}
    identity = package.offline_tooling_identity(tools['stage'])
    assert tools['calls'] == [[str(tools['site'])], [str(tools['vendor'])]]
    assert identity['versions'] == {'setuptools': '82.0.1', 'wheel': '0.46.3'}
    assert identity['requirements'] == ['setuptools>=82,<83', 'wheel>=0.46,<0.47']
    assert identity['build_backend'] == 'setuptools.build_meta'
    assert identity['input_files'] == {
        name: hashlib.sha256(payload).hexdigest() for name, payload in before.items()
        if '__pycache__' not in Path(name).parts}
    for name, info in tools['infos'].items():
        assert identity['origins'][name]['metadata'] == str(info / 'METADATA')
        assert identity['metadata_sha256'][name] == package.digest(info / 'METADATA')
    for source, tree in identity['input_trees'].items():
        hashes = {Path(p).relative_to(source).as_posix(): h
                  for p, h in identity['input_files'].items() if Path(p).is_relative_to(source)}
        assert tree['sha256'] == hashlib.sha256(json.dumps(
            hashes, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
    assert identity['pyproject']['sha256'] == package.digest(tools['stage'] / 'pyproject.toml')
    assert not tools['destination'].exists()
    assert before == {str(p): p.read_bytes() for p in tools['site'].rglob('*') if p.is_file()}


def test_offline_backend_preserves_contract_and_both_wheel_copies(offline_tools):
    tools = offline_tools
    identity = package.offline_tooling_identity(tools['stage'])
    result = package.offline_backend(tools['stage'], tools['destination'])
    assert all(result[key] == value for key, value in identity.items())
    assert result['method'] == 'EXISTING_REQUIREMENTS_COPIED_TO_ISOLATED_MINUS_I_MINUS_S_NO_FETCH'
    assert result['staged_files'] == {
        n: package.digest(p) for n, p in package.tree_files(tools['destination']).items()}
    for suffix in ('wheel/__init__.py', 'wheel-0.46.3.dist-info/METADATA'):
        assert result['staged_files'][suffix] == result['staged_files']['setuptools/_vendor/' + suffix]
    assert not any('__pycache__' in n for n in result['staged_files'])
    assert package.offline_tooling_identity(tools['stage']) == identity
    with pytest.raises(FileExistsError):
        package.offline_backend(tools['stage'], tools['destination'])


@pytest.mark.parametrize('name', ('setuptools', 'wheel'))
def test_offline_tooling_missing_metadata_never_falls_back_or_stages(offline_tools, name):
    tools = offline_tools
    (tools['infos'][name] / 'METADATA').unlink()
    with pytest.raises(ValueError, match='missing or ambiguous offline distribution'):
        package.offline_backend(tools['stage'], tools['destination'])
    assert not tools['destination'].exists()


@pytest.mark.parametrize('name,version', (('setuptools', '82.0.2'), ('wheel', '0.46.2')))
def test_offline_tooling_rejects_unadmitted_versions_even_within_requires(offline_tools, name, version):
    path = offline_tools['infos'][name] / 'METADATA'
    path.write_text(f'Name: {name}\nVersion: {version}\n', encoding='utf-8')
    with pytest.raises(ValueError, match='unadmitted offline version'):
        package.offline_tooling_identity(offline_tools['stage'])


def test_offline_tooling_checks_pyproject_requirement(offline_tools):
    path = offline_tools['stage'] / 'pyproject.toml'
    path.write_text(path.read_text(encoding='utf-8').replace('setuptools>=82,<83', 'setuptools>=83,<84'),
                    encoding='utf-8')
    with pytest.raises(ValueError, match='unsatisfied offline requirement: setuptools'):
        package.offline_tooling_identity(offline_tools['stage'])


def test_offline_tooling_rejects_foreign_origin(offline_tools, tmp_path, monkeypatch):
    foreign = tmp_path / 'foreign'
    tooling_metadata(foreign, 'setuptools', '82.0.1')
    distribution = next(iter(offline_tools['discover'](path=[str(foreign)])))
    monkeypatch.setattr(package.metadata, 'distributions', lambda *, path: [distribution])
    with pytest.raises(ValueError, match='foreign offline distribution origin'):
        package.offline_tooling_identity(offline_tools['stage'])


@pytest.mark.parametrize('name', ('setuptools', 'wheel'))
def test_offline_tooling_rejects_ambiguous_distributions(offline_tools, name):
    tools = offline_tools
    root = tools['site'] if name == 'setuptools' else tools['vendor']
    tooling_metadata(root, name, package.OFFLINE_TOOLING_VERSIONS[name],
                     dirname=f'{name}-duplicate.dist-info')
    with pytest.raises(ValueError, match='missing or ambiguous offline distribution'):
        package.offline_tooling_identity(tools['stage'])


@pytest.mark.parametrize('mutation', ('missing_own', 'duplicate_own'))
def test_own_metadata_record_is_required_exactly_once_despite_vendored_metadata(offline_tools, mutation):
    path = offline_tools['infos']['setuptools'] / 'RECORD'
    lines = path.read_text(encoding='utf-8').splitlines(keepends=True)
    own = 'setuptools-82.0.1.dist-info/METADATA,,\n'
    assert own in lines and any('_vendor/' in row for row in lines)
    lines = [row for row in lines if row != own] if mutation == 'missing_own' else [*lines, own]
    path.write_text(''.join(lines), encoding='utf-8')
    with pytest.raises(ValueError, match='metadata is missing, foreign or ambiguous'):
        package.offline_tooling_identity(offline_tools['stage'])
