use super::*;
use crate::financial_output::FinancialReplayOutputCore;
use pyo3::types::PyInt;
use quantbt_domain::quantity_contract::{PriceDomain, RoundingMode};
use quantbt_engine::account::native_currency::*;

#[path = "financial_audit_account_test_fixture.rs"]
mod fixture;

fn plan() -> FinancialAuditPlanV1 {
    FinancialAuditPlanV1 {
        opening_at: 0,
        as_of: 100,
        profile_revision: u64::MAX,
        budget: FinancialAuditBudgetV1::new(512, 1024, 256, 4096).unwrap(),
        maximum_auxiliary_rows: 1024,
        page_rows: 64,
        maximum_page_cells: 4096,
        modeled_action_receipts: false,
        modeled_terminal_handoff: false,
        modeled_working_handoff: false,
    }
}

fn output(owner: &FinancialAccountV1) -> FinancialReplayOutputCore {
    FinancialReplayOutputCore::adapt(owner, None, owner.operation_count(), Some(0), "COMPLETE")
}

#[test]
fn optional_revised_capture_failure_preserves_original_audit_contract() {
    let (owner, _) = fixture::fixture();
    let mut observation = plan().observe_account(&owner);
    observation.revised = Some(Err("revised-only capacity".into()));
    let mut root = output(&owner);
    assert!(
        root.attach_audit(plan(), observation).is_ok(),
        "optional revised capture must not fail an otherwise complete original audit"
    );
    Python::initialize();
    Python::attach(|py| {
        let root = Py::new(py, root).unwrap();
        let original = root
            .call_method0(py, "financial_audit_metadata_v1")
            .unwrap();
        assert_eq!(
            field(original.bind(py), "capture_status")
                .extract::<String>()
                .unwrap(),
            "COMPLETE"
        );
        let revised = root
            .call_method0(py, "financial_revised_audit_metadata_v1")
            .unwrap();
        assert_eq!(
            field(revised.bind(py), "capture_status")
                .extract::<String>()
                .unwrap(),
            "PARTIAL"
        );
        assert!(
            root.call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", 0, 1, 64)
            )
            .is_ok()
        );
        assert!(
            root.call_method1(
                py,
                "financial_revised_audit_page_v1",
                ("account.plan_accounts", 0, 1, 64)
            )
            .is_err()
        );
    });
}

fn field<'py>(value: &Bound<'py, PyAny>, name: &str) -> Bound<'py, PyAny> {
    value.get_item(name).unwrap()
}

#[test]
fn default_output_omits_audit_and_never_claims_an_empty_complete_population() {
    let (owner, _) = fixture::fixture();
    let root = output(&owner);
    assert!(root.audit_facts.is_none());
    Python::initialize();
    Python::attach(|py| {
        let root = Py::new(py, root).unwrap();
        assert!(
            root.call_method0(py, "financial_audit_metadata_v1")
                .unwrap()
                .bind(py)
                .is_none()
        );
        assert!(
            root.call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", 0, 1, 64)
            )
            .is_err()
        );
    });
}

#[test]
fn retained_carry_trace_population_is_not_total_order_dispatch_work() {
    use quantbt_engine::account::carry::{CarryDispositionV1, CarryReportV1, CarryTraceV1};

    let (owner, _) = fixture::fixture();
    let mut root = output(&owner);
    assert_eq!(root.carry_trace_rows_v1, 0);
    let report = CarryReportV1 {
        visited: 18,
        trace: vec![1001, 1002]
            .into_iter()
            .enumerate()
            .map(|(index, event_id)| CarryTraceV1 {
                event_id,
                economic_at: 7 + index as i64,
                available_at: 7 + index as i64,
                account: Some(fixture::A),
                currency: Some(fixture::Q),
                eligible_count: 3,
                amount_count: if index == 0 { 0 } else { -30 },
                requested_count: 999,
                disposition: CarryDispositionV1::Applied,
            })
            .collect(),
        ..Default::default()
    };
    root.attach_carry(report, vec![]);
    assert_eq!(root.carry_visited, 18);
    assert_eq!(root.carry_trace_rows_v1, 2);
    Python::initialize();
    Python::attach(|py| {
        let root = Py::new(py, root).unwrap();
        let count = root
            .getattr(py, "carry_trace_rows_v1")
            .unwrap()
            .extract::<usize>(py)
            .unwrap();
        let trace = root.getattr(py, "carry_trace").unwrap();
        assert_eq!(count, 2);
        assert_eq!(trace.bind(py).len().unwrap(), 9 * count);
        assert!(root.bind(py).setattr("carry_trace_rows_v1", 18).is_err());
    });
}

