//! Cold, bounded, lossless journal pages. This module neither executes a
//! financial request nor grants economic action-completion authority.
use pyo3::{
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_engine::account::native_currency::*;

const SCHEMA: &str = "quantbt.financial-audit-operations.v1";
const MAX_PAGE_ROWS: usize = 64;
const MAX_PAGE_CELLS: usize = 4096;

#[derive(Debug, PartialEq)]
enum Cell {
    Unsigned(u64),
    Signed(i64),
    Index(usize),
    Bool(bool),
    Decimal(String),
    Tag(&'static str),
    Null,
}

type Row = Vec<(&'static str, Cell)>;

/// Encoding row IDs only join this projection; they are not operation IDs,
/// candidate identities, commit sequences or action/campaign identities.
#[derive(Debug, PartialEq)]
pub(crate) struct FinancialOperationPagesV1 {
    operations: Vec<Row>,
    fees: Vec<Row>,
    resources: Vec<Row>,
    roots: usize,
}

fn charge(total: &mut usize, extra: usize, maximum: usize) -> FinancialResult<()> {
    *total = total.checked_add(extra).ok_or(FinancialErrorV1::Overflow)?;
    if *total > maximum {
        return Err(FinancialErrorV1::Capacity);
    }
    Ok(())
}

fn counts(source: &[FinancialOperationV1], maximum: usize) -> FinancialResult<[usize; 3]> {
    if maximum == 0 {
        return Err(FinancialErrorV1::InvalidInput("audit operation row budget"));
    }
    let mut total = 0;
    charge(&mut total, source.len(), maximum)?;
    let mut result = [source.len(), 0, 0];
    for root in source {
        let mut current = Some(root);
        while let Some(op) = current {
            charge(&mut total, op.fees.len(), maximum)?;
            result[1] = result[1]
                .checked_add(op.fees.len())
                .ok_or(FinancialErrorV1::Overflow)?;
            let resource_count = op
                .reservation
                .as_ref()
                .map_or(0, |r| r.required_remainder.len())
                .checked_add(match &op.kind {
                    FinancialOperationKindV1::Reserve(row) => row.remaining.len(),
                    _ => 0,
                })
                .ok_or(FinancialErrorV1::Overflow)?;
            charge(&mut total, resource_count, maximum)?;
            result[2] = result[2]
                .checked_add(resource_count)
                .ok_or(FinancialErrorV1::Overflow)?;
            current = match &op.kind {
                FinancialOperationKindV1::Correction { replacement, .. } => {
                    charge(&mut total, 1, maximum)?;
                    result[0] += 1;
                    Some(replacement)
                }
                _ => None,
            };
        }
    }
    Ok(result)
}

fn id(value: Option<u64>) -> Cell {
    value.map_or(Cell::Null, Cell::Unsigned)
}

fn account(value: Option<quantbt_domain::ids::AccountId>) -> Cell {
    value.map_or(Cell::Null, |a| Cell::Unsigned(u64::from(a.0)))
}

fn resource(row: &mut Row, value: ResourceAmountV1, currency: &'static str, amount: &'static str) {
    row.extend([
        (currency, Cell::Unsigned(u64::from(value.currency.0))),
        (amount, Cell::Signed(value.count)),
    ]);
}

fn kind(row: &mut Row, value: &FinancialOperationKindV1, replacement_row: Option<usize>) {
    use FinancialOperationKindV1 as K;
    let tag = match value {
        K::Borrow { account, amount }
        | K::Repay { account, amount }
        | K::AccrueInterest { account, amount }
        | K::CapitalizeInterest { account, amount }
        | K::PayInterest { account, amount }
        | K::AccrueReceivable { account, amount }
        | K::SettleReceivable { account, amount }
        | K::AccruePayable { account, amount }
        | K::SettlePayable { account, amount }
        | K::Lock { account, amount }
        | K::Unlock { account, amount } => {
            row.push(("account", Cell::Unsigned(u64::from(account.0))));
            resource(row, *amount, "currency", "count");
            match value {
                K::Borrow { .. } => "Borrow",
                K::Repay { .. } => "Repay",
                K::AccrueInterest { .. } => "AccrueInterest",
                K::CapitalizeInterest { .. } => "CapitalizeInterest",
                K::PayInterest { .. } => "PayInterest",
                K::AccrueReceivable { .. } => "AccrueReceivable",
                K::SettleReceivable { .. } => "SettleReceivable",
                K::AccruePayable { .. } => "AccruePayable",
                K::SettlePayable { .. } => "SettlePayable",
                K::Lock { .. } => "Lock",
                K::Unlock { .. } => "Unlock",
                _ => unreachable!(),
            }
        }
        K::InventoryTransform {
            account,
            currency,
            available_delta,
            locked_delta,
        } => {
            row.extend([
                ("account", Cell::Unsigned(u64::from(account.0))),
                ("currency", Cell::Unsigned(u64::from(currency.0))),
                ("available_delta", Cell::Signed(*available_delta)),
                ("locked_delta", Cell::Signed(*locked_delta)),
            ]);
            "InventoryTransform"
        }
        K::AssetConversion {
            account,
            input,
            output,
            from_locked,
            to_receivable,
        } => {
            row.push(("account", Cell::Unsigned(u64::from(account.0))));
            resource(row, *input, "input_currency", "input_count");
            resource(row, *output, "output_currency", "output_count");
            row.extend([
                ("from_locked", Cell::Bool(*from_locked)),
                ("to_receivable", Cell::Bool(*to_receivable)),
            ]);
            "AssetConversion"
        }
        K::Capital { from, to, amount } => {
            row.extend([("from", account(*from)), ("to", account(*to))]);
            resource(row, *amount, "currency", "count");
            "Capital"
        }
        K::TransferPending(claim) => {
            row.extend([
                ("claim_id", Cell::Unsigned(claim.claim_id)),
                ("from", account(Some(claim.from))),
                ("to", account(Some(claim.to))),
            ]);
            resource(row, claim.amount, "currency", "count");
            "TransferPending"
        }
        K::SettleTransfer { claim_id, count } | K::ReturnTransfer { claim_id, count } => {
            row.extend([
                ("claim_id", Cell::Unsigned(*claim_id)),
                ("count", Cell::Signed(*count)),
            ]);
            if matches!(value, K::SettleTransfer { .. }) {
                "SettleTransfer"
            } else {
                "ReturnTransfer"
            }
        }
        K::SpotFill {
            account,
            base,
            quote,
            base_count,
            price,
        } => {
            row.extend([
                ("account", Cell::Unsigned(u64::from(account.0))),
                ("base", Cell::Unsigned(u64::from(base.0))),
                ("quote", Cell::Unsigned(u64::from(quote.0))),
                ("base_count", Cell::Signed(*base_count)),
                ("price", Cell::Decimal(price.to_string())),
            ]);
            "SpotFill"
        }
        K::PositionFill {
            account,
            instrument,
            lots,
            price,
        } => {
            row.extend([
                ("account", Cell::Unsigned(u64::from(account.0))),
                ("instrument", Cell::Unsigned(u64::from(instrument.0))),
                ("lots", Cell::Signed(*lots)),
                ("price", Cell::Decimal(price.to_string())),
            ]);
            "PositionFill"
        }
        K::PositionFillBySide {
            account,
            instrument,
            position_side,
            lots,
            price,
        } => {
            row.extend([
                ("account", Cell::Unsigned(u64::from(account.0))),
                ("instrument", Cell::Unsigned(u64::from(instrument.0))),
                ("lots", Cell::Signed(*lots)),
                ("price", Cell::Decimal(price.to_string())),
            ]);
            if let Some(side) = crate::financial_audit_account::hedge_audit_side(*position_side) {
                row.push(("position_side", Cell::Tag(side)));
            }
            "PositionFillBySide"
        }
        K::PositionSettlement {
            account,
            instrument,
            price,
            payout,
            close,
            pending,
        } => {
            row.extend([
                ("account", Cell::Unsigned(u64::from(account.0))),
                ("instrument", Cell::Unsigned(u64::from(instrument.0))),
                ("price", Cell::Decimal(price.to_string())),
                ("close", Cell::Bool(*close)),
                ("pending", Cell::Bool(*pending)),
            ]);
            resource(row, *payout, "payout_currency", "payout_count");
            "PositionSettlement"
        }
        K::Fee { account } => {
            row.push(("account", Cell::Unsigned(u64::from(account.0))));
            "Fee"
        }
        K::PendingSettlementRevisionV2 {
            account,
            instrument,
            settlement_operation_id,
            settlement_id,
            currency,
            previous_total,
            revised_total,
            previous_remaining,
            revised_remaining,
        } => {
            row.extend([
                ("account", Cell::Unsigned(u64::from(account.0))),
                ("instrument", Cell::Unsigned(u64::from(instrument.0))),
                (
                    "settlement_operation_id",
                    Cell::Unsigned(*settlement_operation_id),
                ),
                ("settlement_id", Cell::Unsigned(*settlement_id)),
                ("currency", Cell::Unsigned(u64::from(currency.0))),
                ("previous_total", Cell::Signed(*previous_total)),
                ("revised_total", Cell::Signed(*revised_total)),
                ("previous_remaining", Cell::Signed(*previous_remaining)),
                ("revised_remaining", Cell::Signed(*revised_remaining)),
            ]);
            "PendingSettlementRevisionV2"
        }
        K::ModeledSettlementRevisionV3 {
            account,
            instrument,
            settlement_operation_id,
            settlement_id,
            currency,
            previous_total,
            revised_total,
            previous_remaining,
            revised_remaining,
            retained_supplied_total,
        } => {
            row.extend([
                ("account", Cell::Unsigned(u64::from(account.0))),
                ("instrument", Cell::Unsigned(u64::from(instrument.0))),
                (
                    "settlement_operation_id",
                    Cell::Unsigned(*settlement_operation_id),
                ),
                ("settlement_id", Cell::Unsigned(*settlement_id)),
                ("currency", Cell::Unsigned(u64::from(currency.0))),
                ("previous_total", Cell::Signed(*previous_total)),
                ("revised_total", Cell::Signed(*revised_total)),
                ("previous_remaining", Cell::Signed(*previous_remaining)),
                ("revised_remaining", Cell::Signed(*revised_remaining)),
            ]);
            row.push((
                "retained_supplied_total",
                Cell::Bool(*retained_supplied_total),
            ));
            "ModeledSettlementRevisionV3"
        }
        K::SettledCashflow {
            account,
            amount,
            channel,
        } => {
            row.extend([
                ("account", Cell::Unsigned(u64::from(account.0))),
                (
                    "channel",
                    Cell::Tag(match channel {
                        SettledCashflowChannelV1::Funding => "Funding",
                        SettledCashflowChannelV1::Income => "Income",
                        SettledCashflowChannelV1::Settlement => "Settlement",
                    }),
                ),
            ]);
            resource(row, *amount, "currency", "count");
            "SettledCashflow"
        }
        K::Reserve(value) => {
            row.extend([
                ("reservation_id", Cell::Unsigned(value.id)),
                ("account", Cell::Unsigned(u64::from(value.account.0))),
                ("parent_id", Cell::Unsigned(value.parent_id)),
                ("package_id", Cell::Unsigned(value.package_id)),
            ]);
            "Reserve"
        }
        K::Release { id } => {
            row.push(("reservation_id", Cell::Unsigned(*id)));
            "Release"
        }
        K::Correction { target, .. } => {
            row.extend([
                ("target", Cell::Unsigned(*target)),
                (
                    "replacement_row",
                    replacement_row.map_or(Cell::Null, Cell::Index),
                ),
            ]);
            "Correction"
        }
    };
    row.push(("kind", Cell::Tag(tag)));
}

impl FinancialOperationPagesV1 {
    /// Counts all nested rows before copying. Input order is committed history
    /// order; each correction replacement immediately follows its parent.
    pub(crate) fn capture(
        source: &[FinancialOperationV1],
        maximum_rows: usize,
    ) -> FinancialResult<Self> {
        let sizes = counts(source, maximum_rows)?;
        let mut result = Self {
            operations: Vec::with_capacity(sizes[0]),
            fees: Vec::with_capacity(sizes[1]),
            resources: Vec::with_capacity(sizes[2]),
            roots: source.len(),
        };
        for root in source {
            let root_row = result.operations.len();
            let mut parent = None;
            let mut current = Some(root);
            while let Some(op) = current {
                let index = result.operations.len();
                let mut row = vec![
                    ("row", Cell::Index(index)),
                    ("root_row", Cell::Index(root_row)),
                    ("parent_row", parent.map_or(Cell::Null, Cell::Index)),
                    ("operation_id", Cell::Unsigned(op.operation_id)),
                    ("source_event_id", Cell::Unsigned(op.source_event_id)),
                    ("causation_id", id(op.causation_id)),
                    ("correlation_id", Cell::Unsigned(op.correlation_id)),
                    ("economic_at", Cell::Signed(op.economic_at)),
                    ("available_at", Cell::Signed(op.available_at)),
                    (
                        "definition_revision",
                        Cell::Unsigned(op.definition_revision),
                    ),
                    ("revision", Cell::Unsigned(u64::from(op.revision))),
                    (
                        "reservation_use_id",
                        id(op.reservation.as_ref().map(|r| r.id)),
                    ),
                ];
                current = match &op.kind {
                    FinancialOperationKindV1::Correction { replacement, .. } => {
                        Some(replacement.as_ref())
                    }
                    _ => None,
                };
                kind(&mut row, &op.kind, current.map(|_| index + 1));
                result.operations.push(row);
                for (ordinal, fee) in op.fees.iter().enumerate() {
                    result.fees.push(vec![
                        ("operation_row", Cell::Index(index)),
                        ("ordinal", Cell::Index(ordinal)),
                        ("currency", Cell::Unsigned(u64::from(fee.currency.0))),
                        ("count", Cell::Signed(fee.count)),
                        ("source_id", Cell::Unsigned(fee.source_id)),
                    ]);
                }
                if let Some(use_) = &op.reservation {
                    result.resources(index, "required_remainder", &use_.required_remainder);
                }
                if let FinancialOperationKindV1::Reserve(reserve) = &op.kind {
                    result.resources(index, "reserve_remaining", &reserve.remaining);
                }
                parent = Some(index);
            }
        }
        Ok(result)
    }

    fn resources(&mut self, operation: usize, role: &'static str, source: &[ResourceAmountV1]) {
        for (ordinal, value) in source.iter().enumerate() {
            self.resources.push(vec![
                ("operation_row", Cell::Index(operation)),
                ("ordinal", Cell::Index(ordinal)),
                ("role", Cell::Tag(role)),
                ("currency", Cell::Unsigned(u64::from(value.currency.0))),
                ("count", Cell::Signed(value.count)),
            ]);
        }
    }

    fn section(&self, section: &str) -> FinancialResult<&[Row]> {
        match section {
            "operations" => Ok(&self.operations),
            "fees" => Ok(&self.fees),
            "resources" => Ok(&self.resources),
            _ => Err(FinancialErrorV1::InvalidInput(
                "unknown audit operation section",
            )),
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
        let invalid = |error| {
            pyo3::exceptions::PyValueError::new_err(format!("audit operation page: {error}"))
        };
        if limit == 0
            || limit > MAX_PAGE_ROWS
            || maximum_cells == 0
            || maximum_cells > MAX_PAGE_CELLS
        {
            return Err(invalid(FinancialErrorV1::InvalidInput("page budget")));
        }
        let source = self.section(section).map_err(invalid)?;
        if start > source.len() {
            return Err(invalid(FinancialErrorV1::InvalidInput("page cursor")));
        }
        let end = start
            .checked_add(limit)
            .ok_or_else(|| invalid(FinancialErrorV1::Overflow))?
            .min(source.len());
        let mut cells = 9; // Explicit page envelope fields below.
        for row in &source[start..end] {
            charge(&mut cells, row.len(), maximum_cells).map_err(invalid)?;
        }
        if cells > maximum_cells {
            return Err(invalid(FinancialErrorV1::Capacity));
        }
        let output = PyDict::new(py);
        output.set_item("schema", SCHEMA)?;
        output.set_item("schema_version", 1_u32)?;
        output.set_item("section", section)?;
        output.set_item("start", start)?;
        output.set_item("total_rows", source.len())?;
        output.set_item("root_operations", self.roots)?;
        output.set_item("next_start", (end < source.len()).then_some(end))?;
        output.set_item("section_complete", end == source.len())?;
        let rows = PyList::empty(py);
        for row in &source[start..end] {
            let value = PyDict::new(py);
            for (key, cell) in row {
                match cell {
                    Cell::Unsigned(v) => value.set_item(key, *v)?,
                    Cell::Signed(v) => value.set_item(key, *v)?,
                    Cell::Index(v) => value.set_item(key, *v)?,
                    Cell::Bool(v) => value.set_item(key, *v)?,
                    Cell::Decimal(v) => value.set_item(key, v)?,
                    Cell::Tag(v) => value.set_item(key, v)?,
                    Cell::Null => value.set_item(key, py.None())?,
                }
            }
            rows.append(value)?;
        }
        output.set_item("rows", rows)?;
        Ok(output)
    }
}

#[cfg(test)]
#[path = "financial_audit_operations_tests.rs"]
mod tests;
