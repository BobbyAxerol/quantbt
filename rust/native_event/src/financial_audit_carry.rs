//! Cold current-state and package-membership facts, never action completion.
//! Variable source rows share one auxiliary budget. Fixed presence headers do
//! not consume that budget; every emitted field consumes the page cell budget.
use std::sync::Arc;

mod packages;
mod products;

use packages::{index_packages, source_count};
use products::index_state;
#[cfg(test)]
use products::product_kind;

use pyo3::{
    prelude::*,
    types::{PyDict, PyList},
};
use quantbt_engine::{
    account::{carry::*, native_currency::*, products::*},
    orders::execution_v1::{ExecutionOperationLinksV1, package_output::PackageExecutionOutputV1},
    session::causal_clock::{ActorV1, ClockInstantV1, EventTimesV1},
};

const SCHEMA: &str = "quantbt.financial-audit-carry.v1";
const MAX_PAGE_ROWS: usize = 64;
const MAX_PAGE_CELLS: usize = 4096;
const PAGE_HEADER_CELLS: usize = 9;

// This order is part of the projection contract, including empty sections.
const SECTION_NAMES: [&str; 29] = [
    "carry.frontier",
    "carry.borrow",
    "carry.entitlements",
    "carry.funding_payments",
    "carry.claims",
    "carry.redemptions",
    "carry.withdrawals",
    "carry.estimates",
    "carry.share_ratios",
    "carry.products",
    "carry.products.managed",
    "carry.products.profiles",
    "carry.products.fixings",
    "carry.products.claims",
    "carry.products.closed",
    "carry.products.halted",
    "carry.products.trade_basis",
    "carry.products.position_changed_at",
    "carry.products.risk",
    "carry.products.risk_factors",
    "carry.products.risk_scenarios",
    "carry.execution",
    "carry.execution_links",
    "package.headers",
    "package.nodes",
    "package.orders",
    "package.events",
    "package.received_reports",
    "package.received_account_reports",
];

#[derive(Debug, PartialEq)]
enum Cell {
    Unsigned(u64),
    Signed(i64),
    Index(usize),
    Float(f64),
    Bool(bool),
    Decimal(String),
    Tag(&'static str),
    Null,
}
use Cell::{Bool as B, Decimal as D, Float as F, Index as I, Signed as S, Tag as T, Unsigned as U};
type Row = Vec<(&'static str, Cell)>;

#[derive(Debug)]
struct Section {
    name: &'static str,
    rows: Vec<Row>,
}

#[derive(Debug)]
pub(crate) struct FinancialCarryPagesV1 {
    _snapshot: Arc<CarryAuditSnapshotV1>,
    sections: Vec<Section>,
    // Aggregate charged source rows, excluding the three fixed headers.
    source_rows: usize,
}

fn charge(total: &mut usize, count: usize, maximum: usize) -> FinancialResult<()> {
    *total = total.checked_add(count).ok_or(FinancialErrorV1::Overflow)?;
    if *total > maximum {
        return Err(FinancialErrorV1::Capacity);
    }
    Ok(())
}

fn optional_u(value: Option<u64>) -> Cell {
    value.map_or(Cell::Null, U)
}
fn optional_s(value: Option<i64>) -> Cell {
    value.map_or(Cell::Null, S)
}
impl FinancialCarryPagesV1 {
    pub(crate) fn capture(
        snapshot: Arc<CarryAuditSnapshotV1>,
        packages: &[PackageExecutionOutputV1],
        maximum_auxiliary_rows: usize,
    ) -> FinancialResult<Self> {
        let source_rows = source_count(snapshot.rows(), packages, maximum_auxiliary_rows)?;
        let mut sections = empty_sections();
        index_frontier(&mut sections, &snapshot);
        index_state(
            &mut sections,
            snapshot.state(),
            snapshot.pending_order_quota(),
        );
        let links = snapshot.execution_links();
        push(
            &mut sections,
            "carry.execution",
            vec![
                ("configured", B(links.is_some())),
                ("owner", optional_u(links.map(|v| v.owner()))),
                ("generation", optional_u(links.map(|v| v.generation()))),
            ],
        );
        if let Some(links) = links {
            index_links(&mut sections, links.links());
        }
        index_packages(&mut sections, packages);
        Ok(Self {
            _snapshot: snapshot,
            sections,
            source_rows,
        })
    }

    #[cfg(test)]
    pub(crate) fn snapshot(&self) -> &CarryAuditSnapshotV1 {
        &self._snapshot
    }

    pub(crate) fn sections(&self) -> Vec<(&'static str, usize)> {
        self.sections
            .iter()
            .map(|s| (s.name, s.rows.len()))
            .collect()
    }

    pub(crate) fn page<'py>(
        &self,
        py: Python<'py>,
        section: &str,
        start: usize,
        limit: usize,
        maximum_cells: usize,
    ) -> PyResult<Bound<'py, PyDict>> {
        page(
            py,
            &self.sections,
            self.source_rows,
            section,
            start,
            limit,
            maximum_cells,
        )
    }
}

fn empty_sections() -> Vec<Section> {
    SECTION_NAMES
        .into_iter()
        .map(|name| Section {
            name,
            rows: Vec::new(),
        })
        .collect()
}

fn push(sections: &mut [Section], name: &str, row: Row) {
    // Only the fixed roster is searched at capture time, never source maps at paging time.
    sections
        .iter_mut()
        .find(|s| s.name == name)
        .expect("fixed carry section")
        .rows
        .push(row);
}

