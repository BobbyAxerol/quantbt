import ast

import pytest

from tools.q121_runtime.packet_public import night_native as n
from tools.q121_runtime.packet_public.requests import build, manifest


def test_invoke_has_one_static_public_call_and_no_callback():
    tree = ast.parse((n.ROOT/"tools/q121_runtime/packet_public/night_native.py").read_text())
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "invoke")
    assert len(function.body) == 1 and isinstance(function.body[0], ast.Return)
    assert ast.unparse(function.body[0]) == "return endpoint.simulate(financial_request=request)"


@pytest.mark.parametrize("row", manifest(), ids=lambda row: "-".join(row[k] for k in ("case", "variant", "retention")))
def test_native_control_selection_is_exact(row):
    key = "-".join(row[k] for k in ("case", "variant", "retention"))
    assert n.choose(key) == row


@pytest.mark.parametrize("key", ("G01", "G04-literal-audit", "G01-future-score", "../arbitrary"))
def test_unknown_control_cannot_launch(key):
    with pytest.raises(ValueError, match="registered"):
        n.choose(key)


def test_invocation_is_only_a_thin_call_in_pure_test():
    class Endpoint:
        def simulate(self, *, financial_request):
            return financial_request
    value = build("G01")
    assert n.invoke(Endpoint(), value) is value


def test_error_catcher_retains_its_full_traceback_without_outer_control_frame():
    class Endpoint:
        def simulate(self, *, financial_request):
            raise ValueError("fixture only")
    result, error = n._run(Endpoint(), build("G01"))
    assert result is None and type(error) is ValueError
    names, cursor = [], error.__traceback__
    while cursor is not None:
        names.append(cursor.tb_frame.f_code.co_name)
        cursor = cursor.tb_next
    assert names == ["_run", "invoke", "simulate"]


def test_attempt_limit_does_not_allow_an_extra_control(tmp_path, monkeypatch):
    monkeypatch.setattr(n, "HOME", tmp_path)
    for index in range(18):
        folder = tmp_path/f"N08/round-01/commands/case-{index:02d}"
        folder.mkdir(parents=True)
        (folder/"financial-intent.json").write_text("{}")
    with pytest.raises(ValueError, match="eighteen"):
        n.call_inventory()


def test_no_import_or_account_before_complete_admission(tmp_path, monkeypatch):
    def held():
        raise ValueError("qualification held")
    def unexpected():
        pytest.fail("native import happened before admission")
    monkeypatch.setattr(n, "native_admission", held)
    monkeypatch.setattr(n, "imports", unexpected)
    with pytest.raises(ValueError, match="qualification held"):
        n.run(tmp_path, "G01-literal-audit")


@pytest.mark.parametrize("name", ("run_financial_account_v1", "from_financial_request", "run_financial_replay"))
def test_zero_account_handshake_denies_financial_calls(name):
    from types import SimpleNamespace
    with pytest.raises(RuntimeError, match="zero-account"):
        n.zero_finance(None, "c_call", SimpleNamespace(__name__=name))


@pytest.mark.parametrize("event", ("socket.connect", "socket.getaddrinfo"))
def test_offline_boundary_applies_before_core_imports(event):
    with pytest.raises(RuntimeError, match="offline"):
        n.no_network(event, ())
    assert n.no_network("open", ()) is None


def test_live_bindings_use_executing_m_worker_not_a_second_import():
    tree = ast.parse((n.ROOT/"tools/q121_runtime/packet_public/night_native.py").read_text())
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name) and node.func.id in {"live_plan", "capture"}]
    assert len(calls) == 2
    assert all(any(item.arg == "worker_functions" and ast.unparse(item.value) == "(_run, invoke)"
        for item in node.keywords) for node in calls)


def test_fresh_staging_uses_immutable_successor_without_overwriting_original(tmp_path, monkeypatch):
    original = tmp_path/"staging-selection.json"
    original.write_text("original")
    monkeypatch.setattr(n, "SELECTION", original)
    assert n.selection_file() == original
    successor = tmp_path/"staging-selection-round-03.json"
    successor.write_text("successor")
    assert n.selection_file() == successor and original.read_text() == "original"


def test_endpoint_profile_is_not_financial_retention_and_constructs_without_account(monkeypatch):
    import quantbt
    captured = []
    class Endpoint:
        @staticmethod
        def event_driven(**kwargs):
            captured.append(kwargs)
            from types import SimpleNamespace
            return SimpleNamespace(config=SimpleNamespace(report_level={"audit":"audit", "optimize":"score",
                "research":"compact"}[kwargs["profile"]]))
    monkeypatch.setattr(quantbt, "QuantBTEndpoint", Endpoint, raising=False)
    for retention in ("audit", "score", "compact"):
        n.make_endpoint(retention)
    assert [row["profile"] for row in captured] == ["audit", "optimize", "research"]
    assert build("G01", retention="score").financial.retention == "score"
    assert build("G01", retention="compact").financial.retention == "compact"


def test_profile_mismatch_is_rejected_before_the_financial_owner(monkeypatch):
    from quantbt.backends import financial_order_adapter as adapter
    monkeypatch.setattr(adapter, "run_financial_replay", lambda request: pytest.fail("financial owner was called"))
    with pytest.raises(ValueError, match="retention must match endpoint profile"):
        adapter.run_native_financial_orders(build("G01", retention="score"), strategy=None,
            input_mode="orders", report_level="audit")
