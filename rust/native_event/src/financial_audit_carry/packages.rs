//! Bounded package audit membership, preserving original native ordering.
use super::*;

fn optional_tag(value: Option<&'static str>) -> Cell {
    value.map_or(Cell::Null, T)
}

/// No allocation, cloning, sorting, or row indexing occurs before this succeeds.
pub(super) fn source_count(
    carry_rows: usize,
    packages: &[PackageExecutionOutputV1],
    maximum: usize,
) -> FinancialResult<usize> {
    if maximum == 0 {
        return Err(FinancialErrorV1::InvalidInput(
            "carry/package auxiliary budget",
        ));
    }
    let mut total = 0;
    charge(&mut total, carry_rows, maximum)?;
    charge(&mut total, packages.len(), maximum)?;
    for package in packages {
        if !package.audit {
            return Err(FinancialErrorV1::InvalidInput(
                "package audit membership not retained",
            ));
        }
        charge(&mut total, package.state.nodes.len(), maximum)?;
        for node in package.state.nodes.values() {
            for count in [
                node.orders.len(),
                node.event_ids.len(),
                node.received_reports.len(),
                node.received_account_reports.len(),
            ] {
                charge(&mut total, count, maximum)?;
            }
        }
    }
    Ok(total)
}

/// This projection covers membership, not the package specification, trace,
/// residual model, aggregate legs/balances/matches or completion flags. Package
/// rows retain input order, nodes native key order, Vec members original order
/// (including duplicates), and received-report sets ascending native ID order.
/// Node attempts, requested/allocated counts and net_outputs are not membership.
pub(super) fn index_packages(sections: &mut [Section], packages: &[PackageExecutionOutputV1]) {
    for (package_row, package) in packages.iter().enumerate() {
        let state = &package.state;
        push(
            sections,
            "package.headers",
            vec![
                ("package_row", I(package_row)),
                ("package_id", U(state.spec.package_id)),
                ("profile_revision", U(state.spec.profile_revision)),
                ("account", U(u64::from(state.spec.account.0))),
                ("as_of", S(package.as_of)),
                ("actor_at", optional_s(state.actor_at)),
                (
                    "physical_observed_at",
                    optional_s(state.physical_observed_at),
                ),
                (
                    "physical_valid_until",
                    optional_s(state.physical_valid_until),
                ),
                ("stopped", B(state.stopped)),
                ("failed", B(state.failed)),
                ("pending_atomic", B(state.pending_atomic)),
                ("reason", optional_tag(state.reason)),
            ],
        );
        for (&node_id, node) in &state.nodes {
            push(
                sections,
                "package.nodes",
                vec![
                    ("package_row", I(package_row)),
                    ("node_id", U(node_id)),
                    ("disposition", T(node.disposition)),
                    ("reason", optional_tag(node.reason)),
                    ("last_at", optional_s(node.last_at)),
                    ("physical_disposition", T(node.physical_disposition)),
                    ("physical_at", optional_s(node.physical_at)),
                ],
            );
            for (section, ids) in [
                ("package.orders", &node.orders),
                ("package.events", &node.event_ids),
            ] {
                index_members(sections, section, package_row, node_id, ids.iter().copied());
            }
            index_members(
                sections,
                "package.received_reports",
                package_row,
                node_id,
                node.received_reports.iter().copied(),
            );
            index_members(
                sections,
                "package.received_account_reports",
                package_row,
                node_id,
                node.received_account_reports.iter().copied(),
            );
        }
    }
}

fn index_members(
    sections: &mut [Section],
    section: &str,
    package_row: usize,
    node_id: u64,
    ids: impl Iterator<Item = u64>,
) {
    for (ordinal, id) in ids.enumerate() {
        push(
            sections,
            section,
            vec![
                ("package_row", I(package_row)),
                ("node_id", U(node_id)),
                ("ordinal", I(ordinal)),
                ("id", U(id)),
            ],
        );
    }
}
