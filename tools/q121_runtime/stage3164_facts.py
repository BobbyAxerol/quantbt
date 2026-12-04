"""Immutable retained calendar facts; no download or execution-price inference."""
from dataclasses import asdict, dataclass
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType

from .family164_deribit import chart
from .spot164_facts import Bar, HOUR, MS

PARENT=Path('.maturin/q121-16-4/attempt-001')
NAMES=('ETH_USDC-25SEP26','ETH_USDC-25DEC26')
MANIFEST_SHA='1b819fe6cc06a07de1edb092b7a0b5441a3b80b52b1199b3242f11bc9221a9d4'
READBACK_SHA='45b8fd2e3a5d50f6c5c6afcca495f25413fa77987fbbb752cb3ed10788621b4e'


def digest(raw):return sha256(raw).hexdigest()


@dataclass(frozen=True,slots=True)
class DatedDefinition:
    name: str
    listed_at: int
    expires_at: int
    quantity: str='0.001'
    tick: str='0.25'
    multiplier: str='1'

    def __post_init__(self):
        if (self.name not in NAMES or type(self.listed_at) is not int
            or type(self.expires_at) is not int or not 0<self.listed_at<self.expires_at
            or (self.quantity,self.tick,self.multiplier)!=('0.001','0.25','1')):
            raise ValueError('exact linear ETH/USDC dated definition required')


@dataclass(frozen=True,slots=True)
class CalendarView:
    cutoff: int
    available_at: int
    rows: tuple


@dataclass(frozen=True,slots=True,init=False)
class CalendarMarket:
    definitions: tuple
    rows: object
    pins: tuple
    identity: str

    def __init__(self,definitions,series,pins=()):
        definitions=tuple(definitions)
        if (any(type(d) is not DatedDefinition for d in definitions)
            or tuple(d.name for d in definitions)!=NAMES or definitions[0].expires_at>=definitions[1].expires_at):
            raise ValueError('registered near/far chronology required')
        values={}
        for definition,rows in zip(definitions,series,strict=True):
            rows=tuple(rows)
            if not rows or any(type(b) is not Bar for b in rows):raise TypeError('immutable calendar Bar rows required')
            if any(b.opened_at<=a.opened_at for a,b in zip(rows,rows[1:])):raise ValueError('unique chronological calendar rows required')
            if any(not definition.listed_at<=b.opened_at<definition.expires_at for b in rows):
                raise ValueError('calendar row outside actual listing/expiry')
            values[definition.name]=MappingProxyType({b.opened_at:b for b in rows})
        pins=tuple(sorted(tuple(p) for p in pins))
        raw=dict(definitions=[asdict(d) for d in definitions],pins=pins,
            rows=[(name,[asdict(b) for b in rows.values()]) for name,rows in values.items()])
        object.__setattr__(self,'definitions',definitions)
        object.__setattr__(self,'rows',MappingProxyType(values))
        object.__setattr__(self,'pins',pins)
        object.__setattr__(self,'identity',digest(json.dumps(raw,sort_keys=True,separators=(',',':')).encode()))

    def bar(self,name,opened_at):
        try:return self.rows[name][opened_at]
        except KeyError as error:raise ValueError('exact dated source row missing; no backfill or substituted contract') from error

    def view(self,cutoff):
        if type(cutoff) is not int or cutoff%HOUR!=MS:raise ValueError('completed UTC-hour plus one ms required')
        prior=cutoff//HOUR*HOUR-HOUR
        available=prior+HOUR+MS
        if any(prior+HOUR>=d.expires_at for d in self.definitions):
            raise ValueError('pre-expiry decision cannot consume at/post-expiry close')
        rows=tuple((name,b.opened_at,b.closing,b.source_row,b.row_hash)
            for name in NAMES for b in (self.bar(name,prior),))
        view=CalendarView(cutoff,available,rows)
        return view,digest(json.dumps(asdict(view),sort_keys=True,separators=(',',':')).encode())


def _regular(root,name,sha,maximum):
    path=root/name
    if path.is_symlink() or path.resolve()!=path or not path.is_file() or path.stat().st_size>maximum:
        raise ValueError('bounded regular retained source required')
    raw=path.read_bytes()
    if digest(raw)!=sha:raise ValueError('retained source custody mismatch')
    return raw


