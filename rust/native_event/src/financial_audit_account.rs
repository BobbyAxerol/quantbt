//! Detached bounded projections of one immutable native account capture.
use crate::financial_audit_operations::FinancialOperationPagesV1;
use pyo3::{
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_domain::quantity_contract::{PriceDomain, RoundingMode};
use quantbt_engine::account::native_currency::*;
use std::sync::Arc;

pub(crate) fn hedge_audit_side(side: PositionSideV1) -> Option<&'static str> {
    match side {
        PositionSideV1::Net => None,
        PositionSideV1::Long => Some("long"),
        PositionSideV1::Short => Some("short"),
    }
}

fn extra_side_cell(key: PositionKeyV1) -> usize {
    usize::from(split_position_key_v1(key).is_ok_and(|(_, _, side)| side != PositionSideV1::Net))
}

const SECTIONS: [&str; 20] = [
    "account.operations",
    "account.fees",
    "account.resources",
    "account.plan_accounts",
    "account.plan_currencies",
    "account.plan_instruments",
    "account.opening_balances",
    "account.terminal_balances",
    "account.opening_positions",
    "account.terminal_positions",
    "account.opening_reservations",
    "account.terminal_reservations",
    "account.opening_reservation_resources",
    "account.terminal_reservation_resources",
    "account.opening_transfer_claims",
    "account.terminal_transfer_claims",
    "account.cash_postings",
    "account.position_postings",
    "account.capital_flows",
    "account.discrepancies",
];

#[derive(Debug)]
struct StateIndex {
    balances: Vec<BalanceKeyV1>,
    positions: Vec<PositionKeyV1>,
    reservations: Vec<u64>,
    resources: Vec<(u64, usize)>,
    claims: Vec<u64>,
}

fn charge(total: &mut usize, extra: usize, maximum: usize) -> FinancialResult<()> {
    *total = total.checked_add(extra).ok_or(FinancialErrorV1::Overflow)?;
    if *total > maximum {
        return Err(FinancialErrorV1::Capacity);
    }
    Ok(())
}

impl StateIndex {
    fn capture(state: &FinancialStateV1, used: &mut usize, cap: usize) -> FinancialResult<Self> {
        // Validate the complete index footprint before allocating any index.
        for size in [
            state.balances.len(),
            state.positions.len(),
            state.reservations.len(),
            state.transfer_claims.len(),
        ] {
            charge(used, size, cap)?;
        }
        let mut resources = 0;
        for reservation in state.reservations.values() {
            charge(used, reservation.remaining.len(), cap)?;
            charge(&mut resources, reservation.remaining.len(), cap)?;
        }
        let mut result = Self {
            balances: state.balances.keys().copied().collect(),
            positions: state.positions.keys().copied().collect(),
            reservations: state.reservations.keys().copied().collect(),
            resources: Vec::with_capacity(resources),
            claims: state.transfer_claims.keys().copied().collect(),
        };
        for (&key, reservation) in &state.reservations {
            result
                .resources
                .extend((0..reservation.remaining.len()).map(|ordinal| (key, ordinal)));
        }
        Ok(result)
    }
}

#[derive(Debug)]
pub(crate) struct FinancialAccountPagesV1 {
    snapshot: Arc<FinancialAuditSnapshotV1>,
    operations: FinancialOperationPagesV1,
    opening: StateIndex,
    terminal: StateIndex,
    sizes: [usize; 20],
}

fn invalid(error: FinancialErrorV1) -> PyErr {
    pyo3::exceptions::PyValueError::new_err(format!("audit account page: {error}"))
}

