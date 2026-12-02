//! Immutable V2 preparation for the existing chronological `FullSession`.
//!
//! Legacy template/request V1 layouts and fingerprints remain unchanged. This
//! template is not a V1 request with code 4, nor does it execute a V5 expiry bar
//! as though it were an exact UTC timestamp. Typed requests live in the sibling
//! `chronological_request` module; FFI transport is a separate boundary. This
//! module only prepares and creates the shared owner.

use std::sync::Arc;

use quantbt_domain::generated_chronology_contracts::CHRONOLOGY_BUNDLE_FINGERPRINT;
use quantbt_domain::generated_product_contracts::{COMMAND_ABI_VERSION, RESULT_ABI_VERSION};
use quantbt_engine::{
    ChronologicalOHLCV1, ChronologicalPreparationV1, FullMarketData, FullSession, ModeledPathV1,
};

use super::{
    AccountModelV1, FingerprintWriter, InstrumentTableV1, NATIVE_EXECUTION_PROTOCOL_VERSION_V1,
    fingerprint_instruments, fingerprint_market_window, hex_fingerprint,
};

pub const NATIVE_CHRONOLOGICAL_TEMPLATE_VERSION_V2: u16 = 2;
pub const NATIVE_CHRONOLOGICAL_TEMPLATE_SCHEMA_V2: &str = "native-chronological-template-v2";

/// New source binding; historical V4 template fingerprints remain exact.
pub fn owned_outcome_scope_v2(
    template: &NativeChronologicalTemplateV2,
    state: &quantbt_engine::session::owned_execution::NativeOwnedExecutionV1,
) -> String {
    let mut hash = FingerprintWriter::new();
    hash.bytes(b"native-owned-outcome-scope-v2");
    hash.bytes(&template.fingerprint());
    hash.bytes(
        quantbt_domain::generated_owned_execution_contracts::OWNED_EXECUTION_FINGERPRINT.as_bytes(),
    );
    for values in [state.quantity_steps(), state.minimum_quantities()] {
        hash.usize(values.len());
        for value in values {
            hash.f64(*value);
        }
    }
    hash.bool(state.capacity_values().is_some());
    if let Some(values) = state.capacity_values() {
        hash.usize(values.len());
        for value in values {
            hash.f64(*value);
        }
    }
    hex_fingerprint(hash.finish())
}

/// An additive financial policy cannot inherit a legacy outcome scope identity.
pub fn forced_closeout_outcome_scope_v1(previous: &str, additional_fee_rate: f64) -> String {
    let mut hash = FingerprintWriter::new();
    hash.bytes(b"native-actual-forced-closeout-outcome-scope-v1");
    hash.bytes(previous.as_bytes());
    hash.f64(additional_fee_rate);
    hex_fingerprint(hash.finish())
}

pub fn capacity_closeout_outcome_scope_v2(previous: &str, additional_fee_rate: f64) -> String {
    let mut hash = FingerprintWriter::new();
    hash.bytes(b"native-continuing-capacity-closeout-outcome-scope-v2");
    hash.bytes(previous.as_bytes());
    hash.f64(additional_fee_rate);
    hex_fingerprint(hash.finish())
}

/// Output-independent preparation. It never contains a mutable account/order
/// owner, and all windows retain immutable market and clock storage by `Arc`.
#[derive(Clone)]
pub struct NativeChronologicalTemplateV2 {
    prepared: Arc<ChronologicalPreparationV1>,
    instruments: Arc<InstrumentTableV1>,
    account: AccountModelV1,
    policy_fingerprint: [u8; 32],
    fingerprint: [u8; 32],
}

impl NativeChronologicalTemplateV2 {
    pub fn new(
        market: Arc<FullMarketData>,
        instruments: InstrumentTableV1,
        account: AccountModelV1,
        profile: ChronologicalOHLCV1,
        minimum_notionals: Vec<f64>,
    ) -> Result<Self, String> {
        let end = market.n_bars;
        Self::new_window(
            market,
            0,
            end,
            instruments,
            account,
            profile,
            minimum_notionals,
        )
    }

    #[allow(clippy::too_many_arguments)]
    pub fn new_window(
        market: Arc<FullMarketData>,
        market_start: usize,
        market_end: usize,
        instruments: InstrumentTableV1,
        account: AccountModelV1,
        profile: ChronologicalOHLCV1,
        minimum_notionals: Vec<f64>,
    ) -> Result<Self, String> {
        let account = AccountModelV1::new(
            account.initial_capital,
            account.maintenance_ratio,
            account.slippage_rate,
            account.use_funding,
        )?;
        if market.n_symbols != instruments.len() {
            return Err(
                "chronological template instruments do not match market columns".to_owned(),
            );
        }
        let prepared = ChronologicalPreparationV1::new(
            Arc::clone(&market),
            market_start,
            market_end,
            profile,
            minimum_notionals,
            account.slippage_rate,
        )?;
        if market.volumes[market_start * market.n_symbols..market_end * market.n_symbols]
            .iter()
            .any(|value| !value.is_finite() || *value < 0.0)
        {
            return Err(
                "chronological V2 template requires finite nonnegative visible volumes".to_owned(),
            );
        }
        let policy_fingerprint = policy_fingerprint(
            &instruments,
            account,
            prepared.profile(),
            prepared.minimum_notionals(),
        );
        let fingerprint = template_fingerprint(
            &market,
            market_start,
            market_end,
            prepared.profile(),
            policy_fingerprint,
        );
        Ok(Self {
            prepared: Arc::new(prepared),
            instruments: Arc::new(instruments),
            account,
            policy_fingerprint,
            fingerprint,
        })
    }

