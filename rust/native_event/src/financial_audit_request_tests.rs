//! Cold-ingress PyO3 tests for financial audit requests.
//! Real SDK records/validators are loaded from source, never an account runtime.

use super::{FinancialAuditPlanV1, lower, page_arguments, request_v2, validate_component};
use pyo3::{
    exceptions::PyValueError,
    prelude::*,
    types::{PyDict, PyModule},
};
use quantbt_engine::account::native_currency::FinancialAuditBudgetV1;
use std::{
    ffi::CString,
    panic::{AssertUnwindSafe, catch_unwind, resume_unwind},
    sync::Mutex,
};

static SDK_SOURCE_LOCK: Mutex<()> = Mutex::new(());

const SDK_SOURCE: &str = r#"
from contextlib import contextmanager
from importlib.abc import MetaPathFinder
from importlib.machinery import ModuleSpec
from pathlib import Path
from types import ModuleType, SimpleNamespace
import sys

class NoRuntime(MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'_quantbt_native', 'quantbt_native', 'numba', 'optuna'}:
            raise AssertionError('cold SDK fixture attempted runtime import: ' + fullname)
        if fullname in {'quantbt.core.engine', 'quantbt.core.event', 'quantbt.core.vectorized'}:
            raise AssertionError('cold SDK fixture attempted engine facade: ' + fullname)
        return None

@contextmanager
def sdk_source(source_root):
    root = Path(source_root).resolve()
    def owned(name):
        return name == 'quantbt' or name.startswith('quantbt.')
    saved = {name: module for name, module in sys.modules.copy().items() if owned(name)}
    blocker = NoRuntime()
    bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        for name in saved:
            del sys.modules[name]
        sys.meta_path.insert(0, blocker)
        # Match the financial_transport source harness: skip eager initializers,
        # but import the actual SDK modules, dataclasses and strict tree walker.
        for name, relative in (('quantbt', ''), ('quantbt.core', 'core'),
                               ('quantbt.contracts', 'contracts')):
            package = ModuleType(name)
            package.__path__ = [str(root / relative)]
            package.__package__ = name
            package.__spec__ = ModuleSpec(name, loader=None, is_package=True)
            sys.modules[name] = package
            if '.' in name:
                parent, attribute = name.rsplit('.', 1)
                setattr(sys.modules[parent], attribute, package)
        from dataclasses import fields
        from quantbt.core import financial_audit as audit
        from quantbt.core import financial_replay as replay
        from quantbt.core import financial_transport as transport
        for module in (audit, replay, transport):
            assert Path(module.__file__).resolve() == root / 'core' / (module.__name__.rsplit('.', 1)[1] + '.py')
        assert transport.FinancialAuditedReplayRequestV2 is audit.FinancialAuditedReplayRequestV2

        class Integer(int):
            pass
        class Text(str):
            pass

        def plan(**changes):
            values = dict(opening_at=-4, maximum_operations=17,
                maximum_cash_postings=19, maximum_position_postings=23,
                maximum_state_cells=29, maximum_auxiliary_rows=31,
                page_rows=7, maximum_page_cells=137)
            values.update(changes)
            return audit.FinancialAuditPlanV1(**values)

        def legacy(**changes):
            values = dict(accounts=(0,), currencies=(replay.FinancialCurrency('0.01'),),
                operations=(), as_of=10, reporting_currency=0,
                fx=(replay.FinancialPrice(1.0, 0, 0),), profile_revision=2**64 - 1)
            values.update(changes)
            return replay.FinancialReplayRequest(**values)

        def audited(**changes):
            return audit.FinancialAuditedReplayRequestV2.from_financial(
                legacy(retention='audit'), audit_plan=plan(**changes))

        def alter(value, name, replacement):
            object.__setattr__(value, name, replacement)
            return value

        def clone_as(value, subclass):
            result = object.__new__(subclass)
            for item in fields(value):
                object.__setattr__(result, item.name, getattr(value, item.name))
            return result

        class Legacy(replay.FinancialReplayRequest):
            pass
        class Audited(audit.FinancialAuditedReplayRequestV2):
            pass
        class Plan(audit.FinancialAuditPlanV1):
            pass

        def reserved(value):
            return alter(clone_as(legacy(), Legacy), 'audit_plan', value)

        yield dict(locals(), SimpleNamespace=SimpleNamespace)
    finally:
        for name in tuple(sys.modules):
            if owned(name):
                del sys.modules[name]
        sys.modules.update(saved)
        if blocker in sys.meta_path:
            sys.meta_path.remove(blocker)
        sys.dont_write_bytecode = bytecode
