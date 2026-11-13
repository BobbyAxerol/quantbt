"""Explicit source tests, wheel staging and zero-account metadata workers."""
from __future__ import annotations

import hashlib
import importlib.machinery
import json
from pathlib import Path
import subprocess
import sys

from .. import qualify as q
from ..packet_a_source import NoNative, no_runtime_io, IO_DENIALS
from .context import Context, TESTS, TOOLCHAIN, current
from .register import verify_absolute


def pure(context):
    boundary = NoNative()
    sys.meta_path.insert(0,boundary)
    sys.addaudithook(no_runtime_io)
    import pytest
    out = context.lane/"commands/pure"

    class Capture:
        def __init__(self):
            self.collected,self.reports,self.errors = [],[],[]

        @pytest.fixture
        def tmp_path(self,request,tmp_path_factory):
            name = hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:24]
            return tmp_path_factory.mktemp(name,numbered=False)

        def pytest_collection_modifyitems(self,items):
            self.collected = [item.nodeid for item in items]
            q.save(out/"collected.json",self.collected)

        def pytest_collectreport(self,report):
            if report.failed:
                self.errors.append(dict(nodeid=report.nodeid,error=str(report.longrepr)))

        def pytest_runtest_logreport(self,report):
            row = dict(nodeid=report.nodeid,when=report.when,outcome=report.outcome)
            self.reports.append(row)
            folder = out/"nodes"
            folder.mkdir(exist_ok=True)
            q.save(folder/f"{len(self.reports):05d}.json",row)

    capture = Capture()
    code = int(pytest.main(["-q","-x","--noconftest","-p","no:cacheprovider","-o","addopts=",
        "--basetemp",str(context.roots[3]/("pure-"+context.generation)),"--junitxml",str(out/"junit.xml"),
        *context.tests],plugins=[capture]))
    value = dict(exit_code=code,collected=capture.collected,reports=capture.reports,
        nonpass=[row for row in capture.reports if row["outcome"] != "passed"],
        collection_errors=capture.errors,boundary_denials=boundary.denied+IO_DENIALS,
        python_financial_calls=0)
    q.save(out/"test-results.json",value)
    return code or int(bool(value["nonpass"] or value["collection_errors"] or value["boundary_denials"]))


def candidate(context):
    from ..dust164_candidate import verify_candidate
    value = verify_candidate(receipt_path=context.candidate,target=context.roots[2],
        wheel_directory=context.wheels,require_output_seal=True,python=context.python)
    actual = {str(path.relative_to(context.roots[2])) for path in context.roots[2].rglob("*") if path.is_file()}
    if actual != set(value["files"]):
        raise ValueError("unexpected staged member")
    return value


def surface(context):
    from .surface import check_surface
    value = candidate(context)
    import _quantbt_native as native
    import quantbt as core
    extensions = [Path(module.__file__).resolve() for name,module in sys.modules.items()
        if name.startswith("_quantbt_native") and getattr(module,"__file__",None)
        and any(module.__file__.endswith(suffix) for suffix in importlib.machinery.EXTENSION_SUFFIXES)]
    if len(extensions) != 1 or not extensions[0].is_relative_to(context.roots[2]):
        raise ValueError("one exact staged extension required")
    extension = extensions[0]
    if q.digest(extension) != value["files"].get(str(extension.relative_to(context.roots[2]))):
        raise ValueError("loaded extension hash mismatch")
    denied = []

    def no_finance(frame,event,arg):
        name = getattr(arg,"__name__","") if event == "c_call" else frame.f_code.co_name if event == "call" else ""
        if name in {"run_financial_account_v1","from_financial_request","run_financial_replay"}:
            denied.append(name)
            raise RuntimeError("PACKET_A_FINANCIAL_CALL_NOT_AUTHORIZED")

    sys.addaudithook(no_runtime_io)
    sys.setprofile(no_finance)
    try:
        result = check_surface(native,core,core_origin=context.root/"src/quantbt/__init__.py")
    finally:
        sys.setprofile(None)
    if denied or IO_DENIALS:
        raise ValueError("zero-account metadata boundary denied an operation")
    result.update(extension=str(extension),extension_sha256=q.digest(extension),
        wheel_sha256=value["wheel_sha256"],financial_boundary_denials=denied,
        financial_counter_scope="surface worker after identity imports")
    q.save(context.lane/"commands/surface/surface.json",result)
    return 0


def main():
    context = current()
    verify_absolute(context)
    name = sys.argv[1]
    if name == "pure":
        return pure(context)
    if name == "toolchain":
        result = {name:subprocess.check_output([str(TOOLCHAIN/name),"--version"],text=True).strip()
                  for name in ("cargo","rustc","rustdoc")}
        q.save(context.lane/"commands/toolchain/versions.json",result)
        print(json.dumps(result,sort_keys=True))
        return 0
    if name == "stage":
        from ..dust164_candidate import stage
        stage(context.lane/"commands/native-build/receipt.json",receipt_path=context.candidate,
            target=context.roots[2],wheel_directory=context.wheels,require_output_seal=True,
            python=context.python,scope="PACKET_A_LOCAL_COMPILED_BOUNDARY_NOT_PUBLIC_ACCOUNT_PROOF")
        candidate(context)
        return 0
    if name == "surface":
        return surface(context)
    raise ValueError("unregistered zero-account worker")


if __name__ == "__main__":
    raise SystemExit(main())
