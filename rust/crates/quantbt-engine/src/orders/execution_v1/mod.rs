//! Typed order execution descriptors for the existing native session owners.
//! No cash/position book, Python bridge or duplicate market loader lives here.

mod algorithm_output;
mod audit_links;
mod business;
mod campaign_slots;
mod checkpoint;
mod frontiers;
pub mod effective_rules;
pub mod financial;
mod output;
pub mod package_output;
mod state;
mod submission;
mod types;
pub use algorithm_output::AlgorithmExecutionOutputV1;
pub use audit_links::{ExecutionOperationLinksV1, OrderExecutionAuditLinksV1};
pub use business::*;
pub use campaign_slots::{CAMPAIGN_ENTRY_SETUP_EVENT_ID, CampaignEntrySlotsV1};
pub use frontiers::*;
pub use output::*;
pub use state::OrderExecutionStateV1;
pub(crate) use state::{
    NativeOrderV1, OpportunityStateV1, PendingAccountReportV1, PendingOrderReportV1,
};
pub(crate) use submission::SubmittedCommandV1;
pub use types::*;
