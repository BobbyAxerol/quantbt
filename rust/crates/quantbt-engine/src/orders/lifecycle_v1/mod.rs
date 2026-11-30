//! Passive single-order algebra for the opt-in Q121-08 modeled contract.
//! Storage, causal dispatch, matching and financial posting remain owner duties.

mod commands;
mod cumulative;
mod ordering;
mod protocol;
mod reports;
mod state;
mod types;

pub use protocol::*;
pub use state::SingleOrderV1;
pub use types::*;

#[cfg(test)]
mod bound_tests;
#[cfg(test)]
mod command_tests;
#[cfg(test)]
mod ordering_tests;
#[cfg(test)]
mod report_tests;
#[cfg(test)]
mod test_support;
