//! Typed, Python-independent domain contract for QuantBT native engines.
//!
//! This crate intentionally contains no PyO3, NumPy, pandas, reporting, or
//! Python error concepts. It provides the pure-Rust translation path from the
//! public API 0.4 command arrays into the typed ABI 0.5 representation. The
//! P0-compatible static reader remains on the established API 0.4 wire tape
//! until its complete SoA migration is certified in a later execution phase.

pub mod cancel_creator_scope;
pub mod chronological_commands;
pub mod commands;
pub mod contingent_contract;
pub mod enums;
pub mod errors;
pub mod execution_work;
pub mod generated_chronology_contracts;
pub mod generated_close_ingress_contracts;
pub mod generated_contracts;
pub mod generated_owned_execution_contracts;
pub mod generated_product_contracts;
pub mod identity_contract;
pub mod ids;
pub mod instrument_v2;
pub mod market_v2;
pub mod numeric;
pub mod quantity_contract;
pub mod scoring_calendar_work;
pub mod trace_v2;

pub use chronological_commands::ChronologicalCommandTapeV1;
pub use commands::{CommandTapeV5, LegacyCommandTapeV4, OrderCommandV5};
pub use enums::{ActivationPolicy, CommandAction, OrderStatus, OrderType, Side, TimeInForce};
pub use errors::DomainError;
pub use ids::{
    AccountId, BarIndex, ExternalOrderId, OrderHandle, PackageId, SymbolId, TimestampNs,
};
pub use instrument_v2::{
    InstrumentRegistryV2, InstrumentSpecV2, InstrumentValidationCodeV2, PricePurposeV2,
    QuantityPurposeV2,
};
pub use market_v2::{
    CalendarPlanV2, CalendarPolicyV2, MissingObservationPolicyV1, SymbolCalendarMapV2,
};
pub use trace_v2::{
    CanonicalEventKindV2, CanonicalTraceRowV2, TerminalFingerprintV2, TraceHashV2,
    TraceToleranceV2, canonical_trace_hash_v2,
};
