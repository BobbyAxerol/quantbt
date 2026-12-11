//! Cold typed order/received adapters, without account arithmetic or Python rows.
//!
//! `array_schema` returns (getter, NumPy dtype, width, ordered column names).
//! Arrays are flat, row-major within each homogeneous field group; reshape to
//! (-1, width). `*_valid` masks have the same shape as their values. False means
//! unavailable or outside i64 range; the zero payload is not an observation.
//! IDs stay u64, dense account/symbol/currency/instrument keys stay u32, exact
//! counts and nanosecond times stay i64, sides stay i8, codes u8, masks bool.
//! Enum names retain native spelling, with explicit codes in `enum_schema`.
//! Getter arrays are readonly owned copies, following financial_output.rs.
//!
//! Audit report getters (including fee arrays and reasons) return None when
//! native retention omitted reports. Empty available arrays mean no retained
//! rows, not omitted detail. Native report/fill/correction/reject counters are
//! copied independently; corrections and reconciliations never add a fill here.
//! Final actual_fill_lots is gross execution, not net available inventory.
//! Financial balances, net assets, equity and metrics remain financial output.
//! Neither missing report detail nor overflowing exact coefficients/counts are
//! reconstructed; future/absent received quantities stay explicitly unavailable.

use numpy::{Element, PyArray1, PyArrayMethods};
use pyo3::prelude::*;

mod account;
mod algorithms;
mod close_all;
mod codes;
mod commands;
mod decision;
mod execution;
mod execution_api;
mod frontiers;
mod instruments;
mod known_liquidity;
mod liquidity;
mod orders;
mod package_membership;
mod package_parent;
mod packages;
mod positions;
mod reports;
mod rules;

pub use algorithms::AlgorithmExecutionCore;
pub use decision::OrderDecisionCore;
pub use execution::OrderExecutionOutputCore;
pub use frontiers::OrderReportFrontierCore;
pub use package_parent::PackageParentControlCore;
pub use packages::PackageExecutionCore;

type ArraySchema = (String, &'static str, usize, Vec<&'static str>);
type EnumSchema = (&'static str, Vec<(u8, &'static str)>);

fn schema(name: &str, dtype: &'static str, columns: &[&'static str]) -> ArraySchema {
    (name.to_owned(), dtype, columns.len(), columns.to_vec())
}

fn readonly<'py, T: Element>(py: Python<'py>, values: Vec<T>) -> Bound<'py, PyArray1<T>> {
    let result = PyArray1::from_vec(py, values);
    drop(result.readwrite().make_nonwriteable());
    result
}

fn optional<T: Copy + Default>(values: &mut Vec<T>, valid: &mut Vec<bool>, value: Option<T>) {
    values.push(value.unwrap_or_default());
    valid.push(value.is_some());
}

fn narrow(values: &mut Vec<i64>, valid: &mut Vec<bool>, value: i128) {
    optional(values, valid, i64::try_from(value).ok());
}
