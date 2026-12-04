"""Source-only opt-in/dispatch wiring; no native, fork or financial execution."""
from contextlib import contextmanager
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import pytest

from .test_reactive_wfo_capture_wiring import wiring, source_owner, runtime_fixture
from .test_reactive_native_work import cold

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def calendar(wiring, monkeypatch):
    package=wiring.cold.package
    for suffix,path in (
        (".optimization.reactive_reducer_work","optimization/reactive_reducer_work.py"),
        (".optimization.reactive_scoring_calendar","optimization/reactive_scoring_calendar.py"),
        (".backends.reactive_process_scoring","backends/reactive_process_scoring.py"),
        (".backends.reactive_process_calendar","backends/reactive_process_calendar.py"),
        (".optimization.reactive_scoring_capture","optimization/reactive_scoring_capture.py"),
        (".optimization.reactive_calendar_source","optimization/reactive_calendar_source.py"),
    ):
        name=package+suffix
        if name in sys.modules:continue
        spec=importlib.util.spec_from_file_location(name,ROOT/"src/quantbt"/path)
        module=importlib.util.module_from_spec(spec);monkeypatch.setitem(sys.modules,name,module);spec.loader.exec_module(module)
    return wiring


@pytest.mark.parametrize("value",[None,0,1,"true",[],{}])
def test_calendar_flag_is_exact_bool_before_owner_creation(calendar,value):
    with pytest.raises(TypeError,match="reactive_calendar"):
        with source_owner(calendar,reactive_scoring=True,reactive_calendar=value):
            pytest.fail("invalid calendar flag entered")


def test_calendar_requires_scoring_and_leaves_disabled_snapshots_unchanged(calendar):
    with pytest.raises(TypeError,match="enabled reactive_scoring"):
        with source_owner(calendar,reactive_calendar=True):pytest.fail("missing reducer entered")
    with source_owner(calendar) as capture:
        assert capture.reactive_scoring_snapshot() is None
        assert capture.reactive_calendar_snapshot() is None
    assert "calendar" not in capture.reactive_snapshot().metadata()


def test_empty_opt_in_snapshot_is_separate_and_closed(calendar):
    with source_owner(calendar,reactive_scoring=True,reactive_calendar=True) as capture:
        snapshot=capture.reactive_calendar_snapshot()
        assert snapshot.records==() and not snapshot.capture_closed
    assert capture.reactive_calendar_snapshot().capture_closed
    assert capture.reactive_scoring_snapshot().metadata()["scored_bars"] is None
    assert capture.reactive_snapshot().metadata()["six_counter_complete"] is False


def test_request_v1_v2_stay_stable_and_calendar_has_distinct_v3_identity(calendar):
    runtime,marker,_,_=runtime_fixture(calendar)
    with source_owner(calendar):v1=calendar.helper.request_binding(runtime,marker,retention="score")
    with source_owner(calendar,reactive_scoring=True):v2=calendar.helper.request_binding(runtime,marker,retention="score")
    with source_owner(calendar,reactive_scoring=True,reactive_calendar=True):
        v3=calendar.helper.request_binding(runtime,marker,retention="score")
        assert v3==calendar.helper.request_binding(runtime,marker,retention="score")
    assert len({v1,v2,v3})==3
    with source_owner(calendar):assert calendar.helper.request_binding(runtime,marker,retention="score")==v1
    with source_owner(calendar,reactive_scoring=True):assert calendar.helper.request_binding(runtime,marker,retention="score")==v2


@contextmanager
def inspect_harvest(wiring,monkeypatch,*,scoring=True,enabled=True):
    seen=[]
    class Handle:
        def run(self,delegate,**getters):
            value=delegate()
            seen.append({key:getter() if getter is not None else None for key,getter in getters.items()})
            return value
    with source_owner(wiring,reactive_scoring=scoring,reactive_calendar=enabled) as capture:
        monkeypatch.setattr(capture._reactive_work,"begin",lambda *args,**kwargs:Handle())
        yield seen


