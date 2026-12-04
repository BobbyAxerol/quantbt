"""Cold catalogue tests only: no endpoint, account, wheel, or native imports."""
import ast
import hashlib
import importlib.util
from pathlib import Path
import sys
import traceback
from types import CodeType, FunctionType
import unittest


ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "tools/q121_runtime/packet_public/error_catalog_v2.py"
SPEC = importlib.util.spec_from_file_location("_packet_error_catalog_v2_cold", MODULE)
catalog = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = catalog
SPEC.loader.exec_module(catalog)


def table(source):
    raw = source.encode("utf-8")
    return catalog.source_literal_table({"fixture.rs": raw},
        pins={"fixture.rs": hashlib.sha256(raw).hexdigest()})


class MessageTests(unittest.TestCase):
    def test_zero_argument_source_enclosure_and_bound(self):
        self.assertEqual(len(catalog.NO_ARGUMENT_CODES), 15)
        for code in catalog.NO_ARGUMENT_CODES - catalog.STATIC_EXCLUDED_CODES:
            for value in ("None", "Some(0)", "Some(18446744073709551615)"):
                message = code + catalog.SUFFIX + value
                parsed = catalog.parse_message(message)
                self.assertEqual(parsed["variant"], code)
                self.assertLessEqual(parsed["message_bytes"], 70)
                self.assertFalse(parsed["reachable_whitelist"])
        maximum = "CommittedOutputIncomplete; failed_operation=Some(18446744073709551615)"
        self.assertEqual(len(maximum.encode()), catalog.ZERO_ARGUMENT_MESSAGE_BYTES)

    def test_canonical_u64_only(self):
        invalid = ("Some()", "Some(00)", "Some(01)", "Some(+1)", "Some(-1)",
                   "Some(18446744073709551616)", "Some(" + "0" * 3000 + ")",
                   "Some( 1)", "Some(1 )", "Some(1)\n", "none", "None ",
                   "Some(\u0661)")
        for marker in invalid:
            with self.subTest(marker=marker[:40]), self.assertRaises(catalog.Uncertified):
                catalog.parse_message("Overflow" + catalog.SUFFIX + marker)

    def test_no_callback_risk_prefix_or_injected_fault(self):
        for reason in ("financial order session: Overflow",
                       "risk assessment failed after financial replay: Overflow",
                       "InjectedPrecommit", "MemoryError", "UNKNOWN"):
            with self.subTest(reason=reason), self.assertRaises(catalog.Uncertified):
                catalog.parse_message(reason + catalog.SUFFIX + "None")

    def test_exact_arity_and_registered_literals(self):
        literals = table('const A: &str = "financial replay version";\n'
                         'const B: &str = "NUMERIC_OVERFLOW";')
        examples = (
            ('InvalidInput("financial replay version")', ("financial replay version",)),
            ('NumericContract("NUMERIC_OVERFLOW", "financial replay version")',
             ("NUMERIC_OVERFLOW", "financial replay version")),
        )
        for reason, arguments in examples:
            result = catalog.parse_message(reason + catalog.SUFFIX + "None", literals=literals)
            self.assertEqual(result["arguments"], arguments)
        for reason in ('InvalidInput("unknown")', 'InvalidInput("financial replay version", "NUMERIC_OVERFLOW")',
                       'NumericContract("financial replay version")',
                       'NumericContract("NUMERIC_OVERFLOW","financial replay version")'):
            with self.subTest(reason=reason), self.assertRaises(catalog.Uncertified):
                catalog.parse_message(reason + catalog.SUFFIX + "None", literals=literals)

    def test_missing_table_is_not_an_open_regex(self):
        with self.assertRaises(catalog.Uncertified):
            catalog.parse_message('InvalidInput("financial replay version"); failed_operation=None')

    def test_escaped_debug_strings_are_exact(self):
        literals = table(r'const A: &str = "a\"b\\c\n\0\u{1}";')
        reason = 'InvalidInput("a\\"b\\\\c\\n\\0\\u{1}")'
        parsed = catalog.parse_message(reason + catalog.SUFFIX + "None", literals=literals)
        self.assertEqual(parsed["arguments"], ('a"b\\c\n\0\x01',))