fn index_frontier(sections: &mut [Section], snapshot: &CarryAuditSnapshotV1) {
    let mut row = vec![
        ("account_owner", U(snapshot.account_owner())),
        ("account_generation", U(snapshot.account_generation())),
        (
            "last_committed_operation",
            optional_u(snapshot.last_committed_operation()),
        ),
        (
            "last_available_at",
            optional_s(snapshot.last_available_at()),
        ),
        ("observed_at", S(snapshot.observed_at())),
        ("frontier", optional_s(snapshot.frontier())),
        ("pending_events", I(snapshot.pending_events())),
        ("dispatched_events", I(snapshot.dispatched_events())),
        ("retained_source_rows", I(snapshot.rows())),
    ];
    clock_fields(
        &mut row,
        "clock_frontier_at",
        "clock_frontier_microstep",
        snapshot.clock_frontier(),
    );
    for (actor, at, microstep) in [
        (
            ActorV1::Exchange,
            "exchange_frontier_at",
            "exchange_frontier_microstep",
        ),
        (
            ActorV1::Native,
            "native_frontier_at",
            "native_frontier_microstep",
        ),
        (
            ActorV1::Client,
            "client_frontier_at",
            "client_frontier_microstep",
        ),
    ] {
        clock_fields(&mut row, at, microstep, snapshot.actor_frontier(actor));
    }
    dispatch_fields(&mut row, snapshot.dispatch_times());
    push(sections, "carry.frontier", row);
}

fn clock_fields(
    row: &mut Row,
    at: &'static str,
    microstep: &'static str,
    clock: Option<ClockInstantV1>,
) {
    let (ts, step) = match clock {
        Some(ClockInstantV1 { ts, microstep }) => (S(ts.0), U(u64::from(microstep))),
        None => (Cell::Null, Cell::Null),
    };
    row.extend([(at, ts), (microstep, step)]);
}

fn dispatch_fields(row: &mut Row, times: Option<EventTimesV1>) {
    let (economic, available, received) = match times {
        Some(EventTimesV1 {
            economic,
            available,
            received,
        }) => (S(economic.0), S(available.0), S(received.0)),
        None => (Cell::Null, Cell::Null, Cell::Null),
    };
    // Original receipt metadata can be future-dated. It never advances any
    // actor frontier or establishes that the client has received this event.
    row.extend([
        ("dispatch_economic_at", economic),
        ("dispatch_available_at", available),
        ("dispatch_received_at_metadata", received),
    ]);
}

fn index_links(sections: &mut [Section], links: &ExecutionOperationLinksV1) {
    for (&(order_id, report_id), &link) in links {
        push(
            sections,
            "carry.execution_links",
            vec![
                ("order_id", U(order_id)),
                ("report_id", U(report_id)),
                ("operation_id", optional_u(link.map(|v| v.0))),
                ("source_id", optional_u(link.map(|v| v.1))),
            ],
        );
    }
}

fn page<'py>(
    py: Python<'py>,
    sections: &[Section],
    source_rows: usize,
    section: &str,
    start: usize,
    limit: usize,
    maximum_cells: usize,
) -> PyResult<Bound<'py, PyDict>> {
    let invalid =
        |error| pyo3::exceptions::PyValueError::new_err(format!("audit carry page: {error}"));
    if limit == 0
        || limit > MAX_PAGE_ROWS
        || !(PAGE_HEADER_CELLS..=MAX_PAGE_CELLS).contains(&maximum_cells)
    {
        return Err(invalid(FinancialErrorV1::InvalidInput("page budget")));
    }
    let source = &sections
        .iter()
        .find(|s| s.name == section)
        .ok_or_else(|| {
            invalid(FinancialErrorV1::InvalidInput(
                "unknown carry/package section",
            ))
        })?
        .rows;
    if start > source.len() {
        return Err(invalid(FinancialErrorV1::InvalidInput("page cursor")));
    }
    let end = start
        .checked_add(limit)
        .ok_or_else(|| invalid(FinancialErrorV1::Overflow))?
        .min(source.len());
    let mut cells = PAGE_HEADER_CELLS;
    for row in &source[start..end] {
        charge(&mut cells, row.len(), maximum_cells).map_err(invalid)?;
    }
    let output = PyDict::new(py);
    output.set_item("schema", SCHEMA)?;
    output.set_item("version", 1_u32)?;
    output.set_item("section", section)?;
    output.set_item("start", start)?;
    output.set_item("total_rows", source.len())?;
    output.set_item("next_start", (end < source.len()).then_some(end))?;
    output.set_item("section_complete", end == source.len())?;
    let rows = PyList::empty(py);
    for row in &source[start..end] {
        let value = PyDict::new(py);
        for (key, cell) in row {
            match cell {
                U(v) => value.set_item(key, *v)?,
                S(v) => value.set_item(key, *v)?,
                I(v) => value.set_item(key, *v)?,
                F(v) => value.set_item(key, *v)?,
                B(v) => value.set_item(key, *v)?,
                D(v) => value.set_item(key, v)?,
                T(v) => value.set_item(key, v)?,
                Cell::Null => value.set_item(key, py.None())?,
            }
        }
        rows.append(value)?;
    }
    output.set_item("rows", rows)?;
    output.set_item("source_rows", source_rows)?;
    Ok(output)
}

#[cfg(test)]
#[path = "financial_audit_carry_tests.rs"]
mod tests;
