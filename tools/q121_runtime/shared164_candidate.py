"""Restore only the qualified pending-dust wheel into a new approved target."""
from __future__ import annotations

import base64
import csv
from email.parser import Parser
import hashlib
import io
from pathlib import Path
import zipfile

from . import shared164_guard as owner
from .dust164_candidate import build_identity


def verified_members(wheel):
    with zipfile.ZipFile(wheel) as archive:
        infos=archive.infolist()
        if len({i.filename for i in infos})!=len(infos) or sum(i.file_size for i in infos)>64*1024**2:
            raise ValueError('duplicate/oversized wheel')
        for i in infos:
            p=Path(i.filename)
            if p.is_absolute() or '..' in p.parts or (i.external_attr>>16)&0o170000==0o120000:
                raise ValueError('unsafe wheel member')
        members={i.filename:archive.read(i) for i in infos if not i.is_dir()}
    records=[n for n in members if n.endswith('.dist-info/RECORD')]
    metadata=[n for n in members if n.endswith('.dist-info/METADATA')]
    if len(records)!=1 or len(metadata)!=1:raise ValueError('one RECORD/METADATA required')
    meta=Parser().parsestr(members[metadata[0]].decode())
    if meta['Name'].replace('_','-')!='quantbt-native' or meta['Version']!='0.4.4':
        raise ValueError('wrong native version')
    seen=set()
    for name,hashed,length in csv.reader(io.StringIO(members[records[0]].decode())):
        if name in seen or name not in members:raise ValueError('duplicate/unknown RECORD row')
        seen.add(name)
        if name==records[0]:
            if hashed or length:raise ValueError('invalid RECORD self row')
        elif (hashed!='sha256='+base64.urlsafe_b64encode(hashlib.sha256(members[name]).digest()).decode().rstrip('=')
              or int(length)!=len(members[name])):
            raise ValueError('RECORD hash/length mismatch')
    if seen!=set(members):raise ValueError('unrecorded wheel member')
    return members


def verify(grant,pins,*,staged,runtime=owner):
    owner=runtime
    q,root=owner.q,owner.ROOT
    candidate_path=root/grant['native_candidate'];spec=owner.shared.read_json(candidate_path)
    build_identity(root/spec['build_receipt'])
    final_path=root/grant['native_qualification'];final=owner.shared.read_json(final_path)
    if (final.get('status')!='PASS_LOCAL_PENDING_DUST_NATIVE_AND_CLEANUP_NOT_MARKET_OR_RELEASE'
        or final.get('candidate')!=spec or final.get('historical_market_pilot_intents')!=5
        or final.get('new_market_pilot_intents')!=0 or final.get('failed')!=0 or final.get('skipped')!=0):
        raise ValueError('exact local native qualification required')
    regression=owner.PARENT/'pending-dust-native/commands/native-domain-regression-01'
    receipt=owner.shared.read_json(regression/'receipt.json')
    source_path=regression/'source-pins.json';qualified=owner.shared.read_json(source_path)
    qualified={k:v for k,v in qualified.items() if k.startswith(('src/','rust/'))}
    current={k:v for k,v in pins.items() if k.startswith(('src/','rust/'))}
    code_suffixes={'.py','.pyi','.rs','.toml','.lock','.c','.h','.so'}
    additional_code={k for k in current if k not in qualified and Path(k).suffix in code_suffixes}
    if (not qualified or any(current.get(k)!=v for k,v in qualified.items()) or additional_code
        or receipt.get('status')!='PASS'
        or receipt.get('source_unchanged') is not True
        or receipt.get('source_pins_sha256')!=q.digest(source_path)):
        raise ValueError('qualified production core/Rust changed; transport is bound separately')
    wheel=owner.shared.safe_path(root/spec['wheel'])
    if (wheel.parent!=owner.PARENT/'native-wheel-pending-dust'
        or q.digest(wheel)!=grant['native_wheel_sha256'] or spec['wheel_sha256']!=grant['native_wheel_sha256']
        or spec.get('build_role')!='NON_PROFILING_LOCAL_CANDIDATE' or spec.get('site_packages_modified') is not False
        or [v for k,v in spec['files'].items() if k.endswith('.so')]!=[grant['native_extension_sha256']]):
        raise ValueError('wrong qualified native artifact')
    if staged:
        files={str(p.relative_to(owner.TARGET)):q.digest(owner.shared.safe_path(p))
               for p in owner.TARGET.rglob('*') if p.is_file()}
        if files!=spec['files']:raise ValueError('exact restored member set required; no fallback')
    return dict(candidate_sha256=q.digest(candidate_path),wheel_sha256=q.digest(wheel),
        qualification_sha256=q.digest(final_path))


def restore(*,runtime=owner):
    owner=runtime
    grant=owner.validate_grant(owner.shared.read_json(owner.ADMISSION))
    before=verify(grant,owner.source_pins(),staged=False,runtime=owner)
    spec=owner.shared.read_json(owner.ROOT/grant['native_candidate'])
    if owner.TARGET.exists() or owner.TARGET.is_symlink():raise ValueError('no overwrite/restoration retry')
    members=verified_members(owner.ROOT/spec['wheel'])
    selected={n:v for n,v in members.items() if Path(n).parts[0]=='_quantbt_native'}
    if {n:hashlib.sha256(v).hexdigest() for n,v in selected.items()}!=spec['files']:
        raise ValueError('candidate/RECORD member set differs')
    owner.TARGET.mkdir(parents=True,exist_ok=False)
    for name,raw in selected.items():
        path=owner.TARGET/name;path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:stream.write(raw)
    if verify(grant,owner.source_pins(),staged=True,runtime=owner)!=before:raise ValueError('restore identity changed')
    return before
