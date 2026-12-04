"""Literal source wiring; no financial backend invocation or compilation."""
import ast
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from tests.metrics.source_guard import committed_blob

ROOT = Path(__file__).resolve().parents[2]


def normalize(value):
    if isinstance(value, ast.AST):
        return {'node': type(value).__name__, **{key: normalize(item) for key, item in ast.iter_fields(value)
                                                if key != 'type_params'}}
    return [normalize(item) for item in value] if type(value) is list else value


class StripObservation(ast.NodeTransformer):
    def __init__(self):
        self.kernel_name = None
        self.calls = []

    def visit_ImportFrom(self, node):
        if node.module in ('numba_portfolio_observation', 'backends.numba_portfolio_observation'):
            assert {n.name for n in node.names} == {'observe_numba_portfolio_backend', 'activate_numba_portfolio'}
            return None
        return node

    def visit_FunctionDef(self, node):
        node.decorator_list = [n for n in node.decorator_list if ast.unparse(n) != 'observe_numba_portfolio_backend']
        return self.generic_visit(node)

    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == 'portfolio_work':
                assert ast.unparse(node.value) == 'activate_numba_portfolio()'
                return None
            if node.targets[0].id == 'kernel':
                choice = node.value
                assert isinstance(choice, ast.IfExp) and ast.unparse(choice.test) == 'portfolio_work is None'
                assert isinstance(choice.body, ast.Name)
                assert choice.body.id in ('_engine_portfolio', '_engine_portfolio_equity_sizing')
                assert ast.unparse(choice.orelse.func) == 'portfolio_work.kernel'
                assert ast.unparse(choice.orelse.args[0]) == choice.body.id
                assert len(choice.orelse.keywords) == 1 and choice.orelse.keywords[0].arg == 'kind'
                assert choice.orelse.keywords[0].value.value == ('fixed' if choice.body.id == '_engine_portfolio' else 'equity')
                self.kernel_name = choice.body.id
                return None
        return self.generic_visit(node)

    def visit_If(self, node):
        if ast.unparse(node.test) == 'portfolio_work is not None':
            assert not node.orelse and len(node.body) == 1
            assert isinstance(node.body[0], ast.Expr)
            configure = node.body[0].value
            assert ast.unparse(configure.func) == 'portfolio_work.configure' and not configure.args
            assert {n.arg for n in configure.keywords} == {'timestamps_ns', 'symbols', 'output_kind',
                'trading_days', 'base_currency', 'report_level', 'asset_type', 'sizing_mode',
                'portfolio_mode', 'caller_contract'}
            return None
        return self.generic_visit(node)

    def visit_Call(self, node):
        if isinstance(node.func, ast.Name) and node.func.id == 'kernel':
            assert self.kernel_name is not None
            self.calls.append(self.kernel_name)
            node.func.id = self.kernel_name
        return self.generic_visit(node)


@pytest.mark.parametrize('path,expected,calls', [
    ('src/quantbt/backends/native_portfolio.py', 'bda43dc41e7257b972c6197a4363db88223aa79e517da4bfc1c2dfe36b50f394',
     ['_engine_portfolio_equity_sizing', '_engine_portfolio']),
    ('src/quantbt/portfolio.py', '8095f78ac8040530a536ec82adfd38787c7009d2ea542ebee572b26327b04bf9', ['_engine_portfolio']),
])
def test_three_original_dispatches_and_every_other_public_statement_unchanged(path, expected, calls):
    reviewed = "3a9cec53bba37be9dae65a3bdbeec84e5f1af10d"
    pins = {
        "src/quantbt/backends/native_portfolio.py": "a06a20a7be5c71ecc540465fe481276945cc0d865f6e2f80eafe2924c6d2a198",
        "src/quantbt/portfolio.py": "af7714e391e437e4c18ba897414bb7e442115b8258d2cc616fffc36f63b7494c",
    }
    tree = ast.parse(committed_blob(reviewed, path, pins[path]))
    transform = StripObservation()
    restored = transform.visit(deepcopy(tree))
    digest = hashlib.sha256(json.dumps(normalize(restored), sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    assert digest == expected
    assert transform.calls == calls

    current = StripObservation()
    current.visit(ast.parse((ROOT / path).read_bytes()))
    assert current.calls == calls


def test_only_original_run_owners_decorated_not_score_delegate():
    for path, method in (('src/quantbt/backends/native_portfolio.py', 'run_signals'),
                         ('src/quantbt/portfolio.py', 'run')):
        tree = ast.parse((ROOT / path).read_bytes())
        decorated = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)
                     and any(ast.unparse(d) == 'observe_numba_portfolio_backend' for d in n.decorator_list)]
        assert decorated == [method]


def test_capture_flag_does_not_enable_other_owner_families():
    from quantbt.optimization.work_capture import capture_actual_work
    for kwargs in ({'numba_portfolio': 1}, {'numba_portfolio': True},
                   {'numba_portfolio': object(), 'lineage': True}):
        with pytest.raises(TypeError):
            with capture_actual_work(run_id='flag', producer_revision='d' * 64, **kwargs):
                raise AssertionError('invalid flag reached source owner')
    with capture_actual_work(run_id='only-portfolio', producer_revision='d' * 64,
                             lineage=True, numba_portfolio=True) as owner:
        assert owner.numba_unit_snapshot() is None
        assert owner.legacy_snapshot() is None
        assert not owner.numba_portfolio_snapshot().records


def test_two_collector_close_errors_preserve_first_and_reset_context():
    from types import SimpleNamespace
    from quantbt.optimization.work_capture import capture_actual_work, current_capture
    first, second, calls = LookupError('units close'), ValueError('portfolio close'), []
    def units_close():
        calls.append('units')
        raise first
    def portfolio_close():
        calls.append('portfolio')
        raise second
    with pytest.raises(LookupError) as caught:
        with capture_actual_work(run_id='close', producer_revision='d' * 64) as owner:
            owner._numba_units = SimpleNamespace(close=units_close)
            owner._numba_portfolio = SimpleNamespace(close=portfolio_close)
    assert caught.value is first and calls == ['units', 'portfolio']
    assert any('builtins.ValueError' in note for note in first.__notes__)
    assert current_capture() is None