"#;

fn with_sdk(test: impl for<'py> FnOnce(Python<'py>, &Bound<'py, PyDict>)) {
    // Imports can release the GIL while the fixture owns the canonical SDK modules.
    // Take the lock before attaching so a waiting test never holds the GIL.
    let guard = SDK_SOURCE_LOCK.lock().unwrap();
    Python::initialize();
    let result = Python::attach(|py| {
        let source = CString::new(SDK_SOURCE).unwrap();
        let module = PyModule::from_code(
            py,
            source.as_c_str(),
            c"financial_audit_request_fixture.py",
            c"_financial_audit_request_fixture",
        )
        .unwrap();
        let context = module
            .getattr("sdk_source")
            .unwrap()
            .call1((concat!(env!("CARGO_MANIFEST_DIR"), "/../../src/quantbt"),))
            .unwrap();
        let scope = context
            .call_method0("__enter__")
            .unwrap()
            .cast_into::<PyDict>()
            .unwrap();
        // Restore canonical modules even when a Rust assertion panics.
        let result = catch_unwind(AssertUnwindSafe(|| test(py, &scope)));
        context
            .call_method1("__exit__", (py.None(), py.None(), py.None()))
            .unwrap();
        result
    });
    drop(guard);
    if let Err(payload) = result {
        resume_unwind(payload);
    }
}

fn eval<'py>(py: Python<'py>, scope: &Bound<'py, PyDict>, expression: &str) -> Bound<'py, PyAny> {
    let source = CString::new(expression).unwrap();
    py.eval(source.as_c_str(), Some(scope), Some(scope))
        .unwrap()
}

fn value_error<T: std::fmt::Debug>(py: Python<'_>, result: PyResult<T>, message: &str) {
    let error = result.expect_err(message);
    assert!(error.is_instance_of::<PyValueError>(py), "{error}");
    assert!(error.to_string().contains(message), "{error}");
}

#[test]
fn exact_sdk_v2_validates_and_lowers_each_declared_field_losslessly() {
    with_sdk(|py, scope| {
        let request = eval(py, scope, "audited()");
        assert!(request_v2(&request).unwrap());
        assert!(validate_component(&request).unwrap());
        let lowered = lower(&request).unwrap().unwrap();
        assert_eq!((lowered.opening_at, lowered.as_of), (-4, 10));
        assert_eq!(lowered.profile_revision, u64::MAX);
        assert_eq!(
            lowered.budget,
            FinancialAuditBudgetV1::new(17, 19, 23, 29).unwrap()
        );
        assert_eq!(
            (
                lowered.maximum_auxiliary_rows,
                lowered.page_rows,
                lowered.maximum_page_cells
            ),
            (31, 7, 137)
        );
        assert_eq!(
            request
                .getattr("schema_version")
                .unwrap()
                .extract::<u32>()
                .unwrap(),
            2
        );
        assert_eq!(
            request
                .getattr("retention")
                .unwrap()
                .extract::<String>()
                .unwrap(),
            "audit"
        );
    });
}

#[test]
fn legacy_v1_including_audit_retention_never_implicitly_requests_v2() {
    with_sdk(|py, scope| {
        for expression in [
            "legacy()",
            "legacy(retention='audit')",
            "clone_as(legacy(), Legacy)",
        ] {
            let request = eval(py, scope, expression);
            assert!(!request_v2(&request).unwrap(), "{expression}");
            assert!(!validate_component(&request).unwrap(), "{expression}");
            assert!(lower(&request).unwrap().is_none(), "{expression}");
        }
    });
}