impl FinancialAccountPagesV1 {
    pub(crate) fn capture(snapshot: Arc<FinancialAuditSnapshotV1>) -> FinancialResult<Self> {
        let counts = snapshot.counts();
        let encoding_cap = counts
            .operation_rows()
            .checked_add(counts.state_cells())
            .ok_or(FinancialErrorV1::Overflow)?;
        // The operation codec requires a positive cap even for a complete empty tape.
        let operations =
            FinancialOperationPagesV1::capture(snapshot.operations(), encoding_cap.max(1))?;
        let mut fees = 0;
        let mut resources = 0;
        for root in snapshot.operations() {
            let mut current = Some(root);
            while let Some(op) = current {
                charge(&mut fees, op.fees.len(), counts.state_cells())?;
                if let Some(use_) = &op.reservation {
                    charge(
                        &mut resources,
                        use_.required_remainder.len(),
                        counts.state_cells(),
                    )?;
                }
                if let FinancialOperationKindV1::Reserve(reserve) = &op.kind {
                    charge(
                        &mut resources,
                        reserve.remaining.len(),
                        counts.state_cells(),
                    )?;
                }
                current = match &op.kind {
                    FinancialOperationKindV1::Correction { replacement, .. } => {
                        Some(replacement.as_ref())
                    }
                    _ => None,
                };
            }
        }
        let mut used = 0;
        let opening =
            StateIndex::capture(snapshot.opening_state(), &mut used, counts.state_cells())?;
        let terminal =
            StateIndex::capture(snapshot.terminal_state(), &mut used, counts.state_cells())?;
        let plan = snapshot.plan();
        let sizes = [
            counts.operation_rows(),
            fees,
            resources,
            plan.accounts.len(),
            plan.currencies.len(),
            plan.instruments.len(),
            opening.balances.len(),
            terminal.balances.len(),
            opening.positions.len(),
            terminal.positions.len(),
            opening.reservations.len(),
            terminal.reservations.len(),
            opening.resources.len(),
            terminal.resources.len(),
            opening.claims.len(),
            terminal.claims.len(),
            snapshot.cash_postings().len(),
            snapshot.position_postings().len(),
            snapshot.flows().len(),
            snapshot.discrepancies().len(),
        ];
        Ok(Self {
            snapshot,
            operations,
            opening,
            terminal,
            sizes,
        })
    }

    pub(crate) fn snapshot(&self) -> &FinancialAuditSnapshotV1 {
        &self.snapshot
    }

    pub(crate) fn sections(&self) -> Vec<(&'static str, usize)> {
        SECTIONS.into_iter().zip(self.sizes).collect()
    }

    fn cells(&self, section: usize, row: usize) -> usize {
        match section {
            3 => 3,
            4 => 5,
            5 => 7,
            6 | 7 => 10,
            8 => 6 + extra_side_cell(self.opening.positions[row]),
            9 => 6 + extra_side_cell(self.terminal.positions[row]),
            10 | 11 | 14 | 15 | 18 => 7,
            12 | 13 => 6,
            16 => 11,
            17 => 13 + extra_side_cell(self.snapshot.position_postings()[row].key),
            19 => match self.snapshot.discrepancies()[row] {
                FinancialDiscrepancyV1::CurrencyShortfall(_)
                | FinancialDiscrepancyV1::BorrowLimit(_) => 4,
                FinancialDiscrepancyV1::ReservationOverrun(_) => 3,
                FinancialDiscrepancyV1::UnfundedRemainder { .. } => 6,
            },
            _ => unreachable!("operation sections delegate their own budget"),
        }
    }

