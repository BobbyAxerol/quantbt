//! Sparse economic lifecycle; owns no second balance book or strategy loop.
mod borrowing;
mod income;
mod math;
mod runtime;
mod transfers;
mod types;

pub use runtime::*;
pub use types::*;
