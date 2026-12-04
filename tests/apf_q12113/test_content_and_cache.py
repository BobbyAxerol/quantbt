from copy import deepcopy
from dataclasses import asdict

import pytest

from quantbt.diagnostics.apf import (EvidenceBundle,EvidenceError,InMemoryEvidenceSource,
                                    QuantBTDiagnostics,ResolverEvidenceSource,EvidenceConflict)
from quantbt.mode5.dossier.records import Record

from .fixtures import YEAR,bundle,flow,flow_manifest,manifest,plan,reseal


def test_manifest_pin_rejects_semantic_table_tampering_and_resolver_relabel():
    original = bundle()
    d = original.record.data
    d["tables"]["economic_path"][-1]["equity"] = 80.
    with pytest.raises(EvidenceError,match="digest"):
        EvidenceBundle(Record.of(d))
    with pytest.raises(EvidenceError,match="digest"):
        EvidenceBundle.from_frames(d["manifest"],**d["tables"])
    changed = reseal(d)
    class Resolver:
        def manifests(self):
            return (original.manifest,)
        def resolve(self,key):
            return changed
    with pytest.raises(EvidenceConflict):
        ResolverEvidenceSource(Resolver()).catalog(YEAR).snapshot((original.manifest.key,))


def test_immutable_payload_fast_identity_and_export_match_canonical_record():
    original = bundle()
    assert original.identity == original.record.identity
    assert original.manifest.identity == original.manifest.record.identity
    r = QuantBTDiagnostics(InMemoryEvidenceSource((original,))).apf(runs=(original.manifest.key,),plan=plan())
    assert r.identity == r.record.identity
    assert r.to_json() == Record.of(r.to_dict()).payload


def revised(meta):
    result = deepcopy(meta)
    result.pop("table_digest",None)
    result["key"]["revision"] = "2"
    result["supersedes"] = meta["key"]
    result["observation_status"] = "reconciled_revision"
    result["clock"]["available_at_ns"] = YEAR+1
    return result


def test_flow_correction_misses_cache_under_exact_same_plan_and_keeps_old_result():
    m = flow_manifest()
    old = bundle((100.,165.),meta=m,cashflows=[flow(YEAR//2,50.,100.,150.)])
    m2 = revised(m)
    m2["source_revisions"][-1]["revision"] = "2"
    corrected = flow(YEAR//2,60.,100.,160.)
    corrected["revision"] = "2"
    new = bundle((100.,165.),meta=m2,cashflows=[corrected])
    s = QuantBTDiagnostics(InMemoryEvidenceSource((old,)))
    p = plan(asof_ns=YEAR+1)
    first = s.apf(runs=(old.manifest.key,),plan=p)
    s.source = InMemoryEvidenceSource((new,))
    second = s.apf(runs=(new.manifest.key,),plan=p)
    assert s.work["normalizations"] == 2
    assert first.to_dict()["series"][0]["panel"]["metrics"]["total_return"]["value"] == pytest.approx(.1)
    assert second.to_dict()["series"][0]["panel"]["metrics"]["total_return"]["value"] == pytest.approx(.03125)


def test_fx_correction_misses_cache_without_future_join():
    m = manifest(currency="USDT")
    m["source_revisions"].append(dict(source_id="fx",revision="1",kind="fx",depends_on=[],independent=True))
    fx = [dict(time_ns=t,available_at_ns=t,native_currency="USDT",reporting_currency="USD",rate=1.,
               max_age_ns=0,source_id="fx",revision="1") for t in (0,YEAR)]
    old = bundle((100.,100.),meta=m,fx=fx)
    m2 = revised(m)
    m2["source_revisions"][-1]["revision"] = "2"
    updated = deepcopy(fx)
    for row in updated:
        row["revision"] = "2"
    updated[-1].update(rate=.9,available_at_ns=YEAR+1)
    d = bundle((100.,100.),meta=m2,fx=updated).record.data
    d["tables"]["economic_path"][-1]["available_at_ns"] = YEAR+1
    new = reseal(d)
    s = QuantBTDiagnostics(InMemoryEvidenceSource((old,)))
    p = plan(asof_ns=YEAR+1)
    a = s.apf(runs=(old.manifest.key,),plan=p)
    s.source = InMemoryEvidenceSource((new,))
    b = s.apf(runs=(new.manifest.key,),plan=p)
    assert s.work["normalizations"] == 2
    assert a.to_dict()["series"][0]["panel"]["metrics"]["total_return"]["value"] == 0
    assert b.to_dict()["series"][0]["panel"]["metrics"]["total_return"]["value"] == pytest.approx(-.1)
