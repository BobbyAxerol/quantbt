"""Cold UV-state attestation, no installer or account execution."""
import base64
import hashlib

import pytest

from tools.q121_runtime.night168_installer import PREFIXES,verify_members,verify_artifact_custody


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


def test_record_union_cannot_transfer_a_member_between_distributions():
    members,combined=fixture_members()
    foreign,self_row=members[PREFIXES[1]+'RECORD'].splitlines(keepends=True)
    members[PREFIXES[0]+'RECORD']+=foreign
    members[PREFIXES[1]+'RECORD']=self_row
    with pytest.raises(ValueError,match='distribution ownership'): verify_members(members,combined)


def test_artifact_custody_rechecks_bytes_after_initial_read(tmp_path,monkeypatch):
    from tools.q121_runtime import night168_installer as helper
    monkeypatch.setattr(helper,'SOURCE',tmp_path)
    artifact=tmp_path/'core.whl'; artifact.write_bytes(b'sealed')
    seal={'artifacts':{'wheel':{'path':str(artifact),'sha256':hashlib.sha256(b'sealed').hexdigest()}}}
    verify_artifact_custody(seal)
    artifact.write_bytes(b'changed')
    with pytest.raises(ValueError,match='artifact seal changed'): verify_artifact_custody(seal)


@pytest.mark.parametrize('claimed',(False,True))
def test_interrupted_sdist_preserves_bytes_and_never_moves_claimed_target(tmp_path,monkeypatch,claimed):
    from tools.q121_runtime import night168_installer as helper
    phase=tmp_path/'phase'; previous=phase/'attempt-001/night-n05-04'
    receipt=previous/'commands/install-sdist/receipt.json'; receipt.parent.mkdir(parents=True)
    receipt.write_bytes(b'failed')
    intent=previous/'install-sdist-logs/uv-install-intent.json'; intent.parent.mkdir()
    intent.write_bytes(b'interrupted')
    external=tmp_path/'external'; old=external/'sdist'; (old/'site').mkdir(parents=True)
    (old/'site/partial.py').write_bytes(b'partial bytes')
    if claimed: (old/'consumer-intent.json').write_bytes(b'claimed')
    lane=phase/'attempt-001/night-n05-06'; lane.mkdir()
    monkeypatch.setattr(helper.p,'PHASE',phase)
    monkeypatch.setattr(helper.p,'EXTERNAL',external)
    digest=helper.p.digest
    def sealed(path):
        if path==receipt: return '9f56596e227e4e5953ef212a385cf65a773658d2a4571654fde334e3bdcc03d3'
        if path==intent: return '00c51f5a6c2bbe32d17c72ac54140fbc2cb5ee25513b5ad2c718d71d732b8829'
        return digest(path)
    monkeypatch.setattr(helper.p,'digest',sealed)
    if claimed:
        with pytest.raises(ValueError,match='already claimed'): helper.preserve_interrupted_sdist(lane)
        assert (old/'site/partial.py').read_bytes()==b'partial bytes'
    else:
        helper.preserve_interrupted_sdist(lane)
        assert not old.exists()
        assert (lane/'interrupted-sdist-target/site/partial.py').read_bytes()==b'partial bytes'
        assert (lane/'interrupted-sdist-preserved.json').exists()
