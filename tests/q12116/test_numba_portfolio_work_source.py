"""Pure raw-owner/scalar-hook/source checks; no account or JIT execution."""
import ast
from copy import deepcopy
from dataclasses import FrozenInstanceError
import hashlib
import importlib.util
import json
from pathlib import Path
import pickle
import sys

import numpy as np
import pytest

from tests.metrics.source_guard import committed_blob


ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / 'src/quantbt/core/numba_portfolio_work.py'
spec = importlib.util.spec_from_file_location('_portfolio_work_cold', PATH)
W = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = W
spec.loader.exec_module(W)
ORIGINAL = {
    '_engine_portfolio': '82dfb87dff92a6fe4e5ba270180c883d984c5639cfe268554fd1f434ef021e7c',
    '_engine_portfolio_equity_sizing': '6bddcc68060ae9aad4c21e18051e8cdc7c3251fadfecf50b6239c86b72035445',
    'module': 'f4c5be65a53df5c131183674698bc1d8cd48658f450f0bd6e7d676a335a88e2a',
}


def scalar_hooks():
    names = {'bump', 'begin', 'started', 'opening', 'submitted', 'enter', 'complete', 'returned'}
    nodes = [deepcopy(node) for node in ast.parse(PATH.read_bytes()).body
             if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in nodes} == names
    for node in nodes:
        node.decorator_list = []
    namespace = {name: value for name, value in vars(W).items() if name.isupper()}
    namespace.update(np=np)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), '<portfolio-scalar-hooks-only>', 'exec'), namespace)
    return namespace


def finished(*, steps=2, submitted=3, executed=2, liquidation=0, tails=0):
    work = W.new_numba_portfolio_work()
    work[1:14] = [1, 1, 1, steps, steps, liquidation, tails, steps - tails - liquidation,
                   submitted, executed, steps + 1 if steps else 0, steps + 1 if steps else 0, 1]
    return work


def test_fresh_storage_and_immutable_detached_snapshot():
    raw = W.new_numba_portfolio_work()
    W.validate_numba_portfolio_work(raw, fresh=True)
    assert raw.dtype == np.dtype('uint64') and raw.nbytes == 128
    snapshot = W.freeze_numba_portfolio_work(finished())
    assert deepcopy(snapshot) == pickle.loads(pickle.dumps(snapshot)) == snapshot
    with pytest.raises(FrozenInstanceError):
        snapshot.values = ()
    payload = snapshot.metadata()
    payload['raw']['committed_leg_executions'] = 1000
    assert snapshot.value(W.EXECUTED_LEGS) == 2
    assert snapshot.metadata()['scored_bars'] is None
    assert snapshot.metadata()['native_boundary_calls'] is None
    assert snapshot.metadata()['six_counter_complete'] is False


@pytest.mark.parametrize('raw', [np.zeros(15, dtype=np.uint64), np.zeros(16, dtype=np.int64),
    np.zeros((1, 16), dtype=np.uint64), np.zeros(32, dtype=np.uint64)[::2],
    np.zeros(16, dtype=np.dtype('uint64', metadata={'not': 'plain'}))])
def test_storage_rejected(raw):
    with pytest.raises(ValueError):
        W.validate_numba_portfolio_work(raw)


def test_readonly_view_and_reuse_rejected():
    raw = W.new_numba_portfolio_work()
    with pytest.raises(ValueError):
        W.validate_numba_portfolio_work(raw.view())
    raw.flags.writeable = False
    with pytest.raises(ValueError):
        W.validate_numba_portfolio_work(raw)
    with pytest.raises(ValueError, match='fresh'):
        W.validate_numba_portfolio_work(finished(), fresh=True)


@pytest.mark.parametrize('slot,value', [(W.VERSION, 2), (W.ENTERED, 2), (W.OPENING, 2),
    (W.LIQUIDATIONS, 2), (W.STEPS_COMPLETED, 3), (W.LAST_COMPLETED, 0),
    (W.LAST_ENTERED, 1), (W.EXECUTED_LEGS, 4), (W.OVERFLOW, 1), (W.INTEGRITY, 1)])
def test_impossible_frontier_rejected(slot, value):
    raw = finished()
    raw[slot] = value
    with pytest.raises(ValueError):
        W.freeze_numba_portfolio_work(raw)


def test_scalar_hooks_disabled_and_strict_delta_discriminator():
    hooks = scalar_hooks()
    for name in ('begin', 'started', 'opening', 'returned'):
        hooks[name](None)
    raw = W.new_numba_portfolio_work()
    hooks['begin'](raw)
    hooks['started'](raw)
    hooks['opening'](raw)
    hooks['enter'](raw, 1)
    hooks['bump'](raw, W.REBALANCES)
    hooks['submitted'](raw, 1e-12, 0., 1e-12)
    assert raw[W.SUBMITTED_LEGS] == 0
    hooks['submitted'](raw, np.nextafter(1e-12, np.inf), 0., np.nextafter(1e-12, np.inf))
    hooks['bump'](raw, W.EXECUTED_LEGS)
    hooks['complete'](raw, 1)
    hooks['returned'](raw)
    snapshot = W.freeze_numba_portfolio_work(raw)
    assert snapshot.kernel_returned and snapshot.value(W.SUBMITTED_LEGS) == 1
    assert snapshot.value(W.STEPS_COMPLETED) == 1
    with pytest.raises(ValueError, match='fresh'):
        hooks['begin'](raw)


def test_nonfinite_demand_retains_prefix_but_marks_unknown():
    raw = finished(submitted=2, executed=0)
    scalar_hooks()['submitted'](raw, float('nan'), 0., float('nan'))
    snapshot = W.freeze_numba_portfolio_work(raw)
    assert snapshot.value(W.SUBMITTED_LEGS) is None
    assert snapshot.values[W.SUBMITTED_LEGS] == 2
    assert snapshot.value(W.EXECUTED_LEGS) == 0