class SourceTableTests(unittest.TestCase):
    def test_lexical_enclosure_comments_raw_char_lifetime_and_continuation(self):
        source = ('// "not a literal"\n/* outer /* "nested" */ */\n'
                  'const A: &\'static str = "alpha"; const C: char = \'"\';\n'
                  'const B: &str = r##"raw "quoted" value"##;\n'
                  'const D: &str = "con\\\n   tinued";')
        literals = table(source)
        self.assertEqual(literals.values, frozenset(("alpha", 'raw "quoted" value', "continued")))
        self.assertIn("STATIC_ARGUMENT_FLOW_UNPROVED", literals.unproved)
        self.assertIn("SOURCE_ROSTER_CLOSURE_UNPROVED", literals.unproved)
        self.assertFalse(literals.maxima()["parameterized_source_domain_closed"])

    def test_source_pin_mismatch_rejected(self):
        with self.assertRaises(catalog.Uncertified):
            catalog.source_literal_table({"fixture.rs": b'"x"'}, pins={"fixture.rs": "0" * 64})

    def test_macro_byte_and_non_ascii_terms_remain_held(self):
        literals = table('concat!("a", "b"); b"bytes"; "\\u{e9}";')
        self.assertIn("MACRO_STATIC_STRING_FLOW_UNPROVED", literals.unproved)
        self.assertIn("BYTE_STRING_STATIC_FLOW_UNPROVED", literals.unproved)
        self.assertIn("RUST_NON_ASCII_DEBUG_UNPROVED", literals.unproved)

    def test_finite_maxima_are_for_enclosure_not_reachability(self):
        literals = table('"x"; "a\\nb";')
        bounds = literals.maxima()
        self.assertEqual(bounds["ascii_debug_interior_bytes"], len(r"a\nb"))
        self.assertEqual(bounds["invalid_input_message_bytes"], 61 + len(r"a\nb"))
        self.assertEqual(bounds["numeric_contract_message_bytes"], 68 + 2 * len(r"a\nb"))
        self.assertEqual(bounds["ascii_enclosure_message_bytes"], max(70, 61 + 4, 68 + 8))

    def test_reference_pins_and_inspected_examples(self):
        pins = dict(catalog.REFERENCE_PINS)
        current = {path: (ROOT / path).read_bytes() for path in pins}
        replay_path = "rust/crates/quantbt-engine/src/account/native_currency/replay.rs"
        replay_digest = "bf9d74229f31fa88e5e3ef286902b705ef62237c404c13a58729464df46b85e0"
        replay = (ROOT / replay_path).read_bytes()
        sources = current
        if any(hashlib.sha256(raw).hexdigest() != pins[path] for path, raw in current.items()):
            from tests.metrics.source_guard import committed_blob

            with self.assertRaisesRegex(catalog.Uncertified, "SOURCE_PIN_MISMATCH"):
                catalog.source_literal_table(current, pins=pins)
            commit = "663ee2ac41ce676cecb7143b655cfe0718586098"
            sources = {path: committed_blob(commit, path, digest) for path, digest in pins.items()}
            replay = committed_blob(commit, replay_path, replay_digest)
        for path, digest in pins.items():
            self.assertEqual(hashlib.sha256(sources[path]).hexdigest(), digest)
        self.assertEqual(hashlib.sha256(replay).hexdigest(), replay_digest)
        replay = replay.decode("utf-8")
        for value in catalog.KNOWN_SOURCE_EXAMPLES:
            self.assertIn('"' + value + '"', replay)


class MarkerTests(unittest.TestCase):
    def test_absence_is_not_present_null(self):
        error = ValueError("Overflow; failed_operation=None")
        record, partial = catalog.exception_fields(error)
        self.assertIsNone(partial)
        self.assertEqual(record["attributes"]["failed_operation"], dict(present=False, value=None))
        owner = object()
        error.quantbt_financial_partial = owner
        error.failed_operation = None
        error.uncertain_operation = None
        record, partial = catalog.exception_fields(error, native=owner)
        self.assertIs(partial, owner)
        self.assertEqual(record["attributes"]["failed_operation"], dict(present=True, value=None))

    def test_partial_owner_and_marker_message_match(self):
        error = ValueError("CommittedOutputIncomplete; failed_operation=Some(7)")
        error.quantbt_financial_partial = object()
        error.failed_operation = 7
        error.uncertain_operation = 7
        record, partial = catalog.exception_fields(error)
        self.assertIs(partial, error.quantbt_financial_partial)
        self.assertEqual(record["args"], list(error.args))
        with self.assertRaises(catalog.Uncertified):
            catalog.exception_fields(error, native=object())
        error.failed_operation = 8
        with self.assertRaises(catalog.Uncertified):
            catalog.exception_fields(error)

    def test_missing_attachments_unknown_notes_and_bool_markers_rejected(self):
        missing = ValueError("Overflow; failed_operation=Some(7)")
        with self.assertRaises(catalog.Uncertified):
            catalog.exception_fields(missing)
        for marker in (True, -1, 1 << 64):
            error = ValueError("Overflow; failed_operation=None")
            error.quantbt_financial_partial = object()
            error.failed_operation = None
            error.uncertain_operation = marker
            with self.assertRaises(catalog.Uncertified):
                catalog.exception_fields(error)
        error = ValueError("Overflow; failed_operation=None")
        error.add_note("not a native financial attachment")
        with self.assertRaises(catalog.Uncertified):
            catalog.exception_fields(error)

    def test_io_oom_getter_and_chained_errors_are_not_financial_domain(self):
        for error in (OSError("disk"), MemoryError(), ValueError(catalog.SIGNED_ALIAS_ERROR)):
            with self.assertRaises(catalog.Uncertified):
                catalog.exception_fields(error)
        error = ValueError("Overflow; failed_operation=None")
        error.__cause__ = RuntimeError("outside domain")
        with self.assertRaises(catalog.Uncertified):
            catalog.exception_fields(error)
        self.assertEqual(catalog.FIXED_REQUEST_GETTER_ERRORS, ())


