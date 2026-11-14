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
