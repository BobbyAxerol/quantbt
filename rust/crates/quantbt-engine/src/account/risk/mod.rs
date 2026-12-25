//! Q121-07 fixed-snapshot risk; execution integration remains Q121-08/11/12.
mod assessment;
mod binance_account;
pub use binance_account::declared_binance_inverse_hedge;
mod cache;
mod envelope;
mod exact;
mod exact_margin;
pub use exact_margin::RiskExactMarginV1;
mod liquidity;
mod okx_account;
mod okx_options;
mod planner;
mod pools;
pub use pools::declared_hedge_pool;
mod tiered;
mod types;
mod validation;
mod venue_linear;

pub use assessment::assess_risk_v1;
pub(crate) use assessment::{
    assess_risk_at_ledger_frontier, assess_risk_on_modeled_bar, assess_risk_with_working_quota,
};
pub use cache::RiskCacheV1;
pub use types::*;
pub use validation::validate_risk_request_v1;

#[cfg(test)]
mod exact_margin_tests;
#[cfg(test)]
mod test_boundaries;
#[cfg(test)]
mod test_cache;
#[cfg(test)]
mod test_planner;
#[cfg(test)]
mod test_support;
#[cfg(test)]
mod tests;
