"""Synthetic file/reservation protocol only, never actual checkpoint bytes."""
from pathlib import Path
import hashlib

import pytest

from tools.q121_runtime import checkpoint165_read as protocol
from tools.q121_runtime.checkpoint165_metadata import _stat


def fixture(tmp_path):
    root=tmp_path/'synthetic'; root.mkdir()
    output=tmp_path/'journal'; output.mkdir()
    path=root/'payload.blob'; path.write_bytes(b'synthetic gzip bytes not decoded here')
    ident=_stat(root,path.name,path.stat().st_size)
    return root,output,path,ident,hashlib.sha256(path.read_bytes()).hexdigest()


def test_missing_reservation_never_opens_source(tmp_path,monkeypatch):
    root,output,path,ident,sha=fixture(tmp_path)
    def forbidden(*args,**kwargs): raise AssertionError('source opened without reservation')
    monkeypatch.setattr(protocol,'read_file',forbidden)
    with pytest.raises(FileNotFoundError): protocol.read_once(root,output,path.name,ident,sha,0)


def test_durable_intent_precedes_open_and_no_retry_after_success(tmp_path,monkeypatch):
    root,output,path,ident,sha=fixture(tmp_path); protocol.reserve(output,'a'*64)
    original=protocol.read_file
    def checked(*args):
        assert (output/'reservation.json').is_file() and (output/'open-intent-0000.json').is_file()
        assert protocol.load(output/'reservation.json')['cumulative_upper_debit']==1_823_722_057
        return original(*args)
    monkeypatch.setattr(protocol,'read_file',checked)
    assert protocol.read_once(root,output,path.name,ident,sha,0)==path.read_bytes()
    assert (output/'open-complete-0000.json').is_file()
    with pytest.raises(ValueError,match='ORDER_OR_NO_RETRY'): protocol.read_once(root,output,path.name,ident,sha,0)


@pytest.mark.parametrize('damage',['bytes','stat','alias'])
def test_failed_open_retains_intent_and_full_reservation(tmp_path,damage):
    root,output,path,ident,sha=fixture(tmp_path); protocol.reserve(output,'a'*64)
    if damage=='bytes': sha='f'*64
    elif damage=='stat': ident=list(ident); ident[2]+=1
    else:
        alias=root/'alias.blob'; alias.symlink_to(path); path=alias
    with pytest.raises(ValueError): protocol.read_once(root,output,path.name,ident,sha,0)
    assert (output/'open-intent-0000.json').is_file() and not (output/'open-complete-0000.json').exists()
    assert protocol.load(output/'reservation.json')['expanded_reservation_bytes']==16*1024**2
    with pytest.raises(ValueError,match='ORDER_OR_NO_RETRY'): protocol.read_once(root,output,path.name,ident,sha,0)


def test_reservation_is_create_only(tmp_path):
    output=tmp_path/'journal'; protocol.reserve(output,'a'*64)
    with pytest.raises(FileExistsError): protocol.reserve(output,'a'*64)


@pytest.mark.parametrize('index',[-1,True,4,99])
def test_unadmitted_indices_reject_before_source_open(tmp_path,index,monkeypatch):
    root,output,path,ident,sha=fixture(tmp_path); protocol.reserve(output,'a'*64)
    def forbidden(*args,**kwargs): raise AssertionError('source opened before index gate')
    monkeypatch.setattr(protocol,'read_file',forbidden)
    with pytest.raises(ValueError,match='RESERVATION_REQUIRED'): protocol.read_once(root,output,path.name,ident,sha,index)


def test_four_opens_are_bounded_and_out_of_order_is_not_allowed(tmp_path):
    root,output,path,ident,sha=fixture(tmp_path); protocol.reserve(output,'a'*64)
    with pytest.raises(ValueError,match='ORDER_OR_NO_RETRY'): protocol.read_once(root,output,path.name,ident,sha,1)
    for i in range(4): protocol.read_once(root,output,path.name,ident,sha,i)
    assert len(tuple(output.glob('open-intent-*.json')))==4
    with pytest.raises(ValueError,match='RESERVATION_REQUIRED'): protocol.read_once(root,output,path.name,ident,sha,4)
