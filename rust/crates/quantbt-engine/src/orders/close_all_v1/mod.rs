//! Quantity-free whole-net-position authorization, resolved by CarrySession.
mod state;
mod types;
pub use state::CloseAllStateV1;
pub use types::*;

#[cfg(test)]
pub(crate) mod tests;
