//! Native-currency authority in the existing account substrate. Legacy fast
//! accounts remain explicit contracts, never simultaneous shadow authorities.
mod audit_snapshot;
mod claim_revision;
mod corrections;
mod effects;
mod exact_basis;
mod fees;
mod history;
mod modeled_restatement;
mod observations;
mod observed_view;
mod operations;
mod product_operations;
mod reduction_history;
mod replay;
pub(crate) use reduction_history::reduction_fits;
mod revised_audit;
mod transaction;
mod types;
mod valuation;
pub use observations::*;
pub(crate) use observed_view::FinancialObservedViewV1;
pub(crate) use operations::spot_reduction_capacity;

pub use audit_snapshot::*;
pub use effects::*;
pub(crate) use exact_basis::{CostBasisV1, Fraction, cash_count};
pub(crate) use history::FundingPositionHistoryV1;
pub(crate) use product_operations::product_position_delta;
pub use replay::*;
pub use transaction::*;
pub use types::*;
pub use valuation::*;

#[cfg(test)]
mod actual_work_tests;
#[cfg(test)]
mod history_tests;
#[cfg(test)]
mod observed_preview_tests;
