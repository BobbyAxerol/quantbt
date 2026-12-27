//! Bounded, actor-known order policy state. No matching, money or account access.
//!
//! MAIN owns actor filtering, clock wakes, ID collision checks and transactional
//! command staging. See README.md for the arrival and canonical-report contracts.

mod bracket_rules;
mod execution;
mod fill_bracket;
mod protection;
mod references;
pub(crate) use references::KnownRules;
mod reports;
mod state;
mod types;
mod validation;

pub use fill_bracket::{
    FillBracketAnchorV1, FillBracketFirstFillV1, FillBracketOutputV1, FillBracketSpecV1,
    FillProfitTargetV1, ResolvedFillBracketV1,
};
pub use state::AlgorithmStateV1;
pub use types::*;

#[cfg(test)]
mod tests;

mod handoff;
