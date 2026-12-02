//! Opt-in FX source authority; never a second valuation or balance engine.
use super::{CarrySessionV1, types::*};
use crate::account::native_currency::*;

impl FxValidityV1 {
    pub(super) fn from_event(event: &CarryEventV1) -> Option<Self> {
        let (asset, invalid_reason) = match event.action {
            CarryActionV1::FxObservation { asset, .. } => (asset, None),
            CarryActionV1::FxInvalidation { asset, reason } => (asset, Some(reason)),
            _ => return None,
        };
        Some(Self {
            asset,
            event_id: event.event_id,
            source_id: event.source_id,
            source_sequence: event.source_sequence,
            economic_at: event.economic_at,
            available_at: event.available_at,
            received_at: event.received_at,
            revision: event.revision,
            invalid_reason,
        })
    }

    pub(super) fn validate_successor(&self, next: &Self) -> FinancialResult<()> {
        if next.source_id != self.source_id
            || next.source_sequence <= self.source_sequence
            || next.revision < self.revision
            || next.economic_at < self.economic_at
            || next.available_at < self.available_at
            || self.invalid_reason.is_some()
                && next.invalid_reason.is_none()
                && next.economic_at <= self.economic_at
        {
            return Err(FinancialErrorV1::InvalidInput(
                "retrograde/conflicting FX witness",
            ));
        }
        Ok(())
    }
}

/// Reuse the existing cross-rate law, including missing-numeraire dependencies.
pub(in crate::account::carry) fn apply_authoritative_fx(
    display: &FinancialValuationFrameV1,
    risk: &mut FinancialValuationFrameV1,
    at: i64,
) -> FinancialResult<()> {
    if risk.reporting_currency.0 as usize >= display.fx_to_reporting.len() {
        return Err(FinancialErrorV1::UnknownCurrency);
    }
    let mut delta = crate::orders::packages_v1::PackageFrameDeltaV1::between(display, display)?;
    delta.fx = display
        .fx_to_reporting
        .iter()
        .copied()
        .enumerate()
        .collect();
    let mut candidate = risk.clone();
    candidate.fx_to_reporting.fill(None);
    delta.apply_risk(display, &mut candidate, at)?;
    *risk = candidate;
    Ok(())
}

/// Native emission order is authoritative even when a received value is None.
/// Source event IDs bind these vintages to the admitted economic witnesses.
pub(in crate::account::carry) fn retain_received_fx(
    rows: &mut Vec<(usize, Option<FinancialPriceV1>)>,
    versions: &mut std::collections::BTreeMap<usize, u64>,
    version: u64,
) {
    rows.retain(|(currency, _)| {
        if versions.get(currency).is_some_and(|old| version < *old) {
            return false;
        }
        versions.insert(*currency, version);
        true
    });
}

pub(in crate::account::carry) fn append_fx_authority_rows(
    state: &CarryStateV1,
    asset: quantbt_domain::ids::CurrencyId,
    frame: &FinancialValuationFrameV1,
    delta: &mut crate::orders::packages_v1::PackageFrameDeltaV1,
) {
    for currency in std::iter::once(asset).chain(
        state
            .share_ratios
            .iter()
            .filter_map(|(share, (underlying, ..))| (*underlying == asset).then_some(*share)),
    ) {
        let index = currency.0 as usize;
        if !delta.fx.iter().any(|(old, _)| *old == index) {
            delta.fx.push((index, frame.fx_to_reporting[index]));
        }
    }
}

impl CarrySessionV1 {
    pub(super) fn process_fx_observation(&mut self, event: &CarryEventV1) -> FinancialResult<()> {
        let next = FxValidityV1::from_event(event)
            .ok_or(FinancialErrorV1::InvalidInput("FX observation action"))?;
        let (asset, invalid_reason) = (next.asset, next.invalid_reason);
        self.spec(asset)?;
        if invalid_reason.is_some() && asset == self.frame.reporting_currency
            || !event.fees.is_empty()
            || event.available_at < event.economic_at
            || event.received_at < event.available_at
        {
            return Err(FinancialErrorV1::InvalidInput(
                "FX observation currency/fees/clocks",
            ));
        }
        if let Some(old) = self.fx_validity.get(&asset) {
            if *old == next {
                // Scheduler deduplicates complete events; direct same-ID mutation
                // must still be checked against its admitted economic identity.
                if self.economic.get(&event.event_id) == Some(event) {
                    return Ok(());
                }
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            old.validate_successor(&next)?;
        } else if self.frame.fx_to_reporting[asset.0 as usize]
            .is_some_and(|old| next.economic_at < old.economic_at)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "FX witness precedes opening valuation",
            ));
        }
        let mut frame = self.frame.clone();
        let mut validity = self.fx_validity.clone();
        validity.insert(asset, next.clone());
        let mut trace = CarryTraceV1 {
            event_id: event.event_id,
            economic_at: event.economic_at,
            available_at: event.available_at,
            account: None,
            currency: Some(asset),
            eligible_count: 0,
            amount_count: 0,
            requested_count: 0,
            disposition: CarryDispositionV1::Observation,
        };
        if invalid_reason.is_some() {
            frame.fx_to_reporting[asset.0 as usize] = None;
            Self::update_shares(&self.state, &mut frame, &validity)?;
        } else {
            self.price_observation_with_validity(
                event,
                &self.state,
                &mut frame,
                &mut trace,
                &validity,
            )?;
        }
        let mut delta = self.package_frame_delta(&frame)?;
        if let Some(delta) = &mut delta {
            // A no-change observation still conveys source authority to a
            // client whose older packets can arrive later or out of order.
            append_fx_authority_rows(&self.state, asset, &frame, delta);
        }
        // Only package feedback can mutate other metadata. Preserve its atomic
        // rollback without cloning lifecycle history on ordinary observations.
        let backup = self
            .order_execution
            .as_ref()
            .filter(|o| !o.packages.is_empty())
            .map(|_| {
                (
                    self.clock.clone(),
                    self.economic.clone(),
                    self.order_execution.clone(),
                )
            });
        let previous_frame = std::mem::replace(&mut self.frame, frame);
        if let Err(error) = self.package_after_carry(event, delta) {
            self.frame = previous_frame;
            if let Some((clock, economic, orders)) = backup {
                self.clock = clock;
                self.economic = economic;
                self.order_execution = orders;
            }
            return Err(error);
        }
        self.fx_validity.insert(asset, next);
        self.report.visited += 1;
        self.report.observations += 1;
        self.report.last_event = Some(event.event_id);
        if self.retention != FinancialRetentionV1::Score {
            self.report.trace.push(trace);
        }
        Ok(())
    }
}
