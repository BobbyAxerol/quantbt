"""Fixed-bank basin, signed probe, utility and timeframe controls."""

from itertools import product

import pytest

from quantbt.diagnostics.geometry.regime import REGIME_ROBUSTNESS_SCHEMA, describe_regime_geometry
from quantbt.mode5.geometry.schema import EffectiveGeometry


METRIC = dict(direction="maximize", estimator="arithmetic_mean.v1", unit="decimal_return")
BASE = dict(bank_id="frozen-bank", ledger_snapshot_id="frozen-ledger", partition_id="frozen-partition", metric=METRIC)


def geometry():
    return EffectiveGeometry.from_ranges({"branch": ["adaptive","static"], "period": (2,24,1),
        "x": dict(kind="float",low=-1.,high=1.,active_if={"branch":"adaptive"}),
        "y": dict(kind="float",low=-1.,high=1.,active_if={"branch":"adaptive"})})


def resolved(g,x=0.,y=0.,branch="adaptive"):
    return g.resolve(dict(branch=branch,period=8,x=x,y=y))


def view(g, points, cell_values, *, design=None, probes=(), transfers=(), reference=None):
    indexed = {p.identity:p for p in points}
    ids = list(indexed)
    states = [dict(state=state,expected_ids=[state],
        cells=[dict(candidate_id=key,value=value,status="COMPARABLE",evaluation_id="eval:"+key,source_ref=key)
               if value is not None else dict(candidate_id=key,value=None,status="MISSING",
                                              evaluation_id="eval:"+key,source_ref=key)
               for key,value in zip(ids,observations,strict=True)])
        for state,observations in cell_values.items()]
    plan = dict(schema=REGIME_ROBUSTNESS_SCHEMA,binding=BASE,minimum_periods=1,rank_tolerance=0.,
        basin_floor=.65,basin_tolerance=1.,design=dict(revision="registered-design",
        weights=dict(zip(ids,design or [1/len(ids)]*len(ids),strict=True)),
        linkage_radius=.08,minimum_members=2),probes=list(probes),transfers=list(transfers),reference=reference)
    panel = dict(partition_id="frozen-partition",metric=METRIC,states=states)
    return describe_regime_geometry(panel,plan,bank_id="frozen-bank",ledger_snapshot_id="frozen-ledger",
        candidates=ids,work_budget=10000,geometry=g,points=indexed)


def test_design_weighted_overlap_medoid_and_empty_basin():
    g=geometry()
    points=(resolved(g),resolved(g,.1,.05),resolved(g,-.8),resolved(g,branch="static"))
    left,right,dry,loss=(.8,.7,-.1,.9),(.7,.1,.8,.1),(-.2,-.1,-.3,-.2),(-.4,-.1,-.2,-.3)
    out=view(g,points,dict(left=left,right=right,dry=dry,loss=loss),design=(.4,.2,.1,.3))
    read=out["robustness"]["weighted_design"]
    basin=read["basins"][0]
    assert basin["design_mass"]==pytest.approx(.9)
    assert len(basin["components"]) == 2
    for component in basin["components"]:
        assert component["medoid"] in component["members"]
    overlap=next(row for row in read["overlaps"] if (row["left"],row["right"])==("left","right"))
    assert overlap["weighted_jaccard"]==pytest.approx(.4)
    empty=next(row for row in read["overlaps"] if (row["left"],row["right"])==("dry","loss"))
    assert empty["weighted_jaccard"] is None and empty["reason"]=="NO_ADMISSIBLE_BASIN"


def test_signed_probes_identify_off_cloud_sensitivity_and_preserve_transfer_semantics():
    g=geometry()
    center=resolved(g)
    # Use the actual decoded normalized values to keep candidate digests exact.
    z1,z2=g.decode("x",.4),g.decode("x",.6)
    offsets=((z1,0.),(z2,0.),(0.,z1),(0.,z2),*product((z1,z2),repeat=2))
    local=tuple(resolved(g,x,y) for x,y in offsets)
    cloud=tuple(resolved(g,x) for x in (-.15,-.1,-.05,.05,.1,.15))
    points=(center,*local,*cloud)
    values=[]
    for point in points:
        x,y=(point.params[key] for key in ("x","y"))
        values.append(1+2*x+3*y+4*x*y-20*y*y)
    probes=(dict(center=center.identity,axes=["x","y"],radius=.1,cloud=[p.identity for p in cloud],
                 cloud_radius=.3,seed=9),)
    transfers=tuple(dict(candidate_id=center.identity,source_bar_ns=3600,target_bar_ns=bar,elapsed_axes=["period"],
                         transform=transform) for bar,transform in ((1800,None),(1800,"PRESERVE_ELAPSED_DURATION_V1"),
                                                                   (10800,"PRESERVE_ELAPSED_DURATION_V1")))
    reference=dict(id="registered-anchor",revision="1",states=["A","B"],weights=[.25,.75],
                   values=[5.,8.],alpha=.5,unit="decimal_return")
    output=view(g,points,dict(A=values,B=[value*.5 for value in values]),probes=probes,
                transfers=transfers,reference=reference)["robustness"]
    local,=output["probes"]
    assert local["covariance_status"]=="SCHEMA_ONLY_SINGULAR_CLOUD"
    assert local["contrasts"][0]["estimate"]["A"]==pytest.approx(4.)
    assert local["contrasts"][1]["estimate"]["A"]==pytest.approx(6.)
    assert local["contrasts"][2]["estimate"]["A"]==pytest.approx(16.)
    assert local["observed_max_downside"]["A"] > 1.
    assert output["transfers"][0]["reason"]=="EXPLICIT_ELAPSED_TRANSFORM_REQUIRED"
    assert output["transfers"][1]["target_effective"]["period"]==16
    assert output["transfers"][1]["transfer_id"] != center.identity
    assert output["transfers"][2]["reason"]=="EXACT_POSITIVE_BAR_COUNT_REQUIRED"
    origin=output["reference_utility"]["candidates"][0]
    assert origin["lower_tail"]["value"]==pytest.approx(.5)
    assert origin["regret"]["components"]==pytest.approx((4.,7.5))
    assert origin["regret"]["weighted_mean"]==pytest.approx(6.625)
    # Loss of retained observations leaves an explicit missing point without scoring it.
    shorter=tuple(p for p in points if p.identity!=resolved(g,0.,z1).identity)
    subset=[i for i,p in enumerate(points) if p in shorter]
    blocked=view(g,shorter,dict(A=[values[j] for j in subset],B=[values[j]*.5 for j in subset]),probes=probes)
    y=blocked["robustness"]["probes"][0]["contrasts"][1]
    assert y["estimate"]["A"] is None
    assert y["requests"][0]["status"]=="FEASIBLE_OUTSIDE_FROZEN_BANK"


