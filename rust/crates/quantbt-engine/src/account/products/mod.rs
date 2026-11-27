//! Product metadata and fixed-state risk share the native financial authority.
mod lifecycle;
mod fill_revision;
mod claim_revision;
pub mod risk;
pub mod residual;
mod settlement;
mod payoff;
mod modeled_restatement;
mod types;
pub use types::*;