    pub(crate) fn page<'py>(
        &self,
        py: Python<'py>,
        section: &str,
        start: usize,
        limit: usize,
        maximum_cells: usize,
    ) -> PyResult<Bound<'py, PyDict>> {
        if limit == 0 || limit > 64 || maximum_cells == 0 || maximum_cells > 4096 {
            return Err(invalid(FinancialErrorV1::InvalidInput("page budget")));
        }
        let index = SECTIONS
            .iter()
            .position(|name| *name == section)
            .ok_or_else(|| invalid(FinancialErrorV1::InvalidInput("unknown account section")))?;
        if start > self.sizes[index] {
            return Err(invalid(FinancialErrorV1::InvalidInput("page cursor")));
        }
        let end = start
            .checked_add(limit)
            .ok_or_else(|| invalid(FinancialErrorV1::Overflow))?
            .min(self.sizes[index]);
        if index < 3 {
            let output = self
                .operations
                .page(py, &section[8..], start, limit, maximum_cells)?;
            output.set_item("section", section)?;
            return Ok(output);
        }
        let mut cells = 9;
        charge(&mut cells, 0, maximum_cells).map_err(invalid)?;
        for row in start..end {
            charge(&mut cells, self.cells(index, row), maximum_cells).map_err(invalid)?;
        }
        let output = PyDict::new(py);
        output.set_item("schema", "quantbt.financial-audit-account.v1")?;
        output.set_item("schema_version", 1_u32)?;
        output.set_item("section", section)?;
        output.set_item("start", start)?;
        output.set_item("total_rows", self.sizes[index])?;
        output.set_item("next_start", (end < self.sizes[index]).then_some(end))?;
        output.set_item("section_complete", end == self.sizes[index])?;
        output.set_item("root_operations", self.snapshot.operations().len())?;
        let rows = PyList::empty(py);
        for row in start..end {
            rows.append(self.row(py, index, row)?)?;
        }
        output.set_item("rows", rows)?;
        Ok(output)
    }

    fn row<'py>(
        &self,
        py: Python<'py>,
        section: usize,
        index: usize,
    ) -> PyResult<Bound<'py, PyDict>> {
        let row = PyDict::new(py);
        row.set_item("row", index)?;
        macro_rules! fields {
            ($($key:literal => $value:expr),* $(,)?) => { $(row.set_item($key, $value)?;)* };
        }
        let snapshot = self.snapshot();
        let plan = snapshot.plan();
        match section {
            3 => {
                let value = &plan.accounts[index];
                fields!("account" => value.0, "maximum_operations" => plan.maximum_operations);
            }
            4 => {
                let value = &plan.currencies[index];
                fields!("currency" => index, "quantum" => value.quantum.step().to_string(),
                    "rounding" => rounding(value.rounding), "principal_limit" => value.principal_limit);
            }
            5 => {
                let value = &plan.instruments[index];
                fields!("instrument" => index, "settlement" => value.settlement.0,
                    "quantity_quantum" => value.quantity_quantum.step().to_string(),
                    "multiplier" => value.multiplier.to_string(), "product" => product(value.product),
                    "price_domain" => price_domain(value.price_domain));
            }
            6..=15 => {
                let (state, keys) = if section.is_multiple_of(2) {
                    (snapshot.opening_state(), &self.opening)
                } else {
                    (snapshot.terminal_state(), &self.terminal)
                };
                match section {
                    6 | 7 => {
                        let key = keys.balances[index];
                        let value = &state.balances[&key];
                        fields!("account" => key.0.0, "currency" => key.1.0,
                            "available" => value.available, "reserved" => value.reserved,
                            "locked" => value.locked, "principal" => value.principal,
                            "interest" => value.interest, "receivable" => value.receivable, "payable" => value.payable);
                    }
                    8 | 9 => {
                        let key = keys.positions[index];
                        let value = &state.positions[&key];
                        let (account, instrument, side) =
                            split_position_key_v1(key).map_err(invalid)?;
                        if let Some(side) = hedge_audit_side(side) {
                            fields!("position_side" => side);
                        }
                        fields!("account" => account.0, "instrument" => instrument.0,
                            "lots" => value.lots, "average_entry" => value.average_entry,
                            "realized_native_count" => value.realized_native_count);
                    }
                    10 | 11 => {
                        let key = keys.reservations[index];
                        let value = &state.reservations[&key];
                        fields!("reservation_key" => key, "reservation_id" => value.id,
                            "account" => value.account.0, "parent_id" => value.parent_id,
                            "package_id" => value.package_id, "remaining_count" => value.remaining.len());
                    }
                    12 | 13 => {
                        let (key, ordinal) = keys.resources[index];
                        let reservation = &state.reservations[&key];
                        let value = &reservation.remaining[ordinal];
                        fields!("reservation_key" => key, "reservation_id" => reservation.id,
                            "ordinal" => ordinal, "currency" => value.currency.0, "count" => value.count);
                    }
                    14 | 15 => {
                        let key = keys.claims[index];
                        let value = &state.transfer_claims[&key];
                        fields!("claim_key" => key, "claim_id" => value.claim_id, "from" => value.from.0,
                            "to" => value.to.0, "currency" => value.amount.currency.0, "count" => value.amount.count);
                    }
                    _ => unreachable!(),
                }
            }
            16 => {
                let value = &snapshot.cash_postings()[index];
                fields!("operation_id" => value.operation_id, "source_event_id" => value.source_event_id,
                    "economic_at" => value.economic_at, "available_at" => value.available_at,
                    "definition_revision" => value.definition_revision, "account" => value.account.0,
                    "currency" => value.currency.0, "bucket" => bucket(value.bucket),
                    "before_count" => value.before_count, "after_count" => value.after_count);
            }
            17 => {
                let value = &snapshot.position_postings()[index];
                let (account, instrument, side) =
                    split_position_key_v1(value.key).map_err(invalid)?;
                if let Some(side) = hedge_audit_side(side) {
                    fields!("position_side" => side);
                }
                fields!("operation_id" => value.operation_id, "source_event_id" => value.source_event_id,
                    "economic_at" => value.economic_at, "available_at" => value.available_at,
                    "account" => account.0, "instrument" => instrument.0,
                    "before_lots" => value.before.lots, "before_average_entry" => value.before.average_entry,
                    "before_realized_native_count" => value.before.realized_native_count,
                    "after_lots" => value.after.lots, "after_average_entry" => value.after.average_entry,
                    "after_realized_native_count" => value.after.realized_native_count);
            }
            18 => {
                let value = &snapshot.flows()[index];
                fields!("operation_id" => value.operation_id, "economic_at" => value.economic_at,
                    "from" => value.from.map(|v| v.0), "to" => value.to.map(|v| v.0),
                    "currency" => value.amount.currency.0, "count" => value.amount.count);
            }
            19 => match &snapshot.discrepancies()[index] {
                FinancialDiscrepancyV1::CurrencyShortfall(key)
                | FinancialDiscrepancyV1::BorrowLimit(key) => {
                    fields!("kind" => if matches!(&snapshot.discrepancies()[index], FinancialDiscrepancyV1::CurrencyShortfall(_)) {
                        "CurrencyShortfall" } else { "BorrowLimit" }, "account" => key.0.0, "currency" => key.1.0);
                }
                FinancialDiscrepancyV1::ReservationOverrun(id) => {
                    fields!("kind" => "ReservationOverrun", "reservation_id" => *id);
                }
                FinancialDiscrepancyV1::UnfundedRemainder {
                    id,
                    currency,
                    required,
                    funded,
                } => {
                    fields!("kind" => "UnfundedRemainder", "reservation_id" => *id,
                        "currency" => currency.0, "required" => *required, "funded" => *funded);
                }
            },
            _ => unreachable!("validated account section"),
        }
        Ok(row)
    }
}

