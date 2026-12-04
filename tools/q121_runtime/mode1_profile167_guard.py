"""Diagnostic-only exact request delegation, compatible with cProfile."""
import ast
from contextlib import contextmanager
import inspect

from . import qualify as q


class FixedBoundaryGuard:
    def __init__(self, target, output, *, cache_class, optimizer_owners=()):
        self.code, self.output = target.__code__, output
        lines, first = inspect.getsourcelines(target)
        import textwrap
        tree = ast.parse(textwrap.dedent("".join(lines)))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
            and n.func.attr == "execute_typed"]
        if len(calls) != 1: raise ValueError("one authenticated direct-target dispatch line required")
        self.line, self.role, self.counts, self.denials = first + calls[0].lineno - 1, None, {}, []
        self.cache_class, self.optimizer_owners, self.originals = cache_class, optimizer_owners, []

    def dispatch(self):
        if self.role is None or self.counts.get(self.role, 0):
            self.denials.append("account:" + str(self.role))
            raise RuntimeError("fixed diagnostic account dispatch denied")
        self.counts[self.role] = 1
        q.save(self.output / (self.role + "-boundary-attempt.json"), dict(role=self.role,
            dispatch_attempt=1, authority="EXACT_PREPARED_REQUEST_CORE_DELEGATION",
            code_file=self.code.co_filename, code_line=self.line, account_success="NOT_YET_KNOWN"))

    def __enter__(self):
        guard, original_prepare = self, self.cache_class.direct_target_request
        if getattr(original_prepare, "_mode1_guard", False): raise ValueError("fresh unguarded request class required")
        class Core:
            def __init__(self, owner): self.owner = owner
            def execute_typed(self):
                guard.dispatch()
                return self.owner.execute_typed()
        class Request:
            def __init__(self, request): self.request, self.core = request, Core(request.core)
            def __getattr__(self, name): return getattr(self.request, name)
        def prepare(cache, *args, **kwargs): return Request(original_prepare(cache, *args, **kwargs))
        prepare._mode1_guard = True
        self.originals.append((self.cache_class, "direct_target_request", original_prepare))
        self.cache_class.direct_target_request = prepare
        for owner, name in self.optimizer_owners:
            original = getattr(owner, name)
            def deny(*args, _name=name, **kwargs):
                guard.denials.append("optimizer:" + _name)
                raise RuntimeError("fixed diagnostic optimizer dispatch denied")
            self.originals.append((owner, name, original))
            setattr(owner, name, deny)
        return self

    def __exit__(self, error_type, *_):
        for owner, name, original in reversed(self.originals): setattr(owner, name, original)
        q.save(self.output / "boundary.json", dict(dispatch_attempts=self.counts, denials=self.denials,
            optimizer_dispatches=0 if not self.denials else None,
            observation="DELEGATED_ATTEMPTS_SUCCESS_SEPARATELY_PROVEN_BY_OUTPUT"))
        if self.denials and error_type is None: raise RuntimeError("fixed diagnostic boundary denial retained")

    @contextmanager
    def account(self, role):
        if self.role is not None or role in self.counts: raise ValueError("one fresh role dispatch required")
        self.role = role
        try: yield
        finally: self.role = None


def runtime_guard(output):
    from quantbt.backends.native_vectorized import NativeVectorizedBackend
    from quantbt.preparation.native_execution import NativeExecutionPreparationCache
    import optuna
    return FixedBoundaryGuard(NativeVectorizedBackend._rust_target_payload, output,
        cache_class=NativeExecutionPreparationCache, optimizer_owners=((optuna, "create_study"),
            *((optuna.study.Study, n) for n in ("optimize", "ask", "tell"))))