    /// Select a local view without copying either the market or opening clocks.
    /// Local bar zero remains an opening observation, not an executable phase.
    pub fn window(&self, start: usize, end: usize) -> Result<Self, String> {
        if start >= end || end > self.bar_count() {
            return Err("chronological template window is outside prepared view".to_owned());
        }
        let prepared = self.prepared.window(start, end)?;
        let (market_start, market_end) = prepared.market_range();
        let fingerprint = template_fingerprint(
            prepared.market(),
            market_start,
            market_end,
            prepared.profile(),
            self.policy_fingerprint,
        );
        Ok(Self {
            prepared: Arc::new(prepared),
            instruments: Arc::clone(&self.instruments),
            account: self.account,
            policy_fingerprint: self.policy_fingerprint,
            fingerprint,
        })
    }

    pub fn fresh_session(&self) -> Result<FullSession, String> {
        let (start, end) = self.market_range();
        let mut owner = FullSession::new_window(
            Arc::clone(self.market()),
            start,
            end,
            self.instruments.contract_sizes().to_vec(),
            self.instruments.leverages().to_vec(),
            self.instruments.fee_rates().to_vec(),
            self.account.initial_capital,
            self.account.maintenance_ratio,
            self.account.slippage_rate,
            self.account.use_funding,
        )?;
        owner.set_prepared_chronological_ohlc(&self.prepared)?;
        Ok(owner)
    }

    #[must_use]
    pub fn bar_count(&self) -> usize {
        let (start, end) = self.market_range();
        end - start
    }

    #[must_use]
    pub fn market_range(&self) -> (usize, usize) {
        self.prepared.market_range()
    }

    #[must_use]
    pub fn market(&self) -> &Arc<FullMarketData> {
        self.prepared.market()
    }

    #[must_use]
    pub fn profile(&self) -> &ChronologicalOHLCV1 {
        self.prepared.profile()
    }

    #[must_use]
    pub fn instruments(&self) -> &InstrumentTableV1 {
        &self.instruments
    }

    #[must_use]
    pub const fn account(&self) -> AccountModelV1 {
        self.account
    }

    #[must_use]
    pub fn minimum_notionals(&self) -> &[f64] {
        self.prepared.minimum_notionals()
    }

    /// Stable execution economics/policy, deliberately independent of the
    /// calendar window. A WFO schedule/strategy identity is still caller-owned.
    #[must_use]
    pub const fn policy_fingerprint(&self) -> [u8; 32] {
        self.policy_fingerprint
    }

    #[must_use]
    pub const fn fingerprint(&self) -> [u8; 32] {
        self.fingerprint
    }

    #[must_use]
    pub fn fingerprint_hex(&self) -> String {
        hex_fingerprint(self.fingerprint)
    }
}

fn policy_fingerprint(
    instruments: &InstrumentTableV1,
    account: AccountModelV1,
    profile: &ChronologicalOHLCV1,
    minimum_notionals: &[f64],
) -> [u8; 32] {
    let mut hash = FingerprintWriter::new();
    hash.bytes(b"native-chronological-policy-v2");
    hash.u16(NATIVE_CHRONOLOGICAL_TEMPLATE_VERSION_V2);
    hash.u16(NATIVE_EXECUTION_PROTOCOL_VERSION_V1);
    hash.bytes(CHRONOLOGY_BUNDLE_FINGERPRINT.as_bytes());
    if profile.contract_code() != 4 {
        hash.bytes(b"additive-command-ingress-v1");
        hash.i64(profile.contract_code());
        hash.bytes(profile.bundle_fingerprint().as_bytes());
    }
    hash.u8(match profile.path() {
        ModeledPathV1::OHLC => 0,
        ModeledPathV1::OLHC => 1,
    });
    hash.bytes(b"last-risk/close-funding/full-eligible/gross-cross-netting/zero-equity-terminal");
    fingerprint_instruments(&mut hash, instruments);
    hash.f64(account.initial_capital);
    hash.f64(account.maintenance_ratio);
    hash.f64(account.slippage_rate);
    hash.bool(account.use_funding);
    hash.usize(minimum_notionals.len());
    for value in minimum_notionals {
        hash.f64(*value);
    }
    hash.finish()
}

fn template_fingerprint(
    market: &FullMarketData,
    start: usize,
    end: usize,
    profile: &ChronologicalOHLCV1,
    policy: [u8; 32],
) -> [u8; 32] {
    let mut hash = FingerprintWriter::new();
    hash.bytes(NATIVE_CHRONOLOGICAL_TEMPLATE_SCHEMA_V2.as_bytes());
    hash.u16(NATIVE_CHRONOLOGICAL_TEMPLATE_VERSION_V2);
    hash.bytes(COMMAND_ABI_VERSION.as_bytes());
    hash.bytes(RESULT_ABI_VERSION.as_bytes());
    hash.bytes(&policy);
    fingerprint_market_window(&mut hash, market, start, end);
    hash.usize(profile.opening_ns().len());
    for opening in profile.opening_ns() {
        hash.i64(*opening);
    }
    hash.finish()
}

#[cfg(test)]
#[path = "chronological_tests.rs"]
mod tests;
