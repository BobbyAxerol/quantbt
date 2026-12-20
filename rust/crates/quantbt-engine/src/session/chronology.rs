//! Explicit modeled OHLC phases on the existing account and lifecycle owner.

use super::*;
use crate::chronology::{first_passage_fraction, mark_with_residual, risk_crossing_with_residual};
mod capacity_closeout;
mod forced_closeout;
mod input_extension;
mod replacement;
pub use capacity_closeout::{
    CAPACITY_CLOSEOUT_SCHEMA_V2, CapacityCloseoutOrderV2, CapacityCloseoutProgressV2,
    CapacityCloseoutWitnessV2, REJECT_LATCHED_LIQUIDATION_V2,
};
pub use forced_closeout::{
    FORCED_CLOSEOUT_SCHEMA_V1, ForcedCloseoutOrderV1, ForcedCloseoutWitnessV1,
    SYSTEM_ORDER_ID_BASE_V1,
};
pub(super) use replacement::DeferredFokReplacement;
use std::collections::VecDeque;

pub const CHRONOLOGICAL_CONTRACT_CODE_V1: i64 =
    quantbt_domain::generated_chronology_contracts::CONTRACT_CODE;

type OrderCrossing = (f64, usize, f64);

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum ModeledPathV1 {
    OHLC,
    OLHC,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum CommandIngressV1 {
    Open,
    CloseAfterFunding,
}

#[derive(Clone, Eq, serde::Serialize, serde::Deserialize)]
pub struct ChronologicalOHLCV1 {
    opening_ns: Arc<[i64]>,
    view_start: usize,
    view_end: usize,
    path: ModeledPathV1,
    ingress: CommandIngressV1,
}

impl std::fmt::Debug for ChronologicalOHLCV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("ChronologicalOHLCV1")
            .field("opening_ns", &self.opening_ns())
            .field("path", &self.path)
            .field("ingress", &self.ingress)
            .finish()
    }
}

impl PartialEq for ChronologicalOHLCV1 {
    fn eq(&self, other: &Self) -> bool {
        self.opening_ns() == other.opening_ns()
            && self.path == other.path
            && self.ingress == other.ingress
    }
}

impl ChronologicalOHLCV1 {
    #[must_use]
    pub fn new(opening_ns: Vec<i64>, path: ModeledPathV1) -> Self {
        let view_end = opening_ns.len();
        Self {
            opening_ns: opening_ns.into(),
            view_start: 0,
            view_end,
            path,
            ingress: CommandIngressV1::Open,
        }
    }

    #[must_use]
    pub fn opening_ns(&self) -> &[i64] {
        &self.opening_ns[self.view_start..self.view_end]
    }

    #[must_use]
    pub const fn path(&self) -> ModeledPathV1 {
        self.path
    }

    #[must_use]
    pub fn with_close_ingress(mut self) -> Self {
        self.ingress = CommandIngressV1::CloseAfterFunding;
        self
    }

    #[must_use]
    pub const fn ingress(&self) -> CommandIngressV1 {
        self.ingress
    }

    #[must_use]
    pub const fn contract_code(&self) -> i64 {
        match self.ingress {
            CommandIngressV1::Open => CHRONOLOGICAL_CONTRACT_CODE_V1,
            CommandIngressV1::CloseAfterFunding => {
                quantbt_domain::generated_close_ingress_contracts::CONTRACT_CODE
            }
        }
    }

    #[must_use]
    pub const fn contract_id(&self) -> &'static str {
        match self.ingress {
            CommandIngressV1::Open => quantbt_domain::generated_chronology_contracts::CONTRACT_ID,
            CommandIngressV1::CloseAfterFunding => {
                quantbt_domain::generated_close_ingress_contracts::CONTRACT_ID
            }
        }
    }

    #[must_use]
    pub const fn bundle_fingerprint(&self) -> &'static str {
        match self.ingress {
            CommandIngressV1::Open => {
                quantbt_domain::generated_chronology_contracts::CHRONOLOGY_BUNDLE_FINGERPRINT
            }
            CommandIngressV1::CloseAfterFunding => {
                quantbt_domain::generated_close_ingress_contracts::CLOSE_INGRESS_BUNDLE_FINGERPRINT
            }
        }
    }

    /// Retain a nonempty local clock window without copying its source.
    pub fn window(&self, start: usize, end: usize) -> Result<Self, String> {
        if start >= end || end > self.view_end - self.view_start {
            return Err("chronology clock window is outside source view".to_owned());
        }
        Ok(Self {
            opening_ns: Arc::clone(&self.opening_ns),
            view_start: self.view_start + start,
            view_end: self.view_start + end,
            path: self.path,
            ingress: self.ingress,
        })
    }
}

/// Validate a local chronology profile against an exact immutable market range.
/// No session or account state is created or advanced.
pub fn validate_chronological_preparation_v1(
    market: &FullMarketData,
    market_start: usize,
    market_end: usize,
    profile: &ChronologicalOHLCV1,
    minimum_notionals: &[f64],
    slippage: f64,
) -> Result<(), String> {
    if market_start >= market_end || market_end > market.n_bars {
        return Err("chronology market range is outside source tape".to_owned());
    }
    if market.n_symbols == 0 {
        return Err("full market tape must contain bars and symbols".to_owned());
    }
    let width = market
        .n_bars
        .checked_mul(market.n_symbols)
        .ok_or_else(|| "market dimensions overflow".to_owned())?;
    if market.observed_close.is_some() {
        return Err("chronology requires an all-observed market tape".into());
    }
    if market.timestamps_ns.len() != market.n_bars
        || market.opens.len() != width
        || market.highs.len() != width
        || market.lows.len() != width
        || market.closes.len() != width
        || market.volumes.len() != width
        || market.funding.len() != width
        || market.funding_mask.len() != market.n_bars
    {
        return Err("full market arrays have inconsistent shapes".to_owned());
    }
    ExecutionModelPlanV1::legacy(slippage)?;
    if slippage >= 1.0 {
        return Err(
            "chronology requires a pristine session and the declared full-quantity cost model"
                .to_owned(),
        );
    }
    let openings = profile.opening_ns();
    if openings.len() != market_end - market_start
        || minimum_notionals.len() != market.n_symbols
        || minimum_notionals
            .iter()
            .any(|value| !value.is_finite() || *value < 0.0)
    {
        return Err(
            "chronology requires aligned opening clocks and finite minimum notionals".to_owned(),
        );
    }
    let closings = &market.timestamps_ns[market_start..market_end];
    for (bar, &opening) in openings.iter().enumerate() {
        if opening == i64::MIN
            || opening >= closings[bar]
            || (bar > 0 && opening < closings[bar - 1])
        {
            return Err("chronology opening/closing intervals overlap or are invalid".to_owned());
        }
        let row_start = (market_start + bar) * market.n_symbols;
        for symbol in 0..market.n_symbols {
            let index = row_start + symbol;
            let (open, high, low, close) = (
                market.opens[index],
                market.highs[index],
                market.lows[index],
                market.closes[index],
            );
            if [open, high, low, close]
                .iter()
                .any(|value| !value.is_finite() || *value <= 0.0)
                || high < open.max(close)
                || low > open.min(close)
                || low > high
                || !market.funding[index].is_finite()
            {
                return Err(
                    "chronology requires finite positive OHLC envelopes and funding".to_owned(),
                );
            }
        }
    }
    Ok(())
}

