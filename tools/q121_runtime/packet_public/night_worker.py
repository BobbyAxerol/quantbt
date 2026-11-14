"""Native-denied source workers with durable collection/node accounting."""
import json
import os
from pathlib import Path
import runpy
import sys
from types import ModuleType

from ..packet_a_source import NoNative, no_runtime_io, IO_DENIALS
from .night_control import ROOT, save, verify


def is_subtest_report(report):
    return type(report).__name__ == "SubtestReport"


def main():
    lane = Path(os.environ["Q121_NIGHT_LANE"])
    out = Path(os.environ["Q121_NIGHT_COMMAND"])
    verify(lane)
    boundary = NoNative()
    sys.meta_path.insert(0, boundary)
    sys.addaudithook(no_runtime_io)
    for name, suffix in (("quantbt", ""), ("quantbt.core", "core"),
                         ("quantbt.backends", "backends"), ("quantbt.contracts", "contracts")):
        module = ModuleType(name)
        module.__path__ = [str(ROOT/"src/quantbt"/suffix)]
        sys.modules[name] = module
    task, *args = sys.argv[1:]
    if task == "architecture":
        sys.argv = [str(ROOT/"tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
        code = 0
    elif task == "bound-report":
        from .n06_bounds import report
        from .night_control import HOME
        row = report()
        row["source_pins"] = verify(lane)["pins"]
        save(out/"bounds.json", row)
        save(HOME/"N06/qualification.json", row)
        code = 0  # Publishing a proved rejection is not a native admission PASS.
    elif task == "report-amendment":
        from .night_control import register_report_amendment
        save(out/"amendment.json", register_report_amendment())
        code = 0
    elif task == "allocation-update":
        from .night_control import register_allocation
        save(out/"allocation.json", register_allocation())
        code = 0
    elif task == "formatter-diagnostic":
        import marshal
        import traceback
        from .error_catalog_v2 import _codes, _sha, FORMATTER_SHA256
        source = Path(traceback.__file__).read_bytes()
        functions = [traceback.StackSummary.format_frame_summary, traceback.FrameSummary.__init__,
            traceback.FrameSummary.line.fget]
        functions.extend(getattr(traceback, name) for name in (
            "_display_width", "_byte_offset_to_character_offset", "_extract_caret_anchors_from_line_segment"))
        filename = functions[0].__code__.co_filename
        compiled = {c.co_qualname: c for c in _codes(compile(source, filename, "exec", dont_inherit=True,
            optimize=sys.flags.optimize))}
        rows = []
        fields = ("co_code", "co_consts", "co_flags", "co_firstlineno", "co_filename", "co_linetable",
            "co_exceptiontable", "co_names", "co_varnames", "co_freevars", "co_cellvars")
        for function in functions:
            actual, expected = function.__code__, compiled[function.__qualname__]
            rows.append(dict(function=function.__qualname__, code_equal=actual == expected,
                marshal_equal=marshal.dumps(actual) == marshal.dumps(expected),
                unequal_fields=[name for name in fields if getattr(actual, name) != getattr(expected, name)]))
        save(out/"formatter-diagnostic.json", dict(status="DIAGNOSIS_ONLY", source_sha256=_sha(source),
            expected_source_sha256=FORMATTER_SHA256, rows=rows, native_calls=0))
        code = 0
    elif task == "constructor-diagnostic":
        from collections import Counter
        from . import error_provenance_v2 as p
        sources, _, _ = p.read_snapshot(ROOT)
        witnesses = {(path, line, name) for path, line, name, _, _ in p.NONLITERAL_WITNESSES}
        unknown, direct, helpers, values = [], Counter(), Counter(), set()
        for path, raw in sources.items():
            tokens = p._tokens(raw.decode("utf-8-sig"))
            for index, token in enumerate(tokens):
                if token.kind != "ident" or token.text not in {"InvalidInput", "NumericContract", "invalid", "bad"}:
                    continue
                if (path, token.line, token.text) in witnesses:
                    continue
                opening = p._call_open(tokens, index)
                if opening is None:
                    if token.text in {"InvalidInput", "NumericContract"}:
                        unknown.append(dict(path=path, line=token.line, name=token.text, args=None))
                    continue
                args, _ = p._arguments(tokens, opening)
                if token.text in {"invalid", "bad"}:
                    if len(args) == 1 and p._literal(args[0]) is not None:
                        helpers[path] += 1
                        values.add(p._literal(args[0]))
                    else:
                        unknown.append(dict(path=path, line=token.line, name=token.text,
                            args=[p._canon(arg) for arg in args]))
                    continue
                if token.text != "InvalidInput" or len(args) != 1 or p._literal(args[0]) is None:
                    unknown.append(dict(path=path, line=token.line, name=token.text,
                        args=[p._canon(arg) for arg in args]))
                else:
                    direct[path] += 1
                    values.add(p._literal(args[0]))
        mismatch = lambda actual, expected: [dict(path=path, actual=actual[path], expected=expected.get(path, 0))
            for path in sorted(set(actual)|set(expected)) if actual[path] != expected.get(path, 0)]
        try:
            numeric = p._numeric_census(p._tokens(sources[p.QUANTITY].decode()))
        except p.Unknown as error:
            numeric = dict(status="UNKNOWN", reason=str(error))
        save(out/"constructor-diagnostic.json", dict(status="DIAGNOSIS_ONLY", unknown=unknown,
            source_files=len(sources), financial_calls=0, direct_total=sum(direct.values()), helper_total=sum(helpers.values()),
            direct_mismatches=mismatch(direct, dict(p.DIRECT_LITERAL_COUNTS)),
            helper_mismatches=mismatch(helpers, dict(p.HELPER_LITERAL_COUNTS)),
            missing_literals=sorted(set(p.INVALID_INPUT_LITERALS)-values),
            extra_literals=sorted(values-set(p.INVALID_INPUT_LITERALS)), numeric=numeric))
        code = 0
    elif task == "source-components-report":
        from . import successor_bounds as b, error_provenance_v2 as p, source_traceback_plan as t
        from .error_output_bounds import bound
        from .report_contract import approval
        from .requests import build, manifest
        pins = verify(lane)["pins"]
        provenance = p.qualify(ROOT)
        trace = t.report(pins, message_bytes=168)
        rows = []
        for row in manifest():
            request = build(row["case"], variant=row["variant"], retention=row["retention"])
            normal = b.certificate(row["case"], variant=row["variant"], retention=row["retention"],
                request=request, trusted_pins=pins)
            partial = (bound(request, message_bytes=168, traceback_bytes=trace["traceback_bytes"])
                       if type(trace.get("traceback_bytes")) is int else None)
            rows.append(dict(request=row, normal=normal, partial=partial))
        save(out/"source-components.json", dict(schema="quantbt.packet_a.source_components.v2",
            status="COMPONENTS_ONLY_NOT_NATIVE_ADMISSION", report_approval=approval(),
            provenance=provenance, traceback=trace, rows=rows,
            financial_calls=0, all_required_gates_pass=False,
            remaining=["complete writer/error custody composition", "N07 successor qualification",
                "revised admission/fresh native handshake/live-code binding"] ))
        code = 0
    elif task == "cleanup":
        from .night_closeout import cleanup
        if len(args) > 1:
            raise ValueError("explicit cleanup successor identity")
        save(out/"cleanup-result.json", cleanup(receipt_name=args[0] if args else "cleanup-final.json"))
        code = 0
    elif task == "qualify-v2":
        from .qualification_v2 import publish
        if len(args) != 3:
            raise ValueError("two exact source-test witnesses and architecture required")
        code = publish(lane, out, *args)
    elif task == "actual-v2":
        from .actual_v2 import reconcile
        if args:
            raise ValueError("fixed cold actual reconciliation")
        code = reconcile(out)
    elif task == "cold-recover-v2":
        from .cold_recovery_v2 import recover
        if len(args) != 1:
            raise ValueError("one explicit cold request")
        code = recover(out, args[0])
    elif task == "preflight-recover-v2":
        from .preflight_v2 import certify
        if args:
            raise ValueError("one exact registered unused preflight intent")
        code = certify(out)
    elif task == "resource-closeout":
        from .night_control import HOME, final_resources
        if args:
            raise ValueError("fixed final inventory")
        row = final_resources()
        save(out/"resource-closeout.json", row)
        save(HOME/"N09/resource-closeout.json", row)
        code = 0
    elif task == "package-report":
        from .night_report import report
        if args not in (["before"], ["final"]):
            raise ValueError("registered report stage")
        row = report(final=args == ["final"])
        print(json.dumps(dict(status=row["status"], tests=row["tests"]["valid_distinct_pass"],
            phase_closed=row["phase_closed"], native_calls=0, cleanup=row["cleanup"]["status"])))
        code = 0
    elif task == "pytest":
        if not args or any(not name.startswith("tests/") or ".." in Path(name).parts for name in args):
            raise ValueError("explicit source-test roster required")
        import pytest
        class Capture:
            @pytest.fixture
            def tmp_path(self, request, tmp_path_factory):
                import hashlib
                return tmp_path_factory.mktemp(hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:24], numbered=False)
            def pytest_collection_modifyitems(self, items):
                save(out/"collected.json", [item.nodeid for item in items])
            def pytest_runtest_logreport(self, report):
                data = dict(nodeid=report.nodeid, when=report.when, outcome=report.outcome,
                    seconds=report.duration, subtest=is_subtest_report(report),
                    longrepr=str(report.longrepr) if report.failed else None)
                with (out/"nodes.jsonl").open("ab") as stream:
                    stream.write((json.dumps(data, sort_keys=True)+"\n").encode())
                    stream.flush()
                    os.fsync(stream.fileno())
        code = pytest.main(["-q", "-x", "--noconftest", "-p", "no:cacheprovider", "-o", "addopts=",
            "--basetemp", str(lane/"scratch/pytest"), "--junitxml", str(out/"junit.xml"), *args], plugins=[Capture()])
    else:
        raise ValueError("source worker task not registered")
    if boundary.denied or IO_DENIALS:
        save(out/"boundary-denials.json", dict(imports=boundary.denied, io=IO_DENIALS))
        return 1
    return int(code)


if __name__ == "__main__":
    raise SystemExit(main())