fn rounding(value: RoundingMode) -> &'static str {
    match value {
        RoundingMode::Exact => "Exact",
        RoundingMode::Floor => "Floor",
        RoundingMode::Ceiling => "Ceiling",
        RoundingMode::TowardZero => "TowardZero",
        RoundingMode::HalfEven => "HalfEven",
    }
}
fn product(value: FinancialProductV1) -> &'static str {
    match value {
        FinancialProductV1::Linear => "Linear",
        FinancialProductV1::Premium => "Premium",
        FinancialProductV1::Inverse => "Inverse",
    }
}
fn price_domain(value: PriceDomain) -> &'static str {
    match value {
        PriceDomain::Positive => "Positive",
        PriceDomain::Nonnegative => "Nonnegative",
        PriceDomain::Signed => "Signed",
        PriceDomain::Bounded => "Bounded",
    }
}
fn bucket(value: BalanceBucketV1) -> &'static str {
    match value {
        BalanceBucketV1::Available => "Available",
        BalanceBucketV1::Reserved => "Reserved",
        BalanceBucketV1::Locked => "Locked",
        BalanceBucketV1::Principal => "Principal",
        BalanceBucketV1::Interest => "Interest",
        BalanceBucketV1::Receivable => "Receivable",
        BalanceBucketV1::Payable => "Payable",
    }
}

#[cfg(test)]
#[path = "financial_audit_account_tests.rs"]
mod tests;