def fixture_bindings(*, omit_backtest=False, omit_catcher=False):
    source = (
        "def _run(endpoint, request):\n"
        "    try:\n"
        "        return invoke(endpoint, request), None\n"
        "    except BaseException as error:\n"
        "        return None, error\n"
        "def invoke(endpoint, request):\n"
        "    return endpoint.simulate(financial_request=request)\n"
        "def simulate(financial_request):\n"
        "    return backtest(financial_request)\n"
        "def backtest(request):\n"
        "    return run_native_financial_orders(request)\n"
        "def run_native_financial_orders(request):\n"
        "    return run_financial_replay(request)\n"
        "def run_financial_replay(request):\n"
        "    return run_financial_account_v1(request)\n"
    ).encode()
    compiled = compile(source, "/sealed/fixture.py", "exec", dont_inherit=True,
                       optimize=sys.flags.optimize)
    functions = {value.co_name: FunctionType(value, {}) for value in compiled.co_consts
                 if isinstance(value, CodeType)}
    names = ("_run", "invoke", "simulate", "backtest",
             "run_native_financial_orders", "run_financial_replay")
    if omit_backtest:
        names = tuple(name for name in names if name != "backtest")
    if omit_catcher:
        names = tuple(name for name in names if name != "_run")
    bindings = tuple(catalog.FrameBinding("fixture.py", functions[name]) for name in names)
    return bindings, {"fixture.py": source}, {"fixture.py": hashlib.sha256(source).hexdigest()}


class TracebackTests(unittest.TestCase):
    def test_code_binding_preserves_provenance_and_rejects_mutation(self):
        code = fixture_bindings()[0][0].function.__code__
        self.assertTrue(catalog._same_code(code, code.replace()))
        for change in ({"co_filename": "/other.py"}, {"co_firstlineno": code.co_firstlineno+1},
                       {"co_name": "other"}, {"co_consts": (None, "changed")}):
            with self.subTest(change=tuple(change)):
                self.assertFalse(catalog._same_code(code, code.replace(**change)))

    def test_unbound_terms_hold_without_8192_default(self):
        result = catalog.certificate()
        self.assertEqual(result["status"], "HOLD_ERROR_DOMAIN")
        self.assertFalse(result["actual_source_certified"])
        self.assertIsNone(result["traceback"]["traceback_bytes"])
        self.assertIn("WORKER_NOT_BOUND", result["unproved"])
        self.assertEqual(result["unexpected_error"], "UNCERTIFIED")
        self.assertEqual(result["traceback"]["schema"], catalog.TRACEBACK_SCHEMA)
        self.assertEqual(result["traceback"]["expected_functions"], [
            "_run", "invoke", "simulate", "backtest",
            "run_native_financial_orders", "run_financial_replay",
        ])

    def test_no_imports_of_financial_or_native_modules(self):
        tree = ast.parse(MODULE.read_bytes())
        roots = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                roots.add((node.module or "").split(".")[0])
        self.assertLessEqual(roots, {"__future__", "ast", "dataclasses", "hashlib", "marshal",
                                     "re", "sys", "traceback", "types"})

    def test_absent_formatter_and_worker_hold(self):
        plan = catalog.bind_traceback((), sources={}, pins={}, formatter_source=b"")
        self.assertTrue(plan.unproved)
        self.assertIsNone(plan.bound(70)["traceback_bytes"])

    def test_six_frame_catcher_cursor_enumeration_and_missing_frames(self):
        source = Path(traceback.__file__).read_bytes()
        if sys.version_info[:2] != (3, 12) or hashlib.sha256(source).hexdigest() != catalog.FORMATTER_SHA256:
            self.skipTest("exact CPython 3.12 formatter is not this interpreter")
        frames, sources, pins = fixture_bindings()
        plan = catalog.bind_traceback(frames, sources=sources, pins=pins, formatter_source=source)
        self.assertEqual(plan.unproved, ())
        bound = plan.bound(70)
        self.assertEqual(bound["frame_count"], 6)
        self.assertEqual(bound["schema"], catalog.TRACEBACK_SCHEMA)
        expected = len("Traceback (most recent call last):\nValueError: \n".encode())
        expected += 70 + sum(frame.rendered_bytes for frame in plan.frames)
        self.assertEqual(bound["traceback_bytes"], expected)
        frames, sources, pins = fixture_bindings(omit_backtest=True)
        missing = catalog.bind_traceback(frames, sources=sources, pins=pins, formatter_source=source)
        self.assertIn("STATIC_FRAME_CHAIN_UNBOUND", missing.unproved)
        frames, sources, pins = fixture_bindings(omit_catcher=True)
        missing = catalog.bind_traceback(frames, sources=sources, pins=pins, formatter_source=source)
        self.assertIn("STATIC_FRAME_CHAIN_UNBOUND", missing.unproved)

    def test_traceback_capture_never_accepts_an_unbound_or_shortened_plan(self):
        with self.assertRaises(catalog.Uncertified):
            catalog.capture_exception(ValueError("Overflow; failed_operation=None"),
                                      plan=catalog.TracebackPlan())


if __name__ == "__main__":
    unittest.main()
