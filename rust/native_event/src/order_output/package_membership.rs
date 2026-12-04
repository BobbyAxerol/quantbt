//! Owned native memberships, without execution or economic completion inference.
use pyo3::{
    prelude::*,
    types::{PyDict, PyList},
};
#[cfg(test)]
use quantbt_engine::orders::execution_v1::package_output::PackageExecutionOutputV1;

#[derive(Clone, Debug, PartialEq, Eq)]
pub(super) struct PackageAuditMembershipV1 {
    rows: Vec<PackageRow>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct PackageRow {
    package_id: u64,
    profile_revision: u64,
    account: u32,
    as_of: i64,
    actor_at: Option<i64>,
    physical_observed_at: Option<i64>,
    physical_valid_until: Option<i64>,
    stopped: bool,
    failed: bool,
    pending_atomic: bool,
    reason: Option<&'static str>,
    nodes: Vec<NodeRow>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct NodeRow {
    node_id: u64,
    orders: Vec<u64>,
    event_ids: Vec<u64>,
    received_reports: Vec<u64>,
    received_account_reports: Vec<u64>,
    disposition: &'static str,
    reason: Option<&'static str>,
    last_at: Option<i64>,
    physical_disposition: &'static str,
    physical_at: Option<i64>,
}

impl PackageAuditMembershipV1 {
    #[cfg(test)]
    pub(super) fn capture(rows: &[PackageExecutionOutputV1]) -> Option<Self> {
        // Refuse a partial audit projection, even when only a later row omitted audit.
        if rows.iter().any(|row| !row.audit) {
            return None;
        }
        Some(Self {
            rows: rows
                .iter()
                .map(|row| {
                    let state = &row.state;
                    PackageRow {
                        package_id: state.spec.package_id,
                        profile_revision: state.spec.profile_revision,
                        account: state.spec.account.0,
                        as_of: row.as_of,
                        actor_at: state.actor_at,
                        physical_observed_at: state.physical_observed_at,
                        physical_valid_until: state.physical_valid_until,
                        stopped: state.stopped,
                        failed: state.failed,
                        pending_atomic: state.pending_atomic,
                        reason: state.reason,
                        nodes: state
                            .nodes
                            .iter()
                            .map(|(&node_id, node)| NodeRow {
                                node_id,
                                orders: node.orders.clone(),
                                event_ids: node.event_ids.clone(),
                                received_reports: node.received_reports.iter().copied().collect(),
                                received_account_reports: node
                                    .received_account_reports
                                    .iter()
                                    .copied()
                                    .collect(),
                                disposition: node.disposition,
                                reason: node.reason,
                                last_at: node.last_at,
                                physical_disposition: node.physical_disposition,
                                physical_at: node.physical_at,
                            })
                            .collect(),
                    }
                })
                .collect(),
        })
    }

    pub(super) fn to_pydict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let output = PyDict::new(py);
        output.set_item("schema", "quantbt.package-audit-membership.v1")?;
        output.set_item("schema_version", 1_u32)?;
        let ordering = PyDict::new(py);
        for (field, order) in [
            ("rows", "input_order"),
            ("nodes", "BTreeMap:ascending_node_id"),
            ("orders", "Vec:original_order"),
            ("event_ids", "Vec:original_order"),
            ("received_reports", "BTreeSet:ascending_u64"),
            ("received_account_reports", "BTreeSet:ascending_u64"),
        ] {
            ordering.set_item(field, order)?;
        }
        output.set_item("ordering", ordering)?;
        let rows = PyList::empty(py);
        for row in &self.rows {
            let value = PyDict::new(py);
            value.set_item("package_id", row.package_id)?;
            value.set_item("profile_revision", row.profile_revision)?;
            value.set_item("account", row.account)?;
            value.set_item("as_of", row.as_of)?;
            value.set_item("actor_at", row.actor_at)?;
            value.set_item("physical_observed_at", row.physical_observed_at)?;
            value.set_item("physical_valid_until", row.physical_valid_until)?;
            value.set_item("stopped", row.stopped)?;
            value.set_item("failed", row.failed)?;
            value.set_item("pending_atomic", row.pending_atomic)?;
            value.set_item("reason", row.reason)?;
            let nodes = PyList::empty(py);
            for node in &row.nodes {
                let record = PyDict::new(py);
                record.set_item("node_id", node.node_id)?;
                // u64 goes directly to PyLong, never through signed or floating IDs.
                record.set_item("orders", PyList::new(py, node.orders.iter().copied())?)?;
                record.set_item(
                    "event_ids",
                    PyList::new(py, node.event_ids.iter().copied())?,
                )?;
                record.set_item(
                    "received_reports",
                    PyList::new(py, node.received_reports.iter().copied())?,
                )?;
                record.set_item(
                    "received_account_reports",
                    PyList::new(py, node.received_account_reports.iter().copied())?,
                )?;
                record.set_item("disposition", node.disposition)?;
                record.set_item("reason", node.reason)?;
                record.set_item("last_at", node.last_at)?;
                record.set_item("physical_disposition", node.physical_disposition)?;
                record.set_item("physical_at", node.physical_at)?;
                nodes.append(record)?;
            }
            value.set_item("nodes", nodes)?;
            rows.append(value)?;
        }
        output.set_item("rows", rows)?;
        Ok(output)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::order_output::packages::{PackageExecutionCore, audit_membership_test_rows};
    use pyo3::types::PyInt;

    fn field<'py>(value: &Bound<'py, PyAny>, name: &str) -> Bound<'py, PyAny> {
        value.get_item(name).unwrap()
    }

