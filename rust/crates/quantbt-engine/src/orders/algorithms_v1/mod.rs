//! Bounded, actor-known order policy state. No matching, money or account access.
//!
//! MAIN owns actor filtering, clock wakes, ID collision checks and transactional
//! command staging. See README.md for the arrival and canonical-report contracts.

mod execution;
mod protection;
mod references;
mod reports;
mod state;
mod types;
mod validation;

pub use state::AlgorithmStateV1;
pub use types::*;

#[cfg(test)]
mod tests;
