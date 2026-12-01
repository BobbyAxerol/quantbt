//! Native-currency authority in the existing account substrate. Legacy fast
//! accounts remain explicit contracts, never simultaneous shadow authorities.
mod audit_snapshot;
mod corrections;
mod revised_audit;
mod effects;
mod fees;
mod history;
mod operations;
mod product_operations;
mod claim_revision;
mod modeled_restatement;
mod replay;
mod transaction;
mod types;
mod valuation;
mod observed_view;
mod observations;
pub use observations::*;
pub(crate) use observed_view::FinancialObservedViewV1;
pub(crate) use operations::spot_reduction_capacity;

pub use audit_snapshot::*;
pub use effects::*;
pub(crate) use history::FundingPositionHistoryV1;
pub(crate) use product_operations::product_position_delta;
pub use replay::*;
pub use transaction::*;
pub use types::*;
pub use valuation::*;

#[cfg(test)]
mod observed_preview_tests;
#[cfg(test)]
mod history_tests;
#[cfg(test)]
mod actual_work_tests;