#[test]
fn explicit_metadata_and_pages_bind_actual_owner_and_preserve_full_native_postings() {
    let (owner, snapshot) = fixture::fixture();
    let mut root = output(&owner);
    root.attach_audit(plan(), plan().observe_account(&owner))
        .unwrap();
    Python::initialize();
    Python::attach(|py| {
        let root = Py::new(py, root).unwrap();
        let metadata = root
            .call_method0(py, "financial_audit_metadata_v1")
            .unwrap();
        let metadata = metadata.bind(py);
        assert_eq!(
            field(metadata, "financial_status")
                .extract::<String>()
                .unwrap(),
            "COMPLETE"
        );
        assert!(metadata.get_item("request_status").is_err());
        assert_eq!(
            field(metadata, "schema").extract::<String>().unwrap(),
            "quantbt.financial-audit.v1"
        );
        assert_eq!(
            field(metadata, "capture_status")
                .extract::<String>()
                .unwrap(),
            "COMPLETE"
        );
        assert_eq!(
            field(metadata, "account_owner").extract::<u64>().unwrap(),
            snapshot.owner()
        );
        assert_eq!(
            field(metadata, "profile_revision")
                .extract::<u64>()
                .unwrap(),
            u64::MAX
        );
        assert_eq!(
            field(
                &field(metadata, "groups").get_item("carry_package").unwrap(),
                "status"
            )
            .extract::<String>()
            .unwrap(),
            "NOT_APPLICABLE"
        );
        let page = root
            .call_method1(
                py,
                "financial_audit_page_v1",
                ("account.position_postings", 0, 1, 64),
            )
            .unwrap();
        let page = page.bind(py);
        assert_eq!(
            field(page, "schema").extract::<String>().unwrap(),
            "quantbt.financial-audit-page.v1"
        );
        assert_eq!(field(page, "schema_version").extract::<u32>().unwrap(), 1);
        assert_eq!(
            field(page, "account_owner").extract::<u64>().unwrap(),
            snapshot.owner()
        );
        let row = field(page, "rows").get_item(0).unwrap();
        assert_eq!(
            field(&row, "before_realized_native_count")
                .extract::<i64>()
                .unwrap(),
            37
        );
        assert_eq!(
            field(&row, "after_realized_native_count")
                .extract::<i64>()
                .unwrap(),
            2037
        );
        let id = field(&row, "operation_id");
        assert!(id.is_instance_of::<PyInt>());
        assert_eq!(id.extract::<u64>().unwrap(), u64::MAX);
    });
}

#[test]
fn failed_carry_capture_preserves_account_pages_and_original_failure_reason() {
    let (owner, _) = fixture::fixture();
    let mut observed = plan().observe_account(&owner);
    observed.carry = Some(Err("declared auxiliary capacity failed".into()));
    let mut root = output(&owner);
    assert!(
        root.attach_audit(plan(), observed)
            .unwrap_err()
            .contains("auxiliary capacity")
    );
    assert!(root.audit_facts.is_some());
    Python::initialize();
    Python::attach(|py| {
        let root = Py::new(py, root).unwrap();
        let metadata = root
            .call_method0(py, "financial_audit_metadata_v1")
            .unwrap();
        assert_eq!(
            field(metadata.bind(py), "capture_status")
                .extract::<String>()
                .unwrap(),
            "PARTIAL"
        );
        let page = root
            .call_method1(
                py,
                "financial_audit_page_v1",
                ("account.terminal_balances", 0, 1, 64),
            )
            .unwrap();
        assert_eq!(field(page.bind(py), "rows").len().unwrap(), 1);
        assert!(
            root.call_method1(py, "financial_audit_page_v1", ("carry.borrow", 0, 1, 64))
                .is_err()
        );
    });
}