#[test]
fn older_sdk_without_audited_class_keeps_v1_but_rejects_audit_downcast() {
    with_sdk(|py, scope| {
        let old = eval(py, scope, "legacy()");
        let audited = eval(py, scope, "audited()");
        eval(
            py,
            scope,
            "delattr(transport, 'FinancialAuditedReplayRequestV2')",
        );
        assert!(!request_v2(&old).unwrap());
        assert!(!validate_component(&old).unwrap());
        assert!(lower(&old).unwrap().is_none());
        value_error(py, request_v2(&audited), "no audit downcast");
        value_error(py, validate_component(&audited), "no audit downcast");
        value_error(py, lower(&audited), "no audit downcast");
    });
}

#[test]
fn reserved_audit_field_and_duck_typed_roots_are_not_legacy_fallbacks() {
    with_sdk(|py, scope| {
        for expression in [
            "reserved(None)",
            "reserved(plan())",
            "reserved('unknown')",
            "SimpleNamespace(audit_plan=None)",
            "SimpleNamespace(**{item.name: getattr(audited(), item.name) for item in fields(audited())})",
        ] {
            let request = eval(py, scope, expression);
            value_error(py, request_v2(&request), "no audit downcast");
            value_error(py, validate_component(&request), "no audit downcast");
            value_error(py, lower(&request), "no audit downcast");
        }
    });
}

#[test]
fn audited_subclass_is_rejected_even_with_all_real_sdk_fields() {
    with_sdk(|py, scope| {
        let request = eval(py, scope, "clone_as(audited(), Audited)");
        value_error(py, request_v2(&request), "no audit subclass");
        value_error(py, validate_component(&request), "no audit subclass");
        value_error(py, lower(&request), "no audit subclass");
    });
}

#[test]
fn validation_rechecks_tampered_root_and_plan_schema_after_identity_match() {
    with_sdk(|py, scope| {
        for (target, versions) in [
            (
                "request",
                ["1", "3", "True", "2.0", "'2'", "Integer(2)", "None"],
            ),
            (
                "request.audit_plan",
                ["0", "2", "True", "1.0", "'1'", "Integer(1)", "None"],
            ),
        ] {
            for version in versions {
                let request = eval(py, scope, "audited()");
                scope.set_item("request", &request).unwrap();
                eval(
                    py,
                    scope,
                    &format!("alter({target}, 'schema_version', {version})"),
                );
                assert!(request_v2(&request).unwrap());
                value_error(py, validate_component(&request), "SCHEMA_VERSION_MISMATCH");
                // lower is downstream of strict validation, not a schema validator.
            }
        }
    });
}

#[test]
fn validation_rejects_plan_subclasses_and_untyped_plan_replacements() {
    with_sdk(|py, scope| {
        for replacement in [
            "clone_as(plan(), Plan)",
            "SimpleNamespace(**{item.name: getattr(plan(), item.name) for item in fields(plan())})",
            "None",
        ] {
            let request = eval(
                py,
                scope,
                &format!("alter(audited(), 'audit_plan', {replacement})"),
            );
            assert!(request_v2(&request).unwrap());
            value_error(py, validate_component(&request), "financial.audit_plan");
        }
    });
}

#[test]
fn validation_walks_real_sdk_components_instead_of_only_the_audit_header() {
    with_sdk(|py, scope| {
        for (field, replacement) in [
            ("accounts", "(True,)"),
            ("operations", "[]"),
            ("currencies", "(SimpleNamespace(quantum='0.01'),)"),
        ] {
            let request = eval(
                py,
                scope,
                &format!("alter(audited(), '{field}', {replacement})"),
            );
            value_error(
                py,
                validate_component(&request),
                &format!("financial.{field}"),
            );
        }
    });
}

#[test]
fn validation_requires_explicit_exact_audit_retention_after_tampering() {
    with_sdk(|py, scope| {
        for retention in ["'score'", "'compact'", "Text('audit')", "None"] {
            let request = eval(
                py,
                scope,
                &format!("alter(audited(), 'retention', {retention})"),
            );
            value_error(py, validate_component(&request), "retention");
        }
    });
}

