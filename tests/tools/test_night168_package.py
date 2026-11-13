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