#[test]
fn account_capacity_failure_remains_partial_not_zero_or_a_second_financial_run() {
    let (owner, _) = fixture::fixture();
    let before = owner.state().clone();
    let mut small = plan();
    small.budget = FinancialAuditBudgetV1::new(1, 1, 1, 1).unwrap();
    let mut root = output(&owner);
    assert!(
        root.attach_audit(small, small.observe_account(&owner))
            .is_err()
    );
    assert_eq!(owner.state(), &before);
    assert_eq!(root.accepted_operations, owner.operation_count());
    Python::initialize();
    Python::attach(|py| {
        let root = Py::new(py, root).unwrap();
        let metadata = root
            .call_method0(py, "financial_audit_metadata_v1")
            .unwrap();
        assert_eq!(
            field(metadata.bind(py), "capture_status")
                .extract::<String>()
                .unwrap(),
            "PARTIAL"
        );
        assert_eq!(
            field(
                &field(metadata.bind(py), "groups")
                    .get_item("account")
                    .unwrap(),
                "status"
            )
            .extract::<String>()
            .unwrap(),
            "FAILED"
        );
        assert!(
            root.call_method1(
                py,
                "financial_audit_page_v1",
                ("account.operations", 0, 1, 64)
            )
            .is_err()
        );
    });
}

#[test]
fn returned_metadata_and_pages_are_detached_from_owner_and_other_reads() {
    let (owner, _) = fixture::fixture();
    let mut root = output(&owner);
    root.attach_audit(plan(), plan().observe_account(&owner))
        .unwrap();
    drop(owner);
    Python::initialize();
    Python::attach(|py| {
        let root = Py::new(py, root).unwrap();
        let metadata = root
            .call_method0(py, "financial_audit_metadata_v1")
            .unwrap();
        field(metadata.bind(py), "page_limits")
            .set_item("page_rows", 1)
            .unwrap();
        let again = root
            .call_method0(py, "financial_audit_metadata_v1")
            .unwrap();
        assert_eq!(
            field(&field(again.bind(py), "page_limits"), "page_rows")
                .extract::<usize>()
                .unwrap(),
            64
        );
        let page = root
            .call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", 0, 1, 64),
            )
            .unwrap();
        field(page.bind(py), "rows")
            .get_item(0)
            .unwrap()
            .set_item("account", 999)
            .unwrap();
        let again = root
            .call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", 0, 1, 64),
            )
            .unwrap();
        assert_eq!(
            field(
                &field(again.bind(py), "rows").get_item(0).unwrap(),
                "account"
            )
            .extract::<u32>()
            .unwrap(),
            fixture::A.0
        );
    });
}

#[test]
fn exact_page_types_and_configured_limits_reject_without_truncation() {
    let (owner, _) = fixture::fixture();
    let mut limits = plan();
    limits.page_rows = 1;
    limits.maximum_page_cells = 64;
    let mut root = output(&owner);
    root.attach_audit(limits, limits.observe_account(&owner))
        .unwrap();
    Python::initialize();
    Python::attach(|py| {
        let root = Py::new(py, root).unwrap();
        assert!(
            root.call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", 0, 1, 15)
            )
            .is_ok()
        );
        for args in [
            ("account.plan_accounts", 0, 1, 14),
            ("account.plan_accounts", 0, 2, 64),
            ("account.plan_accounts", 0, 1, 65),
            ("account.plan_accounts", 3, 1, 64),
            ("unknown", 0, 1, 64),
        ] {
            assert!(
                root.call_method1(py, "financial_audit_page_v1", args)
                    .is_err()
            );
        }
        assert!(
            root.call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", true, 1, 64)
            )
            .is_err()
        );
        assert!(
            root.call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", 0, true, 64)
            )
            .is_err()
        );
        assert!(
            root.call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", 0, 1, true)
            )
            .is_err()
        );
        assert!(
            root.call_method1(
                py,
                "financial_audit_page_v1",
                ("account.plan_accounts", 0.0, 1, 64)
            )
            .is_err()
        );
    });
}