#[test]
fn lower_rejects_zero_capture_budgets_and_invalid_page_capacities() {
    with_sdk(|py, scope| {
        for (field, values) in [
            ("maximum_operations", &["0"][..]),
            ("maximum_cash_postings", &["0"][..]),
            ("maximum_position_postings", &["0"][..]),
            ("maximum_state_cells", &["0"][..]),
            ("maximum_auxiliary_rows", &["0"][..]),
            ("page_rows", &["0", "65"][..]),
            ("maximum_page_cells", &["0", "4097"][..]),
        ] {
            for value in values {
                let request = eval(py, scope, "audited()");
                scope.set_item("request", &request).unwrap();
                eval(
                    py,
                    scope,
                    &format!("alter(request.audit_plan, '{field}', {value})"),
                );
                value_error(py, validate_component(&request), field);
                value_error(py, lower(&request), "financial audit:");
            }
        }
    });
}

#[test]
fn lower_requires_exact_nonnegative_native_capacity_for_every_budget_field() {
    with_sdk(|py, scope| {
        for field in [
            "maximum_operations",
            "maximum_cash_postings",
            "maximum_position_postings",
            "maximum_state_cells",
            "maximum_auxiliary_rows",
            "page_rows",
            "maximum_page_cells",
        ] {
            for value in [
                "True",
                "False",
                "Integer(1)",
                "1.0",
                "'1'",
                "None",
                "-1",
                "2**200",
            ] {
                let request = eval(py, scope, "audited()");
                scope.set_item("request", &request).unwrap();
                eval(
                    py,
                    scope,
                    &format!("alter(request.audit_plan, '{field}', {value})"),
                );
                let expected = if value == "-1" || value == "2**200" {
                    "integer is outside native capacity"
                } else {
                    "expected exact Python integer"
                };
                value_error(py, lower(&request), expected);
            }
        }
    });
}

#[test]
fn lower_checks_horizon_without_clipping_and_accepts_equal_cutoff() {
    with_sdk(|py, scope| {
        let equal = eval(py, scope, "audited(opening_at=10)");
        assert!(validate_component(&equal).unwrap());
        let lowered = lower(&equal).unwrap().unwrap();
        assert_eq!((lowered.opening_at, lowered.as_of), (10, 10));
        for expression in [
            "alter(audited(), 'as_of', -5)",
            "alter(audited(), 'audit_plan', alter(plan(), 'opening_at', 11))",
        ] {
            let request = eval(py, scope, expression);
            value_error(py, validate_component(&request), "opening_at");
            value_error(py, lower(&request), "invalid audit horizon/capacity");
        }
        for (expression, expected) in [
            (
                "alter(audited(opening_at=-(2**63)), 'as_of', -(2**63))",
                i64::MIN,
            ),
            ("alter(audited(), 'as_of', 2**63 - 1)", i64::MAX),
        ] {
            let request = eval(py, scope, expression);
            assert!(validate_component(&request).unwrap());
            assert_eq!(lower(&request).unwrap().unwrap().as_of, expected);
        }
    });
}

#[test]
fn lower_does_not_wrap_overflowing_clocks_or_profile_revision() {
    with_sdk(|py, scope| {
        for expression in [
            "alter(audited(), 'as_of', 2**63)",
            "alter(audited(), 'as_of', -(2**63) - 1)",
            "alter(audited(), 'audit_plan', alter(plan(), 'opening_at', 2**63))",
            "alter(audited(), 'audit_plan', alter(plan(), 'opening_at', -(2**63) - 1))",
            "alter(audited(), 'profile_revision', -1)",
            "alter(audited(), 'profile_revision', 2**64)",
        ] {
            assert!(lower(&eval(py, scope, expression)).is_err(), "{expression}");
        }
    });
}

fn page_plan() -> FinancialAuditPlanV1 {
    FinancialAuditPlanV1 {
        opening_at: -4,
        as_of: 10,
        profile_revision: 1,
        budget: FinancialAuditBudgetV1::new(17, 19, 23, 29).unwrap(),
        maximum_auxiliary_rows: 31,
        page_rows: 7,
        maximum_page_cells: 137,
        modeled_action_receipts: false,
        modeled_terminal_handoff: false,
        modeled_working_handoff: false,
    }
}

