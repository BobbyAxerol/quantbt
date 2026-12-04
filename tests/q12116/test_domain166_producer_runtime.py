"""Runtime orchestration source contracts; no staging or public calls."""
import json

import pytest

from tools.q121_runtime import domain166_producer_runtime as runtime


def test_exact_two_case_ledger_and_supervisor_worker_argv():
    assert runtime.CASES == {"B01":"intrabar","B02":"options"}
    assert runtime.ORDER == ("stage","surface","B01","B02","reconcile")
    for action in runtime.ORDER:
        assert runtime.argv(action) == [str(runtime.ROOT/".venv/bin/python"),"-B","-m",
            "tools.q121_runtime.domain166_producer_worker",action]
    with pytest.raises(ValueError,match="registered"): runtime.argv("retry")


def test_verifier_checks_command_identity_and_regular_pinned_sources(tmp_path,monkeypatch):
    monkeypatch.setattr(runtime,"LANE",tmp_path)
    path = tmp_path/"pin.py"; path.write_text("# synthetic pin\n")
    value = dict(commands={n:runtime.argv(n) for n in runtime.ORDER},pins={str(path):runtime.q.digest(path)})
    (tmp_path/"seal.json").write_text(json.dumps(value))
    assert runtime.verify() == value
    value["commands"]["B01"].append("changed")
    (tmp_path/"seal.json").write_text(json.dumps(value))
    with pytest.raises(ValueError,match="command drift"): runtime.verify()
    value["commands"]["B01"] = runtime.argv("B01")
    (tmp_path/"seal.json").write_text(json.dumps(value))
    path.write_text("# changed\n")
    with pytest.raises(ValueError,match="pin changed"): runtime.verify()


def test_no_runtime_or_surface_before_complete_source_and_host_cleanup(tmp_path,monkeypatch):
    context = type("Context",(),{"lane":tmp_path})()
    monkeypatch.setattr(runtime.source,"Context",lambda:context)
    monkeypatch.setattr(runtime.source,"verify",lambda c:{"pins":{}})
    for name in runtime.source.ORDER:
        folder = tmp_path/"commands"/name; folder.mkdir(parents=True)
        (folder/"receipt.json").write_text(json.dumps(dict(status="PASS",source_unchanged=True)))
    cleanup = tmp_path/"cleanup"; cleanup.mkdir()
    (cleanup/"receipt.json").write_text(json.dumps(dict(status="FAIL_RETAINED_CLEANUP")))
    with pytest.raises(ValueError,match="host cleanup"): runtime.source_gate()
    (cleanup/"receipt.json").write_text(json.dumps(dict(status="PASS_HOST_VERIFIED_CLEANUP")))
    assert runtime.source_gate()[0] is context
    (tmp_path/"commands/pure/receipt.json").write_text(json.dumps(dict(status="FAIL_RETAINED",source_unchanged=True)))
    with pytest.raises(ValueError,match="must pass"): runtime.source_gate()