    fn uint(value: &Bound<'_, PyAny>, expected: u64) {
        assert!(value.is_instance_of::<PyInt>());
        assert_eq!(value.extract::<u64>().unwrap(), expected);
    }

    #[test]
    fn native_membership_preserves_vectors_sorted_sets_hierarchy_and_late_clocks() {
        let rows = audit_membership_test_rows();
        let captured = PackageAuditMembershipV1::capture(&rows).unwrap();
        let high = (1_u64 << 53) + 1;
        assert_eq!(captured.rows.len(), 2);
        assert_eq!(captured.rows[0].package_id, u64::MAX);
        assert_eq!(captured.rows[1].package_id, high);
        let package = &captured.rows[0];
        assert_eq!(package.profile_revision, high);
        assert_eq!(package.account, u32::MAX);
        assert_eq!(package.as_of, 1_000);
        assert_eq!(package.actor_at, Some(900));
        assert_eq!(package.physical_observed_at, Some(100));
        assert_eq!(package.physical_valid_until, Some(1_500));
        assert!(package.stopped && package.failed && package.pending_atomic);
        assert_eq!(package.reason, Some("LATE_RECEIPT"));
        assert_eq!(package.nodes.len(), 2);
        assert_eq!(rows[0].state.spec.nodes[0].node_id, u64::MAX);
        let node = &package.nodes[0];
        assert_eq!(node.node_id, high);
        assert_eq!(node.orders, [u64::MAX, high, u64::MAX, 0]);
        assert_eq!(node.event_ids, [high + 1, u64::MAX, 0, high + 1]);
        assert_eq!(node.received_reports, [0, high, u64::MAX]);
        assert_eq!(node.received_account_reports, [1, high + 2, u64::MAX]);
        assert_eq!(node.disposition, "SUBMITTED");
        assert_eq!(node.reason, Some("WAITING_RECEIPT"));
        assert_eq!(node.last_at, Some(900));
        assert_eq!(node.physical_disposition, "APPLIED");
        assert_eq!(node.physical_at, Some(100));
        let empty = &package.nodes[1];
        assert_eq!(empty.node_id, u64::MAX);
        assert!(empty.orders.is_empty() && empty.event_ids.is_empty());
        assert!(empty.received_reports.is_empty() && empty.received_account_reports.is_empty());
        assert_eq!(empty.last_at, None);
        assert_eq!(empty.physical_at, None);
        assert_eq!(empty.reason, None);
        assert!(rows[0].legs.is_empty() && rows[0].balances.is_empty());
        assert!(rows[0].state.trace.is_empty());
    }

    #[test]
    fn native_snapshot_survives_source_mutation_and_drop() {
        let mut rows = audit_membership_test_rows();
        let captured = PackageAuditMembershipV1::capture(&rows).unwrap();
        let expected = captured.clone();
        for row in &mut rows {
            row.state.nodes.clear();
            row.state.actor_at = None;
            row.state.physical_observed_at = None;
            row.state.reason = None;
            row.state.spec.package_id = 0;
        }
        drop(rows);
        assert_eq!(captured, expected);
    }

