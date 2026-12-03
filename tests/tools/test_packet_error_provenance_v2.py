"""Cold source-only tests; no endpoint, account, wheel, or native imports."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
PACKET_A_SOURCE_COMMIT = "9f7655f31ffd4aae3f5c0a1a101b0081f0768625"
MODULE = ROOT / "tools/q121_runtime/packet_public/error_provenance_v2.py"
SPEC = importlib.util.spec_from_file_location("_packet_error_provenance_v2_cold", MODULE)
provenance = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = provenance
SPEC.loader.exec_module(provenance)


def historical_snapshot():
    metadata_paths = [path for path, _ in provenance.EXPECTED_METADATA]
    paths = subprocess.check_output(
        ["git", "ls-tree", "-r", "-z", "--name-only", PACKET_A_SOURCE_COMMIT, "--",
         *provenance.SOURCE_ROOTS, *provenance.BUILD_SCRIPT_PATHS, *metadata_paths],
        cwd=ROOT,
    ).decode("utf-8").split("\0")
    files = [path for path in paths if provenance.roster_candidate(path) or path in metadata_paths]
    archive = subprocess.check_output(
        ["git", "archive", "--format=tar", PACKET_A_SOURCE_COMMIT, "--", *files], cwd=ROOT,
    )
    with tempfile.TemporaryDirectory(prefix="quantbt-packet-a-source-") as directory:
        root = Path(directory)
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tree:
            for name in files:
                member = tree.getmember(name)
                assert member.isfile(), name
                source = tree.extractfile(member)
                assert source is not None, name
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with source:
                    path.write_bytes(source.read())
        return provenance.read_snapshot(root)


class FrozenTableTests(unittest.TestCase):
    def test_exact_roster_and_reference_checksums(self):
        self.assertEqual(len(provenance.SOURCE_PINS), 165)
        self.assertEqual(tuple(sorted(provenance.SOURCE_PINS)), provenance.SOURCE_PINS)
        self.assertEqual(len({path for path, _ in provenance.SOURCE_PINS}), 165)
        canonical = provenance.canonical_roster_bytes(provenance.SOURCE_PINS)
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), provenance.SOURCE_ROSTER_SHA256)
        self.assertEqual(provenance.SOURCE_ROSTER_SHA256,
                         "e2cbe90da53144426ebf35bff2256995b618573dbbddf8a3a8d037ea46368950")
        self.assertEqual(dict(provenance.SOURCE_PINS)[provenance.QUANTITY],
                         "f2d0a7b6ab4b70e4508bdd7d0bc6b47b0c2d022a0ae93aba41d7a75217354b4c")
        self.assertEqual(sum("/quantbt-engine/" in path for path, _ in provenance.SOURCE_PINS), 152)
        self.assertEqual(sum("/quantbt-domain/" in path for path, _ in provenance.SOURCE_PINS), 13)

    def test_roster_predicate_is_case_sensitive_component_exclusion(self):
        for path in ("rust/crates/quantbt-engine/src/lib.rs",
                     "rust/crates/quantbt-domain/src/quantity_contract.rs",
                     "rust/crates/quantbt-engine/src/Tests.rs"):
            self.assertTrue(provenance.roster_candidate(path))
        for path in ("rust/crates/quantbt-engine/src/foo_tests.rs",
                     "rust/crates/quantbt-engine/src/test_support.rs",
                     "rust/crates/quantbt-engine/src/tests/fixture.rs",
                     "rust/crates/quantbt-engine/src/contest.rs",
                     "rust/crates/quantbt-engine/src/lib.RS"):
            self.assertFalse(provenance.roster_candidate(path))

    def test_frozen_constructor_helper_counts(self):
        self.assertEqual(sum(count for _, count in provenance.DIRECT_LITERAL_COUNTS), 436)
        self.assertEqual(sum(count for _, count in provenance.HELPER_LITERAL_COUNTS), 277)
        self.assertEqual(sum(count for _, count in provenance.FORWARDER_CALL_TOTALS), 277)
        forwards = [item for item in provenance.NONLITERAL_WITNESSES if item[3] == "forward"]
        self.assertEqual(len(forwards), 7)
        self.assertEqual(len(provenance.NONLITERAL_WITNESSES), 19)
        self.assertEqual(len(provenance.INVALID_INPUT_LITERALS), 637)
        self.assertEqual(len(set(provenance.INVALID_INPUT_LITERALS)), 637)
        self.assertEqual(max(map(len, provenance.INVALID_INPUT_LITERALS)), 107)
        self.assertIn(
            "fee-volume profile requires order-bound executions; direct market facts need explicit volume reconciliation",
            provenance.INVALID_INPUT_LITERALS)
        self.assertEqual(61 + max(map(len, provenance.INVALID_INPUT_LITERALS)), 168)

    def test_numeric_pairs_slashes_are_single_literal_fields(self):
        fields = dict(provenance.NUMERIC_ERROR_FIELDS)
        self.assertEqual(fields["INVALID_BUDGET"], ("budget/price/rate",))
        self.assertEqual(fields["INVALID_LOTS"], ("steps", "steps/ratios"))
        self.assertNotIn(("INVALID_BUDGET", "price"), provenance.NUMERIC_ERROR_PAIRS)
        self.assertEqual(len(provenance.NUMERIC_ERROR_PAIRS), 33)
        self.assertEqual(len(set(provenance.NUMERIC_ERROR_PAIRS)), 33)
        self.assertEqual(len(provenance.NUMERIC_CONTRACT_PAIRS), 29)
        self.assertFalse(any(code == "NUMERIC_OVERFLOW" for code, _ in provenance.NUMERIC_CONTRACT_PAIRS))
        self.assertEqual(max(68 + len(code) + len(field)
                             for code, field in provenance.NUMERIC_CONTRACT_PAIRS), 105)
        self.assertTrue(all(value.isascii() for value in provenance.ARGUMENT_ENCLOSURE))


class LexicalGuardTests(unittest.TestCase):
    def test_comments_raw_strings_chars_and_lifetimes_do_not_create_producers(self):
        source = (
            '// InvalidInput(dynamic())\n'
            '/* outer /* NumericContract(x, y) */ */\n'
            'let s = r##"InvalidInput(fake)"##;\n'
            'let c = \'"\'; let lifetime: &\'static str = "literal";\n'
            'FinancialErrorV1::InvalidInput("real");\n'
        )
        tokens = provenance._tokens(source)
        calls = [token for token in tokens if token.kind == "ident" and token.text == "InvalidInput"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0].line, 5)

    def test_exact_plain_literal_arity_and_no_dynamic_argument_fallback(self):
        tokens = provenance._tokens('invalid("literal");')
        args, _ = provenance._arguments(tokens, 1)
        self.assertEqual(provenance._literal(args[0]), "literal")
        for source in (
            'FinancialErrorV1::InvalidInput(Box::leak(input.into_boxed_str()));',
            'FinancialErrorV1::InvalidInput(std::any::type_name::<u64>());',
            'FinancialErrorV1::InvalidInput("constant".trim());',
            'FinancialErrorV1::InvalidInput(concat!("a", "b"));',
            'FinancialErrorV1::NumericContract("new", "pair");',
            'invalid(reason);',
            'bad("one", "two");',
            'invalid("escaped\\nargument");',
            'FinancialErrorV1::InvalidInput("a" | "b");',
        ):
            with self.subTest(source=source), self.assertRaises(provenance.Unknown):
                provenance._constructor_census({"unregistered.rs": provenance._tokens(source)})

    def test_unknown_macro_leak_and_external_numeric_struct_rejected(self):
        for source in (
            'let x = Box::leak(s);',
            'unsafe { f(); }',
            'include_str!("dynamic.txt");',
            'concat!("a", "b");',
            'std::any::type_name::<u64>();',
            'NumericError { code: "x", field: "y" }',
            'fn unregistered() -> NumericError { factory() }',
        ):
            with self.subTest(source=source), self.assertRaises(provenance.Unknown):
                provenance._generation_gate({"unregistered.rs": provenance._tokens(source)})

    def test_unterminated_lexical_inputs_are_unknown(self):
        for source in ('/* unfinished', '"unfinished', 'r##"unfinished'):
            with self.subTest(source=source), self.assertRaises(provenance.Unknown):
                provenance._tokens(source)


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live_report = provenance.qualify(ROOT)
        if cls.live_report["source_closed"]:
            cls.sources, cls.metadata, cls.build_scripts = provenance.read_snapshot(ROOT)
        else:
            cls.sources, cls.metadata, cls.build_scripts = historical_snapshot()

    def test_actual_pinned_source_snapshot_closes_only_fixed_path_provenance(self):
        report = provenance.validate_snapshot(self.sources, metadata=self.metadata,
                                              build_scripts=self.build_scripts)
        self.assertEqual(report["status"], "QUALIFIED_FIXED_PATH_ERROR_PROVENANCE", report)
        self.assertTrue(report["source_closed"])
        self.assertEqual(report["unproved"], [])
        self.assertEqual(report["constructors"], dict(direct=436, helper=277, distinct=637))
        self.assertEqual(report["numeric"], dict(factory_calls=40, pairs=33, contract_pairs=29))
        self.assertEqual(report["max_message_bytes"], dict(
            argument_free=70, invalid_input=168, numeric_contract=105, all=168))
        self.assertFalse(report["reachable_whitelist"])
        self.assertEqual(report["account_status"], "FAIL_FOR_EVERY_FINANCIAL_EXCEPTION")
        self.assertEqual(report["native_execution"], "NOT_AUTHORIZED")
        self.assertIn("TRACEBACK_BINDING", report["external_obligations"])
        self.assertEqual(len(report["metadata_pins"]), 2)
        if not self.live_report["source_closed"]:
            self.assertEqual(self.live_report["status"], "UNKNOWN")
            self.assertEqual(self.live_report["unexpected_error"], "UNCERTIFIED")
            self.assertEqual(self.live_report["native_execution"], "NOT_AUTHORIZED")
            self.assertEqual(len(self.live_report["unproved"]), 1)
            self.assertIn(self.live_report["unproved"][0], (
                "SOURCE_ROSTER_MISMATCH", "SOURCE_PIN_MISMATCH",
                "CARGO_METADATA_MISMATCH", "BUILD_SCRIPT_GATE_UNPROVED",
            ))

    def test_changed_missing_or_extra_source_is_unknown(self):
        path = provenance.QUANTITY
        changed = dict(self.sources)
        changed[path] += b"\n"
        report = provenance.validate_snapshot(changed, metadata=self.metadata, build_scripts=())
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertIn("SOURCE_PIN_MISMATCH", report["unproved"])
        missing = dict(self.sources)
        del missing[path]
        extra = dict(self.sources, **{"rust/crates/quantbt-engine/src/unregistered.rs": b""})
        for sources in (missing, extra):
            report = provenance.validate_snapshot(sources, metadata=self.metadata, build_scripts=())
            self.assertEqual(report["status"], "UNKNOWN")
            self.assertFalse(report["source_closed"])
            self.assertEqual(report["unproved"], ["SOURCE_ROSTER_MISMATCH"])

    def test_metadata_and_no_build_gates_are_required(self):
        changed = dict(self.metadata)
        path = "rust/crates/quantbt-engine/Cargo.toml"
        changed[path] += b"\n[build-dependencies]\n"
        for metadata, builds, reason in (
            (changed, (), "CARGO_METADATA_MISMATCH"),
            (self.metadata, None, "BUILD_SCRIPT_GATE_UNPROVED"),
            (self.metadata, ("rust/crates/quantbt-engine/build.rs",), "BUILD_SCRIPT_GATE_UNPROVED"),
        ):
            report = provenance.validate_snapshot(self.sources, metadata=metadata, build_scripts=builds)
            self.assertEqual(report["status"], "UNKNOWN")
            self.assertEqual(report["unexpected_error"], "UNCERTIFIED")
            self.assertEqual(report["account_status"], "FAIL_FOR_EVERY_FINANCIAL_EXCEPTION")
            self.assertEqual(report["unproved"], [reason])

    def test_literal_and_pair_tables_have_canonical_serializations(self):
        literal_bytes = json.dumps(provenance.INVALID_INPUT_LITERALS, ensure_ascii=True,
                                   separators=(",", ":")).encode("ascii")
        pair_bytes = json.dumps(provenance.NUMERIC_ERROR_PAIRS, ensure_ascii=True,
                                separators=(",", ":")).encode("ascii")
        self.assertGreater(len(literal_bytes), 0)
        self.assertGreater(len(pair_bytes), 0)
        self.assertEqual(len(hashlib.sha256(literal_bytes).hexdigest()), 64)
        self.assertEqual(len(hashlib.sha256(pair_bytes).hexdigest()), 64)


if __name__ == "__main__":
    unittest.main()