/// Shared validated inputs, with no mutable financial or execution state.
#[derive(Clone)]
pub struct ChronologicalPreparationV1 {
    market: Arc<FullMarketData>,
    market_start: usize,
    market_end: usize,
    profile: Arc<ChronologicalOHLCV1>,
    minimum_notionals: Arc<[f64]>,
    slippage: f64,
    initial_prices: Arc<[f64]>,
}

impl ChronologicalPreparationV1 {
    pub fn new(
        market: Arc<FullMarketData>,
        market_start: usize,
        market_end: usize,
        profile: ChronologicalOHLCV1,
        minimum_notionals: Vec<f64>,
        slippage: f64,
    ) -> Result<Self, String> {
        validate_chronological_preparation_v1(
            &market,
            market_start,
            market_end,
            &profile,
            &minimum_notionals,
            slippage,
        )?;
        let row_start = market_start * market.n_symbols;
        let initial_prices = Arc::from(&market.closes[row_start..row_start + market.n_symbols]);
        Ok(Self {
            market,
            market_start,
            market_end,
            profile: Arc::new(profile),
            minimum_notionals: minimum_notionals.into(),
            slippage,
            initial_prices,
        })
    }

    #[must_use]
    pub fn market(&self) -> &Arc<FullMarketData> {
        &self.market
    }

    #[must_use]
    pub const fn market_range(&self) -> (usize, usize) {
        (self.market_start, self.market_end)
    }

    #[must_use]
    pub fn profile(&self) -> &ChronologicalOHLCV1 {
        &self.profile
    }

    #[must_use]
    pub fn minimum_notionals(&self) -> &[f64] {
        &self.minimum_notionals
    }

    #[must_use]
    pub const fn slippage(&self) -> f64 {
        self.slippage
    }