    #[test]
    fn method_returns_none_for_omitted_and_versioned_rows_for_explicit_empty() {
        Python::initialize();
        Python::attach(|py| {
            let mut rows = audit_membership_test_rows();
            let legacy = Py::new(py, PackageExecutionCore::adapt(&rows)).unwrap();
            assert!(
                legacy
                    .bind(py)
                    .call_method0("audit_membership_v1")
                    .unwrap()
                    .is_none()
            );
            rows[1].audit = false;
            let omitted =
                Py::new(py, PackageExecutionCore::adapt_with_audit_membership(&rows)).unwrap();
            assert!(
                omitted
                    .bind(py)
                    .call_method0("audit_membership_v1")
                    .unwrap()
                    .is_none()
            );
            let empty =
                Py::new(py, PackageExecutionCore::adapt_with_audit_membership(&[])).unwrap();
            // The attribute is a callable method, not a codec-enumerated property.
            assert!(
                empty
                    .bind(py)
                    .getattr("audit_membership_v1")
                    .unwrap()
                    .is_callable()
            );
            let value = empty.bind(py).call_method0("audit_membership_v1").unwrap();
            assert_eq!(
                field(&value, "schema").extract::<String>().unwrap(),
                "quantbt.package-audit-membership.v1"
            );
            assert_eq!(field(&value, "schema_version").extract::<u32>().unwrap(), 1);
            assert_eq!(field(&value, "rows").len().unwrap(), 0);
            assert_eq!(
                field(&field(&value, "ordering"), "received_reports")
                    .extract::<String>()
                    .unwrap(),
                "BTreeSet:ascending_u64"
            );
        });
    }

    #[test]
    fn method_preserves_exact_pylong_ids_native_keys_and_optional_actor_physical_clocks() {
        Python::initialize();
        Python::attach(|py| {
            let high = (1_u64 << 53) + 1;
            let mut rows = audit_membership_test_rows();
            rows[1].state.physical_observed_at = Some(0);
            let second_node = rows[1].state.nodes.get_mut(&high).unwrap();
            second_node.last_at = None;
            second_node.physical_at = Some(0);
            let parent =
                Py::new(py, PackageExecutionCore::adapt_with_audit_membership(&rows)).unwrap();
            let value = parent.bind(py).call_method0("audit_membership_v1").unwrap();
            let packages = field(&value, "rows");
            assert_eq!(packages.len().unwrap(), 2);
            let package = packages.get_item(0).unwrap();
            uint(&field(&package, "package_id"), u64::MAX);
            uint(&field(&package, "profile_revision"), high);
            uint(&field(&package, "account"), u64::from(u32::MAX));
            assert_eq!(field(&package, "actor_at").extract::<i64>().unwrap(), 900);
            assert_eq!(
                field(&package, "physical_observed_at")
                    .extract::<i64>()
                    .unwrap(),
                100
            );
            assert_eq!(
                field(&package, "reason").extract::<String>().unwrap(),
                "LATE_RECEIPT"
            );
            assert_eq!(package.len().unwrap(), 12);
            let nodes = field(&package, "nodes");
            let node = nodes.get_item(0).unwrap();
            uint(&field(&node, "node_id"), high);
            uint(&field(&nodes.get_item(1).unwrap(), "node_id"), u64::MAX);
            for (name, expected) in [
                ("orders", vec![u64::MAX, high, u64::MAX, 0]),
                ("event_ids", vec![high + 1, u64::MAX, 0, high + 1]),
                ("received_reports", vec![0, high, u64::MAX]),
                ("received_account_reports", vec![1, high + 2, u64::MAX]),
            ] {
                let ids = field(&node, name);
                assert_eq!(ids.extract::<Vec<u64>>().unwrap(), expected);
                for (index, expected) in expected.into_iter().enumerate() {
                    uint(&ids.get_item(index).unwrap(), expected);
                }
            }
            assert_eq!(field(&node, "last_at").extract::<i64>().unwrap(), 900);
            assert_eq!(field(&node, "physical_at").extract::<i64>().unwrap(), 100);
            assert_eq!(
                field(&node, "disposition").extract::<String>().unwrap(),
                "SUBMITTED"
            );
            assert_eq!(
                field(&node, "physical_disposition")
                    .extract::<String>()
                    .unwrap(),
                "APPLIED"
            );
            assert_eq!(
                field(&node, "reason").extract::<String>().unwrap(),
                "WAITING_RECEIPT"
            );
            assert_eq!(node.len().unwrap(), 10);
            for alias in ["order_ids", "report_ids", "actor_at", "actor_disposition"] {
                assert!(!node.contains(alias).unwrap(), "unexpected alias {alias}");
            }
            let empty = nodes.get_item(1).unwrap();
            for name in ["last_at", "physical_at", "reason"] {
                assert!(field(&empty, name).is_none());
            }
            let second = packages.get_item(1).unwrap();
            uint(&field(&second, "package_id"), high);
            assert!(field(&second, "actor_at").is_none());
            assert_eq!(
                field(&second, "physical_observed_at")
                    .extract::<i64>()
                    .unwrap(),
                0
            );
            assert!(field(&second, "physical_valid_until").is_none());
            assert!(field(&second, "reason").is_none());
            let node = field(&second, "nodes").get_item(0).unwrap();
            assert!(field(&node, "last_at").is_none());
            assert_eq!(field(&node, "physical_at").extract::<i64>().unwrap(), 0);
        });
    }