def test_boundary_and_fixed_reference_keep_unobserved_state_visible():
    g=geometry()
    points=(resolved(g,-1.,0.),resolved(g,.5,0.))
    probe=dict(center=points[0].identity, axes=["x"], radius=.1, cloud=[], cloud_radius=.3, seed=9)
    ref=dict(id="reference",revision="1", states=["A","B"],weights=[.9,.1],
             values=[1.1,.2],alpha=.15,unit="decimal_return")
    result=view(g,points,dict(A=(1.,.4),B=(None,.2)),probes=(probe,),reference=ref)["robustness"]
    missing=result["reference_utility"]["candidates"][0]
    assert missing["status"]=="MISSING_FIXED_STATE" and missing["missing"]==["B"]
    local,=result["probes"]
    assert local["boundary_distance"]=={"x":0.}
    assert local["contrasts"][0]["requests"][0]["status"]=="INFEASIBLE_BOUNDARY"


def test_public_mixed_bank_keeps_independent_probe_and_transfer_when_one_point_is_missing(tmp_path):
    from examples.ri_research_panel import panel_inputs, seal_panel
    from quantbt.mode5.dossier.records import Record

    owner, rows, research, records = panel_inputs()
    missing = owner.geometry.resolve({"branch": "off", "window": 4}).identity
    candidates = [*records["bank"].data["candidate_ids"], missing]
    records["bank"] = Record.of(records["bank"].data | {"candidate_ids": candidates})
    prior_partition, prior_paths = records["partition"].data, records["paths"].data
    binding = prior_partition["binding"] | {"bank_id": records["bank"].identity}
    records["partition"] = Record.of(prior_partition | {"binding": binding})
    records["paths"] = Record.of(prior_paths | {"binding": binding, "partition_id": records["partition"].identity})
    seen = {row.point.identity:row.point for row in rows}
    assert [key for key in candidates if key not in seen] == [missing]
    center = seen[candidates[0]]
    assert "window" in center.active_names
    settings = dict(schema=REGIME_ROBUSTNESS_SCHEMA, minimum_periods=1,rank_tolerance=0.,
                    basin_floor=0.,basin_tolerance=.02,
                    design=dict(revision="declared-control",weights={key:1/len(candidates) for key in candidates},
                                linkage_radius=.2,minimum_members=2),
                    probes=[dict(center=key,axes=["window"],radius=.2,cloud=[],cloud_radius=.3,seed=1)
                            for key in (center.identity,missing)],
                    transfers=[dict(candidate_id=center.identity,source_bar_ns=10,target_bar_ns=5,
                                    elapsed_axes=["window"],transform=None)],reference=None,
                    binding=dict(bank_id=records["bank"].identity,partition_id=records["partition"].identity,
                                 ledger_snapshot_id=records["ledger"].data["snapshot_id"],metric=records["paths"].data["metric"]))
    planned = records | dict(geometry=Record.of(settings))
    result = owner.qualify_regime_panel(rows, **seal_panel(tmp_path/"trial-bank",owner,research,planned,
          clocks={"geometry":(10,16,22)})).data
    parts = result["geometry"]["robustness"]
    assert parts["status"]=="PARTIAL_POINT_EVIDENCE" and parts["missing_candidates"]==[missing]
    assert parts["probes"][0]["center_id"]==center.identity
    assert parts["probes"][1]["status"]=="CENTER_POINT_EVIDENCE_MISSING"
    assert parts["transfers"][0]["reason"]=="EXPLICIT_ELAPSED_TRANSFORM_REQUIRED"
    assert result["coverage"]["status_counts"]=={"COMPLETE":5,"PRUNED":1,"FAILED":1}