def load_calendar(root):
    root=Path(root)
    receipt_path=PARENT/'collection-readback-01/receipt.json'
    manifest_path=PARENT/'collection-readback-01/sources.json'
    receipt=json.loads(_regular(root,receipt_path,READBACK_SHA,512*1024))
    manifest=json.loads(_regular(root,manifest_path,MANIFEST_SHA,512*1024))
    if receipt.get('status')!='PASS_SOURCE_SCOPE_ONLY' or receipt.get('manifest_sha256')!=MANIFEST_SHA:
        raise ValueError('original calendar source readback required')
    inherited=receipt['protected_pins'];pins={str(receipt_path):READBACK_SHA,str(manifest_path):MANIFEST_SHA}
    definitions=[];series=[]
    groups=(('discovery-02','receipt.json','future-sep-metadata','future-sep-chart'),
            ('collection-02','collection.json','far-dec-definition','far-dec-during-sep'))
    for name,(folder,catalog_name,metadata_name,chart_name) in zip(NAMES,groups,strict=True):
        catalog_path=PARENT/folder/catalog_name
        catalog_raw=_regular(root,catalog_path,inherited[str(catalog_path)],512*1024)
        catalog=json.loads(catalog_raw);pins[str(catalog_path)]=digest(catalog_raw)
        payloads={};records={}
        for identifier in (metadata_name,chart_name):
            rows=[row for row in catalog['objects'] if row['id']==identifier]
            if len(rows)!=1:raise ValueError('unique retained calendar object required')
            record=rows[0]
            for suffix in ('.body','.json'):
                path=PARENT/folder/(identifier+suffix)
                raw=_regular(root,path,inherited[str(path)],512*1024);pins[str(path)]=digest(raw)
                if suffix=='.body':
                    if digest(raw)!=record['body_sha256'] or len(raw)!=record['body_bytes']:
                        raise ValueError('calendar body/receipt size or digest differs')
                    envelope=json.loads(raw,parse_float=Decimal)
                    if 'error' in envelope or envelope.get('testnet') is True:raise ValueError('successful production source envelope required')
                    payloads[identifier]=envelope['result']
                elif json.loads(raw)!=record:raise ValueError('calendar individual record differs from catalog')
            records[identifier]=record
        meta=payloads[metadata_name]
        if (meta['instrument_name']!=name or meta['kind']!='future' or meta['instrument_type']!='linear'
            or meta['base_currency']!='ETH' or meta['quote_currency']!=meta['settlement_currency']
            or meta['settlement_currency']!='USDC' or meta['price_index']!='eth_usdc'
            or Decimal(str(meta['contract_size']))!=Decimal('0.001')
            or Decimal(str(meta['min_trade_amount']))!=Decimal('0.001')
            or Decimal(str(meta['tick_size']))!=Decimal('0.25') or meta['tick_size_steps']):
            raise ValueError('actual dated product units/convention differ')
        for field in ('creation_timestamp','expiration_timestamp'):
            if type(meta[field]) is not int:raise ValueError('integer source product clock required')
        definition=DatedDefinition(name,meta['creation_timestamp']*MS,meta['expiration_timestamp']*MS)
        if manifest['definitions'][name]['expiration_timestamp']!=meta['expiration_timestamp']:
            raise ValueError('manifest/definition expiry differs')
        data=payloads[chart_name];checked=chart(records[chart_name],data,meta)
        if checked.get('status')!='SOURCE_CHECKED_NOT_FINANCIAL_ADMITTED':raise ValueError('admitted source rows absent')
        bars=[]
        for i in checked['eligible_source_rows']:
            if type(data['ticks'][i]) is not int:
                raise ValueError('integer source candle clock required; no coercion')
            row=[data[k][i] for k in ('ticks','open','high','low','close','volume')]
            raw=json.dumps(row,default=str,separators=(',',':')).encode()
            bars.append(Bar(data['ticks'][i]*MS,str(data['open'][i]),str(data['close'][i]),i,digest(raw)))
        definitions.append(definition);series.append(tuple(bars))
    return CalendarMarket(definitions,series,pins.items())