def test_saturation_preserves_raw_prefix_not_false_zero():
    raw = finished(submitted=W.UINT64_MAX, executed=0)
    scalar_hooks()['bump'](raw, W.SUBMITTED_LEGS)
    snapshot = W.freeze_numba_portfolio_work(raw)
    assert snapshot.values[W.SUBMITTED_LEGS] == W.UINT64_MAX
    assert snapshot.value(W.SUBMITTED_LEGS) is None


@pytest.mark.parametrize('slot,flag', [(W.SUBMITTED_LEGS, False), (W.EXECUTED_LEGS, False),
                                     (W.SUBMITTED_LEGS, True), (W.EXECUTED_LEGS, True)])
def test_no_leg_activity_or_unavailable_flags_without_rebalance(slot, flag):
    raw = finished(steps=1, submitted=0, executed=0)
    raw[W.REBALANCES] = 0
    raw[slot] = W.UINT64_MAX if flag else 1
    if slot == W.EXECUTED_LEGS and not flag:
        raw[W.SUBMITTED_LEGS] = 1
    if flag:
        raw[W.OVERFLOW] = 1 << slot
    with pytest.raises(ValueError, match='rebalance'):
        W.freeze_numba_portfolio_work(raw)


def test_no_submission_integrity_bit_without_rebalance():
    raw = finished(steps=1, submitted=0, executed=0)
    raw[W.REBALANCES] = 0
    raw[W.INTEGRITY] = 1 << W.SUBMITTED_LEGS
    with pytest.raises(ValueError, match='rebalance'):
        W.freeze_numba_portfolio_work(raw)


def normalized(value):
    if isinstance(value, ast.AST):
        return {'node': type(value).__name__, **{key: normalized(item) for key, item in ast.iter_fields(value)
                                                if key != 'type_params'}}
    if type(value) is list:
        return [normalized(item) for item in value]
    return value


def digest_ast(node):
    return hashlib.sha256(json.dumps(normalized(node), sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def hook_call(node):
    return (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Attribute)
            and isinstance(node.value.func.value, ast.Name) and node.value.func.value.id == '_portfolio_work')


class StripHooks(ast.NodeTransformer):
    def visit_ImportFrom(self, node):
        if node.level == 1 and node.module is None and len(node.names) == 1:
            if (node.names[0].name, node.names[0].asname) == ('numba_portfolio_work', '_portfolio_work'):
                return None
        return node

    def visit_Expr(self, node):
        if hook_call(node):
            assert node.value.func.attr in {'begin', 'started', 'opening', 'enter', 'complete',
                                            'returned', 'submitted', 'bump'}
            assert isinstance(node.value.args[0], ast.Name) and node.value.args[0].id == 'work'
            assert not node.value.keywords
            return None
        return self.generic_visit(node)

    def visit_If(self, node):
        if ast.unparse(node.test) == 'work is not None':
            assert not node.orelse and all(hook_call(child) for child in node.body)
            for child in node.body:
                self.visit_Expr(child)
            return None
        return self.generic_visit(node)

    def visit_FunctionDef(self, node):
        if node.name in ORIGINAL:
            assert node.args.args[-1].arg == 'work' and node.args.defaults[-1].value is None
            node.args.args.pop()
            node.args.defaults.pop()
        return self.generic_visit(node)


def test_all_financial_kernel_statements_and_other_engine_functions_unchanged():
    source = committed_blob(
        "3a9cec53bba37be9dae65a3bdbeec84e5f1af10d", "src/quantbt/core/engine.py",
        "e0a9b5c26198d9ec14c6772005e6dc2b4d317cfd79b6fa5f0b5845ae0c60dee9",
    )
    stripped = StripHooks().visit(ast.parse(source))
    assert digest_ast(stripped) == ORIGINAL['module']
    for node in stripped.body:
        if isinstance(node, ast.FunctionDef) and node.name in ORIGINAL:
            assert digest_ast(node) == ORIGINAL[node.name]
            assert len(node.body[-1].value.elts) == (8 if node.name == '_engine_portfolio' else 9)
            assert not any(isinstance(n, ast.Name) and n.id == 'work' for n in ast.walk(node))


@pytest.mark.parametrize('name', ['_engine_portfolio', '_engine_portfolio_equity_sizing'])
def test_every_loop_exit_has_one_completion_and_commits_follow_position_mutation(name):
    tree = ast.parse((ROOT / 'src/quantbt/core/engine.py').read_bytes())
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    loops = [n for n in function.body if isinstance(n, ast.For)]
    assert len(loops) == 1 and ast.unparse(loops[0].iter) == 'range(1, n_bars)'
    loop = loops[0]
    assert ast.unparse(loop.body[0]) == '_portfolio_work.enter(work, i)'
    assert ast.unparse(loop.body[-1]) == '_portfolio_work.complete(work, i)'
    assert ast.unparse(function.body[-2]) == '_portfolio_work.returned(work)'
    exits = 0
    for node in loop.body:
        if isinstance(node, ast.If) and node.body and isinstance(node.body[-1], ast.Continue):
            assert ast.unparse(node.body[-2]) == '_portfolio_work.complete(work, i)'
            exits += 1
    assert exits == 4
    counters = [n.args[1].attr for n in ast.walk(loop) if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute) and ast.unparse(n.func) == '_portfolio_work.bump']
    assert counters.count('LIQUIDATIONS') == 3 and counters.count('TAIL_STEPS') == 1
    assert counters.count('REBALANCES') == 1 and counters.count('EXECUTED_LEGS') == 1