    #[test]
    fn method_keeps_optional_clocks_at_i64_extremes_without_zero_sentinels() {
        Python::initialize();
        Python::attach(|py| {
            let high = (1_u64 << 53) + 1;
            let mut rows = audit_membership_test_rows();
            rows[0].state.actor_at = Some(i64::MAX);
            rows[0].state.physical_observed_at = Some(i64::MIN);
            let node = rows[0].state.nodes.get_mut(&high).unwrap();
            node.last_at = Some(0);
            node.physical_at = None;
            let parent =
                Py::new(py, PackageExecutionCore::adapt_with_audit_membership(&rows)).unwrap();
            let value = parent.bind(py).call_method0("audit_membership_v1").unwrap();
            let package = field(&value, "rows").get_item(0).unwrap();
            assert_eq!(
                field(&package, "actor_at").extract::<i64>().unwrap(),
                i64::MAX
            );
            assert_eq!(
                field(&package, "physical_observed_at")
                    .extract::<i64>()
                    .unwrap(),
                i64::MIN
            );
            let node = field(&package, "nodes").get_item(0).unwrap();
            assert_eq!(field(&node, "last_at").extract::<i64>().unwrap(), 0);
            assert!(field(&node, "physical_at").is_none());
        });
    }

    #[test]
    fn method_nested_mutations_are_independent_and_values_survive_parent_drop() {
        Python::initialize();
        Python::attach(|py| {
            let high = (1_u64 << 53) + 1;
            let mut rows = audit_membership_test_rows();
            let parent =
                Py::new(py, PackageExecutionCore::adapt_with_audit_membership(&rows)).unwrap();
            rows[0].state.nodes.clear();
            drop(rows);
            let first = parent.bind(py).call_method0("audit_membership_v1").unwrap();
            let second = parent.bind(py).call_method0("audit_membership_v1").unwrap();
            assert!(!first.is(&second));
            let first_packages = field(&first, "rows");
            let first_package = first_packages.get_item(0).unwrap();
            let node = field(&first_package, "nodes").get_item(0).unwrap();
            let collections = [
                field(&node, "orders"),
                field(&node, "event_ids"),
                field(&node, "received_reports"),
                field(&node, "received_account_reports"),
            ];
            for (index, collection) in collections.iter().enumerate() {
                for other in &collections[index + 1..] {
                    assert!(!collection.is(other));
                }
            }
            assert!(!first_packages.is(field(&second, "rows")));
            assert!(!field(&first, "ordering").is(field(&second, "ordering")));
            field(&node, "orders").set_item(0, 7_u64).unwrap();
            field(&node, "event_ids").call_method0("clear").unwrap();
            field(&node, "received_reports")
                .call_method1("append", (7_u64,))
                .unwrap();
            field(&node, "received_account_reports")
                .set_item(0, 7_u64)
                .unwrap();
            node.set_item("physical_at", -1).unwrap();
            first_package.set_item("reason", "changed").unwrap();
            field(&first, "ordering")
                .set_item("nodes", "changed")
                .unwrap();
            // Equal membership contents in another package still have distinct lists.
            let sibling = first_packages.get_item(1).unwrap();
            let sibling_node = field(&sibling, "nodes").get_item(0).unwrap();
            uint(
                &field(&sibling_node, "orders").get_item(0).unwrap(),
                u64::MAX,
            );
            let again = parent.bind(py).call_method0("audit_membership_v1").unwrap();
            assert!(second.eq(&again).unwrap());
            drop(parent);
            let package = field(&again, "rows").get_item(0).unwrap();
            uint(&field(&package, "package_id"), u64::MAX);
            let node = field(&package, "nodes").get_item(0).unwrap();
            assert_eq!(
                field(&node, "orders").extract::<Vec<u64>>().unwrap(),
                [u64::MAX, high, u64::MAX, 0]
            );
            assert_eq!(
                field(&node, "event_ids").extract::<Vec<u64>>().unwrap(),
                [high + 1, u64::MAX, 0, high + 1]
            );
            assert_eq!(
                field(&node, "received_reports")
                    .extract::<Vec<u64>>()
                    .unwrap(),
                [0, high, u64::MAX]
            );
            assert_eq!(
                field(&node, "received_account_reports")
                    .extract::<Vec<u64>>()
                    .unwrap(),
                [1, high + 2, u64::MAX]
            );
            assert_eq!(field(&node, "physical_at").extract::<i64>().unwrap(), 100);
            assert_eq!(
                field(&package, "reason").extract::<String>().unwrap(),
                "LATE_RECEIPT"
            );
            assert_eq!(
                field(&field(&again, "ordering"), "nodes")
                    .extract::<String>()
                    .unwrap(),
                "BTreeMap:ascending_node_id"
            );
        });
    }
}