@pytest.mark.parametrize("process",[False,True])
@pytest.mark.parametrize("enabled",[False,True])
def test_scalar_dispatch_passes_only_explicit_calendar_options(calendar,monkeypatch,process,enabled):
    runtime,marker,_,session=runtime_fixture(calendar,process=process);calls=[];row={"sharpe":1.5}
    def score(marker,**kwargs):calls.append(kwargs);return row if process else (row,None)
    session.score=score
    session.physical_work_snapshot=lambda:{"physical":"original"}
    session.physical_work_transport_snapshot=lambda:{"physical_transport":"original"}
    session.scoring_work_snapshot=lambda:{"reducer":"original"}
    session.scoring_work_transport_snapshot=lambda:{"reducer_transport":"original"}
    session.calendar_work_snapshot=lambda:{"calendar":"original"}
    session.calendar_work_transport_snapshot=lambda:{"calendar_transport":"original"}
    with inspect_harvest(calendar,monkeypatch,enabled=enabled) as seen:
        assert calendar.helper.score_marker(runtime,marker,0) is row
    assert len(calls)==1 and calls[0]["scoring_work"] is True
    assert (calls[0].get("calendar_work") is True)==enabled
    if not enabled:assert "calendar_work" not in calls[0] and "calendar_snapshot" not in seen[0]
    else:
        assert seen[0]["calendar_snapshot"]=={"calendar":"original"}
        assert seen[0]["calendar_transport"]==({"calendar_transport":"original"} if process else None)


@pytest.mark.parametrize("process",[False,True])
def test_original_metric_forward_dispatch_keeps_seed_role_and_once_only(calendar,monkeypatch,process):
    runtime,marker,_,session=runtime_fixture(calendar,process=process)
    marker.task=replace(marker.task,stage="post_seal_counterfactual_forward")
    calls=[];result=({"sharpe":1.5},"packet","market")
    session.physical_work_snapshot=lambda:None;session.physical_work_transport_snapshot=lambda:None
    session.scoring_work_snapshot=lambda:None;session.scoring_work_transport_snapshot=lambda:None
    session.calendar_work_snapshot=lambda:{"original":"calendar"};session.calendar_work_transport_snapshot=lambda:None
    boundary=NS(runtime=runtime,_executor=session,_execute=lambda *args,**kwargs:calls.append(kwargs) or result)
    with inspect_harvest(calendar,monkeypatch) as seen:
        assert calendar.helper.metric_call(boundary,marker,observer_seed=731) is result
    assert len(calls)==1 and calls[0]["observer_seed"]==731
    assert calls[0]["scoring_work"] is calls[0]["calendar_work"] is True
    assert seen[0]["calendar_snapshot"]=={"original":"calendar"}


def test_calendar_requires_getter_before_delegate_and_never_invokes_it_twice(calendar):
    binding=calendar.cold.codec.ReactiveWorkBindingV1(("a"*64,));calls=[]
    with source_owner(calendar,reactive_scoring=True,reactive_calendar=True) as capture:
        handle=capture._reactive_work.begin(binding,route="scalar")
        with pytest.raises(TypeError,match="calendar source requires"):
            handle.run(lambda:calls.append("original"),snapshot=lambda:None,scoring_snapshot=lambda:None)
    assert calls==[]


def test_new_snapshot_is_hidden_while_delegate_is_live(calendar):
    binding=calendar.cold.codec.ReactiveWorkBindingV1(("a"*64,))
    original=LookupError("registered original delegate failure")
    with source_owner(calendar,reactive_scoring=True,reactive_calendar=True) as capture:
        collector=capture._reactive_work;handle=collector.begin(binding,route="scalar")
        def delegate():
            with pytest.raises(RuntimeError,match="live scoring calendar"):
                capture.reactive_calendar_snapshot()
            raise original
        with pytest.raises(LookupError) as caught:
            handle.run(delegate,snapshot=lambda:None,scoring_snapshot=lambda:None,calendar_snapshot=lambda:None)
        assert caught.value is original
