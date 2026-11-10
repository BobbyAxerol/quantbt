"""Additive exact native-product sidecar; historical campaign packets unchanged."""
import io
from pathlib import Path

import numpy as np

from . import campaign164_packet as base,campaign164_store as store

ARRAYS=('account_ids','account_nav','account_nav_valid','position_posting_keys','position_posting_lots',
    'position_posting_basis','reservation_metadata_u64','reservation_resources','liquidity_counts','carry_liquidity',
    'product_trace_metadata','product_trace_basis','product_pending_claims','product_basis_keys','product_trade_basis',
    'product_risk_metadata','product_risk_values','product_risk_valid','product_profile_metadata','product_profile_strike',
    'product_scenario_ids','product_scenario_values','product_scenario_valid','risk_unit_keys','risk_unit_values','risk_unit_valid')
FIELDS=('schema_version','collateral_adjusted_value','accepted_operations','duplicate_operations','posting_count',
    'audit_posting_rows','last_committed_operation','valuation_issues','risk_discrepancies','carry_visited',
    'carry_observations','product_status','product_risk_as_of','product_risk_event_id','product_risk_base_nav',
    'withdrawable_status','available_margin_status')
NAME='stage3-native-extra.json'


def write_packet(output,result,*,store_dir,entry,policy,max_store_bytes=32*1024**2):
    native=result.native
    if any(np.ma.isMaskedArray(getattr(native,n)) for n in ARRAYS):
        raise ValueError('masked extra native buffers cannot be serialized losslessly')
    base.write_packet(output,result,store_dir=store_dir,entry=entry,policy=policy,max_store_bytes=max_store_bytes)
    arrays={'native__'+n:np.asarray(getattr(native,n)) for n in ARRAYS}
    for array in arrays.values():
        base._spec(array.dtype.str,array.shape,bool(array.flags.f_contiguous and not array.flags.c_contiguous))
    if sum(a.nbytes for a in arrays.values())>2*1024**2:raise ValueError('extra native buffers exceed admitted2MiB')
    with base._BoundedArchive() as stream:
        np.savez_compressed(stream,**arrays);raw=stream.getvalue()
    specs=base._inspect_npz(raw)
    header={n:getattr(native,n) for n in FIELDS}
    header['risk_summary']=native.risk_summary()
    # This lane requests order initial risk only, not an overall risk report.
    if header['risk_summary'] is not None:raise ValueError('unregistered overall financial risk output')
    refs=store.BlobStore(store_dir,max_store_bytes=max_store_bytes).put_many({
        'arrays':(raw,'gzip+npz'),'header':(store.json_bytes(header),'gzip')})
    manifest=dict(schema='quantbt.q121164.stage3.native_extra.v1',store=str(store.absolute(store_dir)),
        blobs=refs,arrays=specs,legacy_reservation_view='UNSIGNED_CANONICAL_IDS_PRESERVED_SIGNED_ALIAS_NOT_REQUIRED')
    store.write_file(store.absolute(output),NAME,store.json_bytes(manifest))


def read_extra(output):
    output=store.absolute(output)
    manifest=store.json_object(store.read_file(output,NAME,64*1024))
    if (set(manifest)!={'schema','store','blobs','arrays','legacy_reservation_view'}
        or manifest['schema']!='quantbt.q121164.stage3.native_extra.v1'
        or set(manifest['blobs'])!={'arrays','header'}):raise ValueError('complete extra sidecar required')
    if (manifest['blobs']['arrays']['raw_bytes']>4*1024**2
        or manifest['blobs']['header']['raw_bytes']>64*1024):raise ValueError('bounded extra payloads required')
    raw=store.get_blob(store.absolute(manifest['store']),manifest['blobs']['arrays'],'arrays')
    specs=base._inspect_npz(raw)
    if specs!=manifest['arrays'] or set(specs)!={'native__'+n for n in ARRAYS}:raise ValueError('extra array roster/schema differs')
    if sum(np.dtype(s['dtype']).itemsize*int(np.prod(s['shape'],dtype=object)) for s in specs.values())>2*1024**2:
        raise ValueError('extra decoded size exceeds budget')
    header=store.json_object(store.get_blob(store.absolute(manifest['store']),manifest['blobs']['header'],'header'))
    if set(header)!=set(FIELDS)|{'risk_summary'} or header['risk_summary'] is not None:
        raise ValueError('extra header roster differs')
    with np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=base.MAX_NPY_HEADER) as archive:
        arrays={name.split('__',1)[1]:archive[name] for name in archive.files}
    return manifest,header,arrays


def read_packet(output):
    result=base.read_packet(output);manifest,header,arrays=read_extra(output)
    for n,value in header.items():
        if n!='risk_summary':setattr(result.native,n,value)
    for n,value in arrays.items():setattr(result.native,n,value)
    return result