fn with_scalars(test: impl for<'py> FnOnce(Python<'py>, &Bound<'py, PyDict>)) {
    Python::initialize();
    Python::attach(|py| {
        let scope = PyDict::new(py);
        py.run(c"class Integer(int): pass\nclass Text(str): pass\nclass Coercible:\n    def __index__(self): raise AssertionError('must not coerce')\n    def __str__(self): raise AssertionError('must not coerce')\n", Some(&scope), Some(&scope)).unwrap();
        scope.set_item("native_max", usize::MAX).unwrap();
        test(py, &scope);
    });
}

fn page<'py>(
    py: Python<'py>,
    scope: &Bound<'py, PyDict>,
    expressions: [&str; 4],
    plan: FinancialAuditPlanV1,
) -> PyResult<(String, usize, usize, usize)> {
    let [section, start, limit, cells] = expressions.map(|expression| eval(py, scope, expression));
    page_arguments(&section, &start, &limit, &cells, plan)
}

#[test]
fn page_arguments_preserve_exact_values_at_configured_and_native_boundaries() {
    with_scalars(|py, scope| {
        for (expressions, expected) in [
            (
                ["'operations'", "0", "1", "4"],
                ("operations".to_owned(), 0, 1, 4),
            ),
            (
                ["'operations'", "native_max", "7", "137"],
                ("operations".to_owned(), usize::MAX, 7, 137),
            ),
        ] {
            assert_eq!(page(py, scope, expressions, page_plan()).unwrap(), expected);
        }
        let plan = FinancialAuditPlanV1 {
            page_rows: 64,
            maximum_page_cells: 4096,
            ..page_plan()
        };
        assert_eq!(
            page(py, scope, ["'cash_postings'", "2", "64", "4096"], plan).unwrap(),
            ("cash_postings".to_owned(), 2, 64, 4096)
        );
    });
}

#[test]
fn page_section_requires_exact_string_and_never_coerces_subclasses_or_objects() {
    with_scalars(|py, scope| {
        for section in [
            "Text('operations')",
            "b'operations'",
            "None",
            "0",
            "Coercible()",
        ] {
            value_error(
                py,
                page(py, scope, [section, "0", "1", "4"], page_plan()),
                "expected exact section string",
            );
        }
    });
}

#[test]
fn every_page_numeric_argument_requires_exact_int_without_coercion() {
    with_scalars(|py, scope| {
        for index in 1..4 {
            for value in [
                "True",
                "False",
                "Integer(4)",
                "4.0",
                "'4'",
                "Text('4')",
                "None",
                "Coercible()",
            ] {
                let mut expressions = ["'operations'", "0", "1", "4"];
                expressions[index] = value;
                value_error(
                    py,
                    page(py, scope, expressions, page_plan()),
                    "expected exact Python integer",
                );
            }
        }
    });
}

#[test]
fn every_page_numeric_argument_rejects_negative_and_overflowing_integers() {
    with_scalars(|py, scope| {
        for index in 1..4 {
            for value in ["-1", "native_max + 1", "2**200"] {
                let mut expressions = ["'operations'", "0", "1", "4"];
                expressions[index] = value;
                value_error(
                    py,
                    page(py, scope, expressions, page_plan()),
                    "integer is outside native capacity",
                );
            }
        }
    });
}

#[test]
fn page_limits_reject_zero_identity_header_only_and_over_plan_without_clipping() {
    with_scalars(|py, scope| {
        for (limit, cells) in [
            ("0", "4"),
            ("8", "4"),
            ("64", "137"),
            ("65", "137"),
            ("1", "0"),
            ("1", "1"),
            ("1", "2"),
            ("1", "3"),
            ("1", "138"),
            ("1", "4096"),
            ("1", "4097"),
        ] {
            value_error(
                py,
                page(py, scope, ["'operations'", "0", limit, cells], page_plan()),
                "page limits exceed configured audit plan or identity header",
            );
        }
    });
}
