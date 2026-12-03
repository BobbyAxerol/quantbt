"""Committed-dispatch goldens and cold saved-packet mutations, zero accounts."""
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tests.tools.u04_u07_literal import literal
from tools.q121_runtime.pilot164 import successor as c
from tools.q121_runtime.pilot164.committed_dispatch import CommittedFillBoundary
from tools.q121_runtime.pilot164.oracle import audit, _need
from tools.q121_runtime.pilot164.packet import read_packet
from tools.q121_runtime.pilot164 import recovery

ORDER = 2 << 56


def boundary():
    b=CommittedFillBoundary(402,True,_need)
    assert not b.observe(1,ORDER,{402},(1,1,1,1))
    assert not b.observe(1,402,{402},(2,2,2,2))
    return b


def test_opportunity_is_not_fill_and_generated_ids_are_not_hardcoded():
    for start in (0,13,897):
        b=CommittedFillBoundary(402,True,_need)
        b.observe(1,ORDER+start,{402},(1,1,1,1))
        assert not b.observe(1,402,{402},(2,2,2,2))
        assert b.observe(1,ORDER+start+1,{402},(2,2,2,2))
        b.finish()


@pytest.mark.parametrize("kind,event,clocks",[
    (1,ORDER+2,(2,2,2,2)),(1,ORDER,(2,2,2,2)),
    (1,ORDER+1,(3,3,3,3)),(4,0,(2,2,2,2)),(5,0,(3,3,3,3))])
def test_missing_duplicate_reordered_or_late_match_cannot_pass(kind,event,clocks):
    with pytest.raises(ValueError):boundary().observe(kind,event,{402},clocks)


def saved():
    path=recovery.prior_packet(c);binding=json.loads((path.parent/"binding.json").read_text())
    case=c.cases()[c.SELECTED[0]][0]
    return case,read_packet(path.parent,store_root=path.parents[2]/"blobs",binding=binding)


def rewrite_history(result,sequence,state_sources=None):
    old=result.observation_history.buffers
    source=sequence if state_sources is None else state_sources
    out={}
    for name in ("clocks","identities","kinds","flow_counts"):
        out[name]=old[name][sequence].copy()
    for name in ("nav","valid"):
        out[name]=old[name][source].copy()
    for prefix,fields in {
        "wallet":("wallet_keys","wallet_counts"),
        "position":("position_keys","position_lots","position_basis","position_value","position_valid"),
        "account":("account_ids","account_nav","account_valid"),
        "price":("price_keys","price_clocks","price_values","price_revisions"),
    }.items():
        offsets=old[prefix+"_offsets"];pieces={n:[] for n in fields};new_offsets=[0]
        for i in source:
            a,b=map(int,offsets[i:i+2])
            for name in fields:pieces[name].append(old[name][a:b])
            new_offsets.append(new_offsets[-1]+b-a)
        out[prefix+"_offsets"]=np.array(new_offsets,dtype=old[prefix+"_offsets"].dtype)
        for name in fields:out[name]=np.concatenate(pieces[name],axis=0)
    header=dict(result.observation_history.header)
    header["issues"]=[header["issues"][i] for i in source]
    result.observation_history=NS(buffers=out,header=header)


def test_full_saved_u04_packet_passes_without_account_rerun():
    case,result=saved();report=audit(case,result)
    assert report["status"]=="PASS" and report["snapshots_checked"]==12
    assert report["terminal_position_lots"]==-1 and report["nav"]=="20"


@pytest.fixture
def modeled_u04():
    case, result = literal("U04-cash-20")
    report = audit(case, result)
    assert report["status"] == "PASS"
    assert report["terminal_position_lots"] == -1 and report["nav"] == "20"
    return case, result


@pytest.mark.parametrize("mutation",["early","late","missing-commit","duplicate-commit","missing-opportunity"])
def test_consistent_history_rewrites_do_not_hide_missing_or_early_commits(mutation, modeled_u04):
    case, result = modeled_u04
    b = result.observation_history.buffers
    ids=b["identities"].reshape(-1,3)[:,0].tolist()
    opportunity=ids.index(402)
    # The committed row is joined by the position transition, not a pinned generated ID.
    offsets=b["position_offsets"].tolist()
    commit=next(i for i in range(opportunity+1,len(ids)) if offsets[i+1]>offsets[i])
    sequence=list(range(len(ids)));states=sequence.copy()
    if mutation=="early":states[opportunity]=commit
    elif mutation=="late":states[commit]=opportunity
    elif mutation=="missing-commit":sequence.remove(commit);states=sequence.copy()
    elif mutation=="duplicate-commit":sequence.insert(commit,commit);states=sequence.copy()
    else:sequence.remove(opportunity);states=sequence.copy()
    rewrite_history(result,sequence,states)
    with pytest.raises(ValueError):audit(case,result)


def test_correct_terminal_does_not_excuse_bad_fill_posting(modeled_u04):
    case, result = modeled_u04
    result.native.posting_counts = result.native.posting_counts.copy()
    result.native.posting_counts[-1]+=1
    with pytest.raises(ValueError):audit(case,result)


def test_recovery_keeps_spent_slot_failure_and_prior_cost():
    assert c.RECOVERY and c.MAX_CALLS==3 and c.INTENT_COUNT_BEFORE==59
    assert c.SELECTED[0] not in c.FINANCIAL_SELECTED
    assert recovery.prior_packet(c).is_file()
    assert c.PRIOR_CHARGE==58.929098876193166
    with pytest.raises(ValueError,match="order/cap/spent"):
        c.require_case(c.SELECTED[0])


def test_recovery_init_dispatch_does_not_shadow_module_owner(monkeypatch):
    monkeypatch.setattr(c, "RECOVERY", True)
    monkeypatch.setattr(recovery,"init",lambda owner:owner)
    assert c.init() is c


def test_worker_checks_financial_roster_before_import(tmp_path,monkeypatch):
    from tools.q121_runtime.pilot164 import worker
    def deny():raise ValueError("staging sentinel before native")
    owner=NS(ROOT=c.ROOT,LANE=tmp_path,SELECTED=c.SELECTED,FINANCIAL_SELECTED=c.FINANCIAL_SELECTED,
        RECOVERY=True,require_gate=lambda role:None,require_case=lambda key:None,
        resources=lambda **kwargs:{},verify_staging=deny)
    monkeypatch.setattr(worker,"require_core_origin",lambda **kwargs:"checked-source")
    with pytest.raises(ValueError,match="staging sentinel"):
        worker.finance(c.FINANCIAL_SELECTED[0],tmp_path/"output",owner=owner)
    assert not list(tmp_path.rglob("native-session-intents/*.json"))
