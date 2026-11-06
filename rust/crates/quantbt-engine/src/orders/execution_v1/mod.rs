//! Typed order execution descriptors for the existing native session owners.
//! No cash/position book, Python bridge or duplicate market loader lives here.

pub mod financial;
mod state;
mod submission;
mod types;
pub use state::OrderExecutionStateV1;
pub(crate) use state::{NativeOrderV1, OpportunityStateV1, PendingOrderReportV1};
pub use types::*;