    /// Derive a local subview of already validated immutable inputs.
    pub fn window(&self, start: usize, end: usize) -> Result<Self, String> {
        if start >= end || end > self.market_end - self.market_start {
            return Err("chronology market window is outside prepared view".to_owned());
        }
        let market_start = self.market_start + start;
        let row_start = market_start * self.market.n_symbols;
        Ok(Self {
            market: Arc::clone(&self.market),
            market_start,
            market_end: self.market_start + end,
            profile: Arc::new(self.profile.window(start, end)?),
            minimum_notionals: Arc::clone(&self.minimum_notionals),
            slippage: self.slippage,
            initial_prices: Arc::from(
                &self.market.closes[row_start..row_start + self.market.n_symbols],
            ),
        })
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum ChronologyPhaseV1 {
    Open,
    Path,
    Close,
}

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ChronologyPointV1 {
    pub phase: ChronologyPhaseV1,
    pub segment: i8,
    pub fraction: f64,
    pub opening_ns: i64,
    pub closing_ns: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ChronologicalLiquidationV1 {
    pub event_offset: i64,
    pub fill_offset: i64,
    pub equity: f64,
    pub maintenance_margin: f64,
    pub positions: Vec<f64>,
    pub prices: Vec<f64>,
    pub point: ChronologyPointV1,
    pub reason: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum ChronologyRecordV1 {
    PhaseSpan {
        point: ChronologyPointV1,
        event_start: i64,
        event_end: i64,
        fill_start: i64,
        fill_end: i64,
    },
    Trigger {
        point: ChronologyPointV1,
        event_offset: i64,
        fill_offset: i64,
        order_id: i64,
    },
    Funding {
        point: ChronologyPointV1,
        event_offset: i64,
        fill_offset: i64,
        amount: f64,
        positions: Vec<f64>,
        prices: Vec<f64>,
    },
    Liquidation(ChronologicalLiquidationV1),
}

#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub struct ChronologicalCommandDispositionV1 {
    pub local_row: i64,
    pub source_command_index: i64,
    pub action: i64,
    pub order_id: i64,
    pub target_id: i64,
    pub accepted: bool,
    pub reject_code: i64,
    pub canceled_count: i64,
    pub legacy_event_start: i64,
    pub legacy_event_end: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ChronologicalOrderTransitionV1 {
    pub event_offset: i64,
    pub fill_offset: i64,
    pub point: ChronologyPointV1,
    pub event_kind: i64,
    pub status: i64,
    pub order_id: i64,
    pub symbol: i64,
    pub side: i64,
    pub order_type: i64,
    pub qty: f64,
    pub price: f64,
    pub trigger: f64,
    pub tif: i64,
    pub flags: i64,
    pub parent_id: i64,
    pub group_id: i64,
    pub oco_id: i64,
    pub activation: i64,
    pub waiting_parent: i64,
    pub source_command_index: i64,
    pub filled_qty: f64,
    pub reject_code: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct ChronologyIdentityV1 {
    profile: Arc<ChronologicalOHLCV1>,
    minimum_notionals: Arc<[f64]>,
    capture_commands: bool,
    retain_order_journal: bool,
    forced_closeout_fee: Option<f64>,
    capacity_closeout_fee: Option<f64>,
}

#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub(super) struct ChronologyStateV1 {
    identity: ChronologyIdentityV1,
    initial_prices: Arc<[f64]>,
    initial_point: ChronologyPointV1,
    opening_observation_bar: usize,
    prices: Vec<f64>,
    point: ChronologyPointV1,
    records: Vec<ChronologyRecordV1>,
    liquidation: Option<ChronologicalLiquidationV1>,
    command_dispositions: Vec<ChronologicalCommandDispositionV1>,
    order_journal: Vec<ChronologicalOrderTransitionV1>,
    forced_closeout: Option<ForcedCloseoutWitnessV1>,
    capacity_closeout: Option<CapacityCloseoutWitnessV2>,
    submitted_command_count: usize,
    ingress_completed: bool,
}

impl ChronologyStateV1 {
    pub(super) fn validate_checkpoint_shape(
        &self,
        symbols: usize,
        bars: usize,
    ) -> Result<(), String> {
        if self.identity.profile.view_start > self.identity.profile.view_end
            || self.identity.profile.view_end > self.identity.profile.opening_ns.len()
            || self.prices.len() != symbols
            || self.initial_prices.len() != symbols
            || self.identity.minimum_notionals.len() != symbols
            || self.identity.profile.opening_ns().len() != bars
            || self.opening_observation_bar >= bars
            || self.prices.iter().any(|v| !v.is_finite() || *v <= 0.0)
            || !self.point.fraction.is_finite()
            || !(0.0..=1.0).contains(&self.point.fraction)
        {
            return Err("invalid committed chronology shape".to_owned());
        }
        if let Some(witness) = &self.capacity_closeout {
            if self.identity.capacity_closeout_fee.is_none()
                || self.identity.forced_closeout_fee.is_some()
            {
                return Err("capacity liquidation checkpoint policy mismatch".to_owned());
            }
            witness.validate_shape(symbols, bars)?;
        }
        Ok(())
    }

    pub(super) fn reset(&mut self) {
        self.opening_observation_bar = 0;
        self.prices.copy_from_slice(&self.initial_prices);
        self.point = self.initial_point;
        self.records.clear();
        self.liquidation = None;
        self.command_dispositions.clear();
        self.order_journal.clear();
        self.forced_closeout = None;
        self.capacity_closeout = None;
        self.submitted_command_count = 0;
        self.ingress_completed = false;
    }

    pub(super) fn identity(&self) -> ChronologyIdentityV1 {
        self.identity.clone()
    }

    pub(super) fn begin_fresh_observation_at(&mut self, bar: usize, prices: &[f64]) {
        self.opening_observation_bar = bar;
        self.prices.copy_from_slice(prices);
    }
}

pub(super) fn counts(sink: &DetailSink<'_>) -> (i64, i64) {
    let counters = match sink {
        DetailSink::CountOnly(counters) | DetailSink::Collect { counters, .. } => counters,
    };
    (counters.event_count, counters.fill_count)
}

impl FullSession {
    /// Committed input frontier, including batches preempted before admission.
    /// This is observation only; it never completes or retries command work.
    pub fn command_ingress_witness_v1(&self) -> Result<(usize, usize, bool), String> {
        let runtime = self.runtime_status();
        if !runtime.ready
            || runtime.failure.is_some()
            || runtime.uncertain_bar.is_some()
            || runtime.tentative_bar.is_some()
            || self.bar_transaction.is_some()
            || runtime.committed_bar != self.last_bar
        {
            return Err("command ingress witness requires a committed ready owner".to_owned());
        }
        let bar = self
            .last_bar
            .ok_or("command ingress has no committed bar")?;
        let state = self
            .chronology
            .as_ref()
            .ok_or("command ingress requires chronology")?;
        Ok((bar, state.submitted_command_count, state.ingress_completed))
    }

    pub(super) fn validate_chronological_contract(&self) -> Result<(), String> {
        match (&self.chronology, self.event_contract_code) {
            (None, CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE | CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN) => Ok(()),
            (Some(state), code)
                if code==state.identity.profile.contract_code()
                    && self.execution_model == ExecutionModelPlanV1::legacy(self.slippage)? => Ok(()),
            _ => Err("event clock requires its matching immutable chronology/profile and execution model".to_owned()),
        }
    }

    pub fn set_chronological_ohlc(
        &mut self,
        profile: ChronologicalOHLCV1,
        minimum_notionals: Vec<f64>,
    ) -> Result<(), String> {
        self.ensure_chronological_configuration_pristine()?;
        let preparation = ChronologicalPreparationV1::new(
            Arc::clone(&self.market),
            self.market_start,
            self.market_end,
            profile,
            minimum_notionals,
            self.slippage,
        )?;
        self.set_prepared_chronological_ohlc(&preparation)
    }

    fn ensure_chronological_configuration_pristine(&mut self) -> Result<(), String> {
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        if self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.chronology.is_some()
            || self.causal_clock.is_some()
            || self.orders_len() != 0
            || self.positions.iter().any(|value| *value != 0.0)
            || self.equity != self.initial_capital
            || self.execution_model != ExecutionModelPlanV1::legacy(self.slippage)?
            || self.slippage >= 1.0
        {
            return Err(
                "chronology requires a pristine session and the declared full-quantity cost model"
                    .to_owned(),
            );
        }
        Ok(())
    }

    /// Install validated shared inputs without rescanning the market tape.
    pub fn set_prepared_chronological_ohlc(
        &mut self,
        preparation: &ChronologicalPreparationV1,
    ) -> Result<(), String> {
        self.ensure_chronological_configuration_pristine()?;
        if !Arc::ptr_eq(&self.market, &preparation.market)
            || (self.market_start, self.market_end) != preparation.market_range()
            || self.slippage.to_bits() != preparation.slippage.to_bits()
        {
            return Err(
                "prepared chronology requires the same market owner, range, and slippage"
                    .to_owned(),
            );
        }
        let prices = preparation.initial_prices.to_vec();
        let point = ChronologyPointV1 {
            phase: ChronologyPhaseV1::Open,
            segment: -1,
            fraction: 0.0,
            opening_ns: preparation.profile.opening_ns()[0],
            closing_ns: self.timestamp_ns(0),
        };
        self.chronology = Some(ChronologyStateV1 {
            identity: ChronologyIdentityV1 {
                profile: Arc::clone(&preparation.profile),
                minimum_notionals: Arc::clone(&preparation.minimum_notionals),
                capture_commands: false,
                retain_order_journal: false,
                forced_closeout_fee: None,
                capacity_closeout_fee: None,
            },
            initial_prices: Arc::clone(&preparation.initial_prices),
            initial_point: point,
            opening_observation_bar: 0,
            prices,
            point,
            records: Vec::new(),
            liquidation: None,
            command_dispositions: Vec::new(),
            order_journal: Vec::new(),
            forced_closeout: None,
            capacity_closeout: None,
            submitted_command_count: 0,
            ingress_completed: false,
        });
        self.event_contract_code = preparation.profile.contract_code();
        self.margin_cache.valid = false;
        self.bump_derived_versions(DerivedAccountInvalidationV1 {
            risk: true,
            ..Default::default()
        });
        self.invalidate_derived_account_cache();
        Ok(())
    }

    pub fn set_chronological_order_views(&mut self, capture_commands: bool) -> Result<(), String> {
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        if self.chronology.is_none()
            || self.chronology.as_ref().is_none_or(|state| {
                self.event_contract_code != state.identity.profile.contract_code()
            })
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.orders_len() != 0
            || self.positions.iter().any(|value| *value != 0.0)
            || self.equity != self.initial_capital
        {
            return Err(
                "chronology order views require a configured pristine session before execution"
                    .to_owned(),
            );
        }
        let state = self
            .chronology
            .as_mut()
            .expect("validated chronology owner");
        state.identity.capture_commands = capture_commands;
        state.command_dispositions.clear();
        Ok(())
    }

    pub fn set_chronological_order_journal(&mut self, retain: bool) -> Result<(), String> {
        self.runtime
            .ensure_ready()
            .map_err(|error| error.to_string())?;
        if self.chronology.is_none()
            || self.chronology.as_ref().is_none_or(|state| {
                self.event_contract_code != state.identity.profile.contract_code()
            })
            || self.last_bar.is_some()
            || self.bar_transaction.is_some()
            || self.orders_len() != 0
            || self.positions.iter().any(|value| *value != 0.0)
            || self.equity != self.initial_capital
        {
            return Err(
                "chronology order journal requires a configured pristine session before execution"
                    .to_owned(),
            );
        }
        let state = self
            .chronology
            .as_mut()
            .expect("validated chronology owner");
        state.identity.retain_order_journal = retain;
        state.order_journal.clear();
        Ok(())
    }

    #[must_use]
    pub fn chronological_order_journal(&self) -> Option<&[ChronologicalOrderTransitionV1]> {
        self.chronology.as_ref().and_then(|state| {
            state
                .identity
                .retain_order_journal
                .then_some(state.order_journal.as_slice())
        })
    }

    #[cfg(test)]
    pub(super) fn chronological_order_journal_capacity(&self) -> usize {
        self.chronology
            .as_ref()
            .map_or(0, |state| state.order_journal.capacity())
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn record_chronological_order(
        &mut self,
        order: &OrderState,
        offsets: (i64, i64),
        event_kind: i64,
        status: i64,
        filled_qty: f64,
        reject_code: i64,
    ) {
        let Some(state) = self
            .chronology
            .as_mut()
            .filter(|state| state.identity.retain_order_journal)
        else {
            return;
        };
        state.order_journal.push(ChronologicalOrderTransitionV1 {
            event_offset: offsets.0,
            fill_offset: offsets.1,
            point: state.point,
            event_kind,
            status,
            order_id: order.order_id,
            symbol: i64::from(order.symbol),
            side: i64::from(order.side),
            order_type: i64::from(order.order_type),
            qty: order.qty,
            price: order.price,
            trigger: order.trigger,
            tif: i64::from(order.tif),
            flags: i64::from(order.flags),
            parent_id: order.parent_id,
            group_id: order.group_id,
            oco_id: order.oco_id,
            activation: i64::from(order.activation),
            waiting_parent: i64::from(order.waiting_parent),
            source_command_index: order.command_index,
            filled_qty,
            reject_code,
        });
    }

    pub(super) fn record_chronological_order_handle(
        &mut self,
        handle: OrderHandle,
        offsets: (i64, i64),
        event_kind: i64,
    ) {
        if self
            .chronology
            .as_ref()
            .is_some_and(|state| state.identity.retain_order_journal)
            && let Some(order) = self.orders.get(handle).copied()
        {
            self.record_chronological_order(&order, offsets, event_kind, order.status, 0.0, 0);
        }
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn release_order_observed(
        &mut self,
        handle: OrderHandle,
        status: i64,
        event_kind: i64,
        filled_qty: f64,
        reject_code: i64,
        offsets: (i64, i64),
    ) -> Result<Option<OrderState>, String> {
        let released =
            self.release_order_with_terminal(handle, status, event_kind, filled_qty, reject_code)?;
        // Fills are captured before sink.fill, before child activation and OCO cancellation.
        if event_kind != EVENT_FILL
            && let Some(order) = &released
        {
            self.record_chronological_order(
                order,
                offsets,
                event_kind,
                status,
                filled_qty,
                reject_code,
            );
        }
        Ok(released)
    }

    #[must_use]
    pub fn chronological_command_dispositions(
        &self,
    ) -> Option<&[ChronologicalCommandDispositionV1]> {
        self.chronology.as_ref().and_then(|state| {
            state
                .identity
                .capture_commands
                .then_some(state.command_dispositions.as_slice())
        })
    }

    #[must_use]
    pub fn chronological_active_orders(&self) -> ActiveOrderBuffer {
        let mut output = ActiveOrderBuffer::default();
        for handle in self.lifecycle_indexes.live_priority_iter() {
            if let Some(order) = self.orders.get(handle) {
                output.push(order);
            }
        }
        output
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn finish_chronological_command(
        &mut self,
        local_row: usize,
        code: &[i64],
        accepted: bool,
        reject_code: i64,
        canceled_count: i64,
        legacy_event_start: i64,
        legacy_event_end: i64,
    ) -> Result<(), String> {
        let max_reject = if self.capacity_closeout_fee_v2().is_some() {
            REJECT_LATCHED_LIQUIDATION_V2
        } else if self.owned_execution.is_some() {
            13
        } else {
            8
        };
        let Some(state) = self
            .chronology
            .as_mut()
            .filter(|state| state.identity.capture_commands)
        else {
            return Ok(());
        };
        let valid_reject = (1..=max_reject).contains(&reject_code)
            || (code[0] == ACTION_REPLACE
                && matches!(
                    reject_code,
                    REJECT_FOK_INSUFFICIENT_QUANTITY | REJECT_EXPIRED_REPLACEMENT
                ));
        if legacy_event_start < 0
            || legacy_event_end <= legacy_event_start
            || canceled_count < 0
            || (!accepted && !valid_reject)
        {
            return Err(
                "chronology command completion is missing valid legacy event evidence".to_owned(),
            );
        }
        state
            .command_dispositions
            .push(ChronologicalCommandDispositionV1 {
                local_row: local_row as i64,
                source_command_index: code[12],
                action: code[0],
                order_id: code[6],
                target_id: code[7],
                accepted,
                reject_code: if accepted { 0 } else { reject_code },
                canceled_count,
                legacy_event_start,
                legacy_event_end,
            });
        Ok(())
    }

    #[must_use]
    pub fn chronological_records(&self) -> &[ChronologyRecordV1] {
        self.chronology
            .as_ref()
            .map_or(&[], |state| state.records.as_slice())
    }

    #[must_use]
    pub fn chronological_profile(&self) -> Option<&ChronologicalOHLCV1> {
        self.chronology
            .as_ref()
            .map(|state| state.identity.profile.as_ref())
    }

    #[must_use]
    pub fn chronological_minimum_notionals(&self) -> Option<&[f64]> {
        self.chronology
            .as_ref()
            .map(|state| state.identity.minimum_notionals.as_ref())
    }

    #[must_use]
    pub fn chronological_liquidation(&self) -> Option<&ChronologicalLiquidationV1> {
        self.chronology
            .as_ref()
            .and_then(|state| state.liquidation.as_ref())
    }

    pub(super) fn valuation_price(&self, bar: usize, symbol: usize) -> f64 {
        self.chronology
            .as_ref()
            .map_or_else(|| self.close(bar, symbol), |state| state.prices[symbol])
    }

    pub(super) fn validate_chronological_expiry(
        &self,
        expiry: Option<i64>,
    ) -> Result<Option<usize>, String> {
        let Some(expiry) = expiry else {
            return Ok(None);
        };
        let profile = &self
            .chronology
            .as_ref()
            .expect("chronological owner")
            .identity
            .profile;
        let closing = &self.market.timestamps_ns[self.market_start..self.market_end];
        if profile.opening_ns().binary_search(&expiry).is_err()
            && closing.binary_search(&expiry).is_err()
        {
            return Err(
                "chronology expiry must name an explicit opening or closing boundary".to_owned(),
            );
        }
        Ok(Some(closing.partition_point(|value| *value < expiry)))
    }

    pub(super) fn build_request_order(
        &self,
        code: &[i64],
        value: &[f64],
        expiry: super::CommandExpiryValueV1,
    ) -> Result<OrderState, String> {
        if self.chronology.is_none() {
            return match expiry {
                super::CommandExpiryValueV1::Legacy(value_expiry) => {
                    Ok(Self::build_order(code, value, value_expiry))
                }
                super::CommandExpiryValueV1::Exact(_) => {
                    Err("exact UTC expiry requires a chronological session".to_owned())
                }
            };
        }
        let expiry = expiry.exact_ns();
        let bar = self.validate_chronological_expiry(expiry)?;
        let mut order = Self::build_order(code, value, bar.map_or(-1, |bar| bar as i64));
        order.command_index = code[12];
        order.expires_at_ns = expiry;
        Ok(order)
    }

    pub(super) fn chronological_fill_decision(&self, order: &OrderState) -> FillDecisionV1 {
        let price = self
            .chronology
            .as_ref()
            .expect("chronological owner")
            .prices[order.symbol as usize];
        let stop = matches!(
            order.order_type as i64,
            ORDER_STOP_MARKET | ORDER_STOP_LIMIT
        );
        let mut armed = order.trigger_armed;
        if stop && !armed {
            armed = if order.side > 0 {
                price >= order.trigger
            } else {
                price <= order.trigger
            };
            if !armed {
                return FillDecisionV1::no_fill(false, 0, 0);
            }
        }
        if matches!(order.order_type as i64, ORDER_MARKET | ORDER_STOP_MARKET) {
            return FillDecisionV1 {
                raw_price: Some(price),
                triggered: armed,
                reason: 0,
                ambiguity: 0,
                apply_price_cost: true,
            };
        }
        let touched = if order.side > 0 {
            price <= order.price
        } else {
            price >= order.price
        };
        let slipped = price * (1.0 + f64::from(order.side) * self.slippage);
        let execution = if order.side > 0 {
            order.price.min(slipped)
        } else {
            order.price.max(slipped)
        };
        FillDecisionV1 {
            raw_price: touched.then_some(execution),
            triggered: armed,
            reason: 0,
            ambiguity: 0,
            apply_price_cost: false,
        }
    }

    // Revalue the proposed book before rounding. Adding a delta to an
    // already rounded basket loses the contribution of other symbols.
    pub(super) fn chronological_margins(&self, proposed: Option<(usize, f64)>) -> (f64, f64) {
        let prices = &self
            .chronology
            .as_ref()
            .expect("chronological owner")
            .prices;
        let mut initial = crate::chronology::SimultaneousSum::default();
        let mut maintenance = crate::chronology::SimultaneousSum::default();
        for (symbol, &price) in prices.iter().enumerate() {
            let qty = match proposed {
                Some((leg, qty)) if leg == symbol => qty,
                _ => self.positions[symbol],
            };
            if qty == 0.0 {
                continue;
            }
            let value = self.margin_notional(symbol, qty, price);
            initial.add(value / self.leverages[symbol]);
            maintenance.add(value * self.maintenance_ratio);
        }
        (initial.total(), maintenance.total())
    }

    pub(super) fn chronological_fill_reject(
        &self,
        order: &OrderState,
        delta: f64,
        execution: f64,
        fee: f64,
    ) -> Result<i64, String> {
        let state = self.chronology.as_ref().expect("chronological owner");
        let symbol = order.symbol as usize;
        let multiplier = self.contract_sizes[symbol];
        if !order.reduce_only()
            && owned_execution::below_grid_minimum(
                delta.abs(),
                self.owned_execution
                    .as_ref()
                    .map_or(0.0, |s| s.quantity_steps()[symbol]),
                execution,
                multiplier,
                state.identity.minimum_notionals[symbol],
            )
        {
            return Ok(8);
        }
        let current = self.positions[symbol];
        let point = state.prices[symbol];
        let mut residual = self.equity_residual;
        let marked = crate::chronology::post_equity(
            self.equity,
            &mut residual,
            self.signed_exposure(symbol, delta, point - execution),
        );
        let equity = crate::chronology::post_equity(marked, &mut residual, -fee);
        let (projected_im, projected_maintenance) =
            self.chronological_margins(Some((symbol, current + delta)));
        if !equity.is_finite() || !projected_im.is_finite() || !projected_maintenance.is_finite() {
            return Err("chronological post-fill equity/margin arithmetic overflow".to_owned());
        }
        let reduction = current * delta < 0.0 && delta.abs() <= current.abs();
        let allowed = if order.reduce_only() && reduction {
            equity >= 0.0
        } else {
            equity >= projected_im
                && (reduction || projected_maintenance <= 0.0 || equity > projected_maintenance)
        };
        Ok(if allowed {
            0
        } else {
            REJECT_INSUFFICIENT_MARGIN
        })
    }

    pub(super) fn record_chronological_trigger(&mut self, order_id: i64, offsets: (i64, i64)) {
        let state = self.chronology.as_mut().expect("chronological owner");
        state.records.push(ChronologyRecordV1::Trigger {
            point: state.point,
            event_offset: offsets.0,
            fill_offset: offsets.1,
            order_id,
        });
    }

    fn chronological_span(&mut self, sink: &DetailSink<'_>, start: (i64, i64)) {
        let end = counts(sink);
        let state = self.chronology.as_mut().expect("chronological owner");
        state.records.push(ChronologyRecordV1::PhaseSpan {
            point: state.point,
            event_start: start.0,
            event_end: end.0,
            fill_start: start.1,
            fill_end: end.1,
        });
    }

    fn chronological_mark(&mut self, prices: &[f64]) -> Result<(), String> {
        let state = self.chronology.as_ref().expect("chronological owner");
        let result = mark_with_residual(
            self.equity,
            &self.positions,
            &state.prices,
            prices,
            prices,
            &self.contract_sizes,
            &self.leverages,
            &vec![self.maintenance_ratio; self.market.n_symbols],
            self.owned_execution.as_ref().map(|o| o.quantity_steps()),
            &mut self.equity_residual,
        )?;
        self.equity = result.equity;
        self.chronology
            .as_mut()
            .expect("chronological owner")
            .prices
            .copy_from_slice(prices);
        self.margin_cache.valid = false;
        self.bump_derived_versions(DerivedAccountInvalidationV1 {
            mark: true,
            wallet: true,
            ..Default::default()
        });
        self.invalidate_derived_account_cache();
        Ok(())
    }

    fn chronological_liquidate(
        &mut self,
        bar: usize,
        reason: i64,
        sink: &mut DetailSink<'_>,
        canceled: &mut i64,
    ) -> Result<(), String> {
        if self.capacity_closeout_fee_v2().is_some() {
            self.latch_capacity_closeout_v2(bar, reason);
            self.lifecycle_candidates.clear();
            self.lifecycle_indexes
                .append_live_priority_handles(&mut self.lifecycle_candidates);
            for index in 0..self.lifecycle_candidates.len() {
                let handle = self.lifecycle_candidates[index];
                if let Some(order) = self.release_order_observed(
                    handle,
                    STATUS_CANCELED,
                    EVENT_CANCEL,
                    0.0,
                    0,
                    counts(sink),
                )? {
                    *canceled += 1;
                    Self::add_event(
                        sink,
                        EVENT_CANCEL,
                        STATUS_CANCELED,
                        order.order_id,
                        -1,
                        order.symbol as i64,
                    );
                }
            }
            return self.advance_capacity_closeout_v2(bar, sink);
        }
        let (_, maintenance_margin) = self.close_margin(bar);
        let offsets = counts(sink);
        let state = self.chronology.as_mut().expect("chronological owner");
        let witness = ChronologicalLiquidationV1 {
            event_offset: offsets.0,
            fill_offset: offsets.1,
            equity: self.equity,
            maintenance_margin,
            positions: self.positions.clone(),
            prices: state.prices.clone(),
            point: state.point,
            reason,
        };
        state
            .records
            .push(ChronologyRecordV1::Liquidation(witness.clone()));
        state.liquidation = Some(witness);
        let actual_closeout = self.forced_closeout_fee_v1().is_some();
        if !actual_closeout {
            self.liquidate(bar, reason)?;
        }
        self.lifecycle_candidates.clear();
        self.lifecycle_indexes
            .append_live_priority_handles(&mut self.lifecycle_candidates);
        for index in 0..self.lifecycle_candidates.len() {
            let handle = self.lifecycle_candidates[index];
            if let Some(order) = self.release_order_observed(
                handle,
                STATUS_CANCELED,
                EVENT_CANCEL,
                0.0,
                0,
                counts(sink),
            )? {
                *canceled += 1;
                Self::add_event(
                    sink,
                    EVENT_CANCEL,
                    STATUS_CANCELED,
                    order.order_id,
                    -1,
                    order.symbol as i64,
                );
            }
        }
        if actual_closeout {
            self.execute_forced_closeout_v1(bar, reason, sink)?;
        }
        Ok(())
    }

    pub(super) fn chronological_risk(
        &mut self,
        bar: usize,
        reason: i64,
        sink: &mut DetailSink<'_>,
        canceled: &mut i64,
    ) -> Result<bool, String> {
        if self.capacity_closeout_pending_v2() {
            self.advance_capacity_closeout_v2(bar, sink)?;
            return Ok(self.liquidated);
        }
        let (_, maintenance) = self.close_margin(bar);
        if self.positions.iter().any(|quantity| *quantity != 0.0) && self.equity <= maintenance {
            self.chronological_liquidate(bar, reason, sink, canceled)?;
            return Ok(self.liquidated);
        }
        Ok(false)
    }

    fn chronological_expire(
        &mut self,
        bar: usize,
        clock: i64,
        sink: &mut DetailSink<'_>,
        canceled: &mut i64,
    ) -> Result<(), String> {
        self.lifecycle_candidates.clear();
        self.lifecycle_indexes
            .append_due_expiry_handles(bar as u32, &mut self.lifecycle_candidates);
        self.expiry_scan_count += self.lifecycle_candidates.len() as u64;
        for index in 0..self.lifecycle_candidates.len() {
            let handle = self.lifecycle_candidates[index];
            let Some(order) = self.orders.get(handle).copied() else {
                continue;
            };
            if order.status == STATUS_PENDING
                && order.expires_at_ns.is_some_and(|expiry| expiry <= clock)
            {
                self.release_order_observed(
                    handle,
                    STATUS_CANCELED,
                    EVENT_EXPIRE,
                    0.0,
                    0,
                    counts(sink),
                )?;
                *canceled += 1;
                Self::add_event(
                    sink,
                    EVENT_EXPIRE,
                    STATUS_CANCELED,
                    order.order_id,
                    -1,
                    order.symbol as i64,
                );
            }
        }
        Ok(())
    }

    pub(super) fn project_chronological_open(
        &self,
        bar: usize,
    ) -> Result<PreCommandAccountProjectionV1, String> {
        if self.capacity_closeout_fee_v2().is_some() {
            return Err("capacity liquidation pre-command projection requires separate frontier qualification".to_owned());
        }
        let state = self.chronology.as_ref().expect("chronological owner");
        let prices: Vec<_> = (0..self.market.n_symbols)
            .map(|symbol| self.open(bar, symbol))
            .collect();
        let mut residual = self.equity_residual;
        let row = mark_with_residual(
            self.equity,
            &self.positions,
            &state.prices,
            &prices,
            &prices,
            &self.contract_sizes,
            &self.leverages,
            &vec![self.maintenance_ratio; self.market.n_symbols],
            self.owned_execution.as_ref().map(|o| o.quantity_steps()),
            &mut residual,
        )?;
        let liquidated = self.positions.iter().any(|quantity| *quantity != 0.0)
            && row.equity <= row.maintenance_margin;
        Ok(PreCommandAccountProjectionV1 {
            equity: if liquidated {
                if self.forced_closeout_fee_v1().is_some() {
                    self.project_closeout_equity_v1(row.equity, residual, &prices)?
                } else {
                    0.0
                }
            } else {
                row.equity
            },
            funding: 0.0,
            initial_margin: if liquidated { 0.0 } else { row.initial_margin },
            maintenance_margin: if liquidated {
                0.0
            } else {
                row.maintenance_margin
            },
            liquidated,
            liquidation_reason: if liquidated { LIQ_INTRABAR } else { LIQ_NONE },
        })
    }

    fn chronological_crossing(
        &self,
        end: &[f64],
    ) -> Result<(Option<f64>, Vec<OrderCrossing>), String> {
        let state = self.chronology.as_ref().expect("chronological owner");
        let mut crossings = Vec::new();
        for handle in self.lifecycle_indexes.live_priority_iter() {
            let Some(order) = self.orders.get(handle) else {
                continue;
            };
            if !order.active || order.status != STATUS_PENDING {
                continue;
            }
            if !self.owned_can_cross(order) {
                continue;
            }
            let symbol = order.symbol as usize;
            let (threshold, above) = if matches!(
                order.order_type as i64,
                ORDER_STOP_MARKET | ORDER_STOP_LIMIT
            ) && !order.trigger_armed
            {
                (order.trigger, order.side > 0)
            } else if matches!(order.order_type as i64, ORDER_LIMIT | ORDER_STOP_LIMIT) {
                (order.price, order.side < 0)
            } else {
                crossings.push((0.0, symbol, state.prices[symbol]));
                continue;
            };
            if let Some(fraction) =
                first_passage_fraction(state.prices[symbol], end[symbol], threshold, above)?
            {
                crossings.push((fraction, symbol, threshold));
            }
        }
        let risk = if self.positions.iter().any(|quantity| *quantity != 0.0) {
            risk_crossing_with_residual(
                self.equity,
                self.equity_residual,
                &self.positions,
                &state.prices,
                end,
                &state.prices,
                end,
                &self.contract_sizes,
                &vec![self.maintenance_ratio; self.market.n_symbols],
                self.owned_execution.as_ref().map(|o| o.quantity_steps()),
            )?
        } else {
            None
        };
        Ok((risk, crossings))
    }

    fn chronological_match(
        &mut self,
        bar: usize,
        sink: &mut DetailSink<'_>,
        totals: &mut (f64, f64, i64, i64),
    ) -> Result<(), String> {
        self.chronological_match_with_replacements(bar, sink, totals, &mut VecDeque::new())
    }

    fn chronological_match_with_replacements(
        &mut self,
        bar: usize,
        sink: &mut DetailSink<'_>,
        totals: &mut (f64, f64, i64, i64),
        replacements: &mut VecDeque<DeferredFokReplacement>,
    ) -> Result<(), String> {
        if self.capacity_closeout_pending_v2() && replacements.is_empty() {
            return Ok(());
        }
        let start = counts(sink);
        let (fee, turnover, rejected, canceled) =
            self.match_pending_orders(bar, sink, replacements)?;
        totals.0 += fee;
        totals.1 += turnover;
        totals.2 += rejected;
        totals.3 += canceled;
        self.chronological_span(sink, start);
        Ok(())
    }

    fn walk_chronological_segment(
        &mut self,
        bar: usize,
        end: &[f64],
        segment: i8,
        sink: &mut DetailSink<'_>,
        totals: &mut (f64, f64, i64, i64),
    ) -> Result<(), String> {
        let mut progress = 0.0;
        while !self.liquidated {
            if self.capacity_closeout_pending_v2() {
                self.chronological_mark(end)?;
                let state = self.chronology.as_mut().unwrap();
                state.point.phase = ChronologyPhaseV1::Path;
                state.point.segment = segment;
                state.point.fraction = 1.0;
                return Ok(());
            }
            self.runtime
                .ensure_ready()
                .map_err(|error| error.to_string())?;
            let (risk, crossings) = self.chronological_crossing(end)?;
            let order = crossings.iter().map(|row| row.0).reduce(f64::min);
            let fraction = match (risk, order) {
                (Some(a), Some(b)) => a.min(b),
                (Some(a), None) | (None, Some(a)) => a,
                (None, None) => 1.0,
            };
            let state = self.chronology.as_ref().expect("chronological owner");
            let mut prices = end.to_vec();
            if fraction < 1.0 {
                // Different levels may have the same binary64 passage
                // fraction. On a monotone segment the nearest level wins,
                // regardless of insertion order. Prices are strictly positive.
                prices.fill(0.0);
                if fraction > 0.0 {
                    for &(crossing, symbol, threshold) in &crossings {
                        if crossing == fraction {
                            let chosen = &mut prices[symbol];
                            *chosen = if *chosen == 0.0 {
                                threshold
                            } else if end[symbol] > state.prices[symbol] {
                                chosen.min(threshold)
                            } else {
                                chosen.max(threshold)
                            };
                        }
                    }
                }
                for (i, price) in prices.iter_mut().enumerate() {
                    if *price == 0.0 {
                        let start = state.prices[i];
                        *price = start + (end[i] - start) * fraction;
                    }
                }
            }
            self.chronological_mark(&prices)?;
            progress += (1.0 - progress) * fraction;
            let state = self.chronology.as_mut().expect("chronological owner");
            state.point.phase = ChronologyPhaseV1::Path;
            state.point.segment = segment;
            state.point.fraction = progress;
            if risk == Some(fraction) {
                let start = counts(sink);
                self.chronological_liquidate(bar, LIQ_INTRABAR, sink, &mut totals.3)?;
                self.chronological_span(sink, start);
                if self.capacity_closeout_pending_v2() {
                    self.chronological_mark(end)?;
                    let state = self.chronology.as_mut().unwrap();
                    state.point.phase = ChronologyPhaseV1::Path;
                    state.point.segment = segment;
                    state.point.fraction = 1.0;
                }
                return Ok(());
            }
            if fraction == 1.0 && segment == 2 {
                return Ok(());
            }
            let before = (counts(sink), self.chronological_records().len());
            if self.chronological_risk(bar, LIQ_INTRABAR, sink, &mut totals.3)? {
                self.chronological_span(sink, before.0);
                return Ok(());
            }
            self.chronological_match(bar, sink, totals)?;
            if fraction == 1.0 || self.liquidated {
                return Ok(());
            }
            // The span itself does not count as matching progress.
            if fraction == 0.0 && before == (counts(sink), self.chronological_records().len() - 1) {
                return Err("chronological matching made no progress at a due crossing".to_owned());
            }
        }
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    fn chronological_ingress(
        &mut self,
        bar: usize,
        codes: &[i64],
        values: &[f64],
        expiry: CommandExpiryV1<'_>,
        command_count: usize,
        sink: &mut DetailSink<'_>,
        cancel_scopes: Option<&CancelCreatorScopeV1>,
        totals: &mut (f64, f64, i64, i64),
        replacements: &mut VecDeque<DeferredFokReplacement>,
    ) -> Result<(), String> {
        let start = counts(sink);
        let (targets, canceled) = if self.capacity_closeout_latched_v2() {
            (false, 0)
        } else {
            self.owned_supersede_targets(codes, command_count, sink)?
        };
        totals.3 += canceled;
        self.chronological_span(sink, start);
        if targets {
            self.chronological_match(bar, sink, totals)?;
            if self.liquidated {
                return Ok(());
            }
        }
        let start = counts(sink);
        let (rejected, canceled) = self.process_commands(
            bar,
            codes,
            values,
            expiry,
            command_count,
            sink,
            cancel_scopes,
            replacements,
        )?;
        totals.2 += rejected;
        totals.3 += canceled;
        self.chronological_span(sink, start);
        self.chronology.as_mut().unwrap().ingress_completed = true;
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn step_chronological(
        &mut self,
        bar: usize,
        codes: &[i64],
        values: &[f64],
        expiry: super::CommandExpiryV1<'_>,
        command_count: usize,
        output_mask: u8,
        materialize_rows: bool,
        buffers: &mut StepBuffers,
        cancel_scopes: Option<&CancelCreatorScopeV1>,
    ) -> Result<FullStepResult, String> {
        let opening_observation = self
            .chronology
            .as_ref()
            .is_some_and(|state| state.opening_observation_bar == bar);
        if (opening_observation && command_count != 0) || self.chronology.is_none() {
            return Err("chronological commands must follow the opening observation".to_owned());
        }
        let close_ingress = self.chronology.as_ref().unwrap().identity.profile.ingress
            == CommandIngressV1::CloseAfterFunding;
        if self.event_contract_code
            != self
                .chronology
                .as_ref()
                .unwrap()
                .identity
                .profile
                .contract_code()
            || self.execution_model != ExecutionModelPlanV1::legacy(self.slippage)?
        {
            return Err(
                "chronology execution contract/model changed after configuration".to_owned(),
            );
        }
        self.owned_begin_bar(bar)?;
        if self.forced_closeout_fee_v1().is_some() || self.capacity_closeout_fee_v2().is_some() {
            for row in codes.as_chunks::<CODE_WIDTH>().0 {
                if row[6..11].iter().any(|id| *id >= SYSTEM_ORDER_ID_BASE_V1) {
                    return Err(
                        "caller identities overlap reserved native system-order namespace"
                            .to_owned(),
                    );
                }
            }
        }
        for index in 0..expiry.len() {
            self.validate_chronological_expiry(expiry.at(index).exact_ns())?;
        }
        self.owned_note_sources(codes, command_count)?;
        buffers.clear();
        let state = self.chronology.as_mut().expect("chronological owner");
        state.records.clear();
        state.command_dispositions.clear();
        state.order_journal.clear();
        state.submitted_command_count = command_count;
        state.ingress_completed = false;
        state.point = ChronologyPointV1 {
            phase: ChronologyPhaseV1::Open,
            segment: -1,
            fraction: 0.0,
            opening_ns: state.identity.profile.opening_ns()[bar],
            closing_ns: self.market.timestamps_ns[self.market_start + bar],
        };
        let mut counters = StepCounters::default();
        let mut sink = if output_mask & (OUTPUT_FILLS | OUTPUT_EVENTS) != 0 {
            DetailSink::Collect {
                counters: &mut counters,
                buffers,
            }
        } else {
            DetailSink::CountOnly(&mut counters)
        };
        let mut totals = (0.0, 0.0, 0, 0);
        let mut replacements = VecDeque::new();
        let mut funding = 0.0;
        if !opening_observation && !self.liquidated {
            let open: Vec<_> = (0..self.market.n_symbols)
                .map(|symbol| self.open(bar, symbol))
                .collect();
            self.chronological_mark(&open)?;
            let start = counts(&sink);
            self.chronological_expire(
                bar,
                self.chronology.as_ref().unwrap().point.opening_ns,
                &mut sink,
                &mut totals.3,
            )?;
            let opening_liquidated =
                self.chronological_risk(bar, LIQ_INTRABAR, &mut sink, &mut totals.3)?;
            self.chronological_span(&sink, start);
            if !opening_liquidated {
                if !close_ingress {
                    self.chronological_ingress(
                        bar,
                        codes,
                        values,
                        expiry,
                        command_count,
                        &mut sink,
                        cancel_scopes,
                        &mut totals,
                        &mut replacements,
                    )?;
                }
                let start = counts(&sink);
                self.chronological_expire(
                    bar,
                    self.chronology.as_ref().unwrap().point.opening_ns,
                    &mut sink,
                    &mut totals.3,
                )?;
                self.chronological_span(&sink, start);
                self.bar_volumes.fill(0.0);
                self.execution_model
                    .begin_bar(&self.bar_volumes, &mut self.liquidity_ledger)?;
                self.chronological_match_with_replacements(
                    bar,
                    &mut sink,
                    &mut totals,
                    &mut replacements,
                )?;
                let path = self.chronology.as_ref().unwrap().identity.profile.path;
                for segment in 0..3 {
                    if self.liquidated {
                        break;
                    }
                    let end: Vec<_> = (0..self.market.n_symbols)
                        .map(|symbol| match (path, segment) {
                            (ModeledPathV1::OHLC, 0) | (ModeledPathV1::OLHC, 1) => {
                                self.high(bar, symbol)
                            }
                            (ModeledPathV1::OHLC, 1) | (ModeledPathV1::OLHC, 0) => {
                                self.low(bar, symbol)
                            }
                            _ => self.close(bar, symbol),
                        })
                        .collect();
                    self.walk_chronological_segment(bar, &end, segment, &mut sink, &mut totals)?;
                }
            }
            if !self.liquidated {
                let state = self.chronology.as_mut().unwrap();
                state.point.phase = ChronologyPhaseV1::Close;
                state.point.segment = 2;
                state.point.fraction = 1.0;
                let start = counts(&sink);
                self.chronological_expire(bar, self.timestamp_ns(bar), &mut sink, &mut totals.3)?;
                if self.use_funding && self.has_funding_event(bar) {
                    let mut costs = Vec::with_capacity(self.market.n_symbols);
                    let mut net = crate::chronology::SimultaneousSum::default();
                    for symbol in 0..self.market.n_symbols {
                        let position = self.positions[symbol];
                        let cost = self.signed_exposure(
                            symbol,
                            position,
                            self.valuation_price(bar, symbol),
                        ) * self.funding(bar, symbol);
                        net.add(cost);
                        costs.push(cost);
                    }
                    funding = net.total();
                    if !funding.is_finite() || !(self.equity - funding).is_finite() {
                        return Err("chronological funding arithmetic overflow".to_owned());
                    }
                    for (symbol, &cost) in costs.iter().enumerate() {
                        self.owned_observe_funding(symbol, cost)?;
                    }
                    self.observe_executed_funding(bar, &costs, funding);
                    self.equity = crate::chronology::post_equity(
                        self.equity,
                        &mut self.equity_residual,
                        -funding,
                    );
                    let state = self.chronology.as_mut().unwrap();
                    state.records.push(ChronologyRecordV1::Funding {
                        point: state.point,
                        event_offset: counts(&sink).0,
                        fill_offset: counts(&sink).1,
                        amount: funding,
                        positions: self.positions.clone(),
                        prices: state.prices.clone(),
                    });
                    self.bump_derived_versions(DerivedAccountInvalidationV1 {
                        funding: true,
                        wallet: true,
                        ..Default::default()
                    });
                    self.invalidate_derived_account_cache();
                }
                let close_liquidated =
                    self.chronological_risk(bar, LIQ_AFTER_FUNDING, &mut sink, &mut totals.3)?;
                self.chronological_span(&sink, start);
                if !close_liquidated {
                    self.chronological_match(bar, &mut sink, &mut totals)?;
                    if close_ingress && !self.liquidated {
                        self.chronological_ingress(
                            bar,
                            codes,
                            values,
                            expiry,
                            command_count,
                            &mut sink,
                            cancel_scopes,
                            &mut totals,
                            &mut replacements,
                        )?;
                        let start = counts(&sink);
                        self.chronological_expire(
                            bar,
                            self.timestamp_ns(bar),
                            &mut sink,
                            &mut totals.3,
                        )?;
                        self.chronological_span(&sink, start);
                        self.chronological_match_with_replacements(
                            bar,
                            &mut sink,
                            &mut totals,
                            &mut replacements,
                        )?;
                    }
                }
            }
        }
        debug_assert!(replacements.is_empty());
        let dispositions = &mut self.chronology.as_mut().unwrap().command_dispositions;
        // Tape rows and actual event order have separate clocks. Publish
        // dispositions in input order after all due matching has completed.
        if !dispositions
            .windows(2)
            .all(|rows| rows[0].local_row < rows[1].local_row)
        {
            dispositions.sort_unstable_by_key(|row| row.local_row);
        }
        if let Some(closeout) = self.forced_closeout_witness_v1().filter(|w| w.bar == bar) {
            for order in &closeout.orders {
                totals.0 += order.ordinary_fee + order.additional_fee;
                totals.1 += order.quantity * order.price * self.contract_sizes[order.symbol];
            }
        }
        if let Some(closeout) = self.capacity_closeout_witness_v2() {
            for row in closeout.orders.iter().filter(|row| row.bar == bar) {
                totals.0 += row.execution.ordinary_fee + row.execution.additional_fee;
                totals.1 += row.execution.turnover;
            }
        }
        if output_mask & OUTPUT_ACTIVE_ORDERS != 0 {
            for handle in self.lifecycle_indexes.live_priority_iter() {
                if let Some(order) = self.orders.get(handle) {
                    buffers.active_orders.push(order);
                }
            }
        }
        self.owned_record_mark(bar)?;
        self.last_bar = Some(bar);
        let snapshot = self.post_execution_account_snapshot(bar)?;
        Ok(FullStepResult {
            equity: snapshot.equity,
            positions: if output_mask & OUTPUT_POSITIONS != 0 {
                self.positions.clone()
            } else {
                Vec::new()
            },
            fee: totals.0,
            turnover: totals.1,
            funding,
            initial_margin: snapshot.initial_margin,
            maintenance_margin: snapshot.maintenance_margin,
            liquidated: self.liquidated,
            liquidation_bar: self.liquidation_bar,
            liquidation_reason: self.liquidation_reason,
            fills: if materialize_rows && output_mask & OUTPUT_FILLS != 0 {
                buffers.fills.rows()
            } else {
                Vec::new()
            },
            events: if materialize_rows && output_mask & OUTPUT_EVENTS != 0 {
                buffers.events.rows()
            } else {
                Vec::new()
            },
            active_orders: if materialize_rows && output_mask & OUTPUT_ACTIVE_ORDERS != 0 {
                buffers.active_orders.rows()
            } else {
                Vec::new()
            },
            rejected_count: totals.2,
            canceled_count: totals.3,
            canceled_event_count: counters.canceled_event_count,
            fill_count: counters.fill_count,
            event_count: counters.event_count,
            replace_count: counters.replace_count,
        })
    }
}
