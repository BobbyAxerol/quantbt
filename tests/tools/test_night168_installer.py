"""Cold UV-state attestation, no installer or account execution."""
import base64
import hashlib

import pytest

from tools.q121_runtime.night168_installer import PREFIXES,verify_members


def fixture_members():
    members={}; combined={}
    for i,prefix in enumerate(PREFIXES):
        name=f'package{i}/__init__.py'; payload=b'public immutable source\n'
        record=prefix+'RECORD'; combined[name]=payload
        fingerprint=base64.urlsafe_b64encode(hashlib.sha256(payload).digest()).decode().rstrip('=')
        members[name]=payload
        members[record]=f'{name},sha256={fingerprint},{len(payload)}\n{record},,\n'.encode()
        combined[record]=members[record]
    members['.lock']=b''
    return members,combined


def test_empty_root_uv_state_is_not_a_recorded_distribution_member():
    members,combined=fixture_members()
    proof=verify_members(members,combined)
    assert proof['records_verified'] and proof['installer_state']['.lock']['bytes']==0


@pytest.mark.parametrize('mutation',('nonempty_lock','missing_lock','unknown_empty','changed_source','recorded_lock','packaged_lock'))
def test_installer_state_never_weakens_record_or_member_guards(mutation):
    members,combined=fixture_members()
    if mutation=='nonempty_lock': members['.lock']=b'x'
    elif mutation=='missing_lock': del members['.lock']
    elif mutation=='unknown_empty': members['.lock-other']=b''
    elif mutation=='changed_source': members['package0/__init__.py']=b'changed'
    elif mutation=='packaged_lock': combined['.lock']=b''
    else:
        fingerprint=base64.urlsafe_b64encode(hashlib.sha256(b'').digest()).decode().rstrip('=')
        members[PREFIXES[0]+'RECORD']+=f'.lock,sha256={fingerprint},0\n'.encode()
    with pytest.raises(ValueError): verify_members(members,combined)
