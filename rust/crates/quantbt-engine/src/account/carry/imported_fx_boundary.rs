//! FX provenance from an executed, sealed V6 predecessor.
use super::{CarryActionV1, CarryEventV1, CarrySessionV1, FxValidityV1};
use crate::account::native_currency::{FinancialErrorV1, FinancialPriceV1, FinancialResult};
use quantbt_domain::ids::CurrencyId;
use std::collections::BTreeMap;

#[derive(Debug)]
pub struct ImportedFxBoundaryV1 {
    seeds: BTreeMap<CurrencyId, FxValidityV1>,
}

impl ImportedFxBoundaryV1 {
    pub fn new(rows: Vec<FxValidityV1>) -> FinancialResult<Self> {
        if rows.is_empty() {
            return Err(FinancialErrorV1::InvalidInput(
                "imported FX authority lacks committed observations",
            ));
        }
        let mut seeds = BTreeMap::new();
        for row in rows {
            if row.source_id == 0
                || row.economic_at > row.available_at
                || row.available_at > row.received_at
                || seeds.insert(row.asset, row).is_some()
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "imported FX source boundary",
                ));
            }
        }
        Ok(Self { seeds })
    }

    pub(super) fn activate(&self, session: &mut CarrySessionV1) -> FinancialResult<()> {
        let frame = &session.frame;
        for (asset, row) in &self.seeds {
            let price = frame
                .fx_to_reporting
                .get(usize::from(asset.0))
                .ok_or(FinancialErrorV1::UnknownCurrency)?;
            let matches = match (price, row.invalid_reason) {
                (None, Some(_)) => *asset != frame.reporting_currency,
                (Some(price), None) => {
                    price.economic_at == row.economic_at
                        && price.available_at == row.available_at
                        && price.revision == u64::from(row.revision)
                }
                _ => false,
            };
            if !matches || row.available_at > frame.as_of {
                return Err(FinancialErrorV1::InvalidInput(
                    "imported FX source differs from opening valuation",
                ));
            }
        }
        session.fx_invalidation_enabled = true;
        session.fx_validity.clone_from(&self.seeds);
        Ok(())
    }

    /// Observation events share the Exchange phase. A currency's successive
    /// events must have one source and follow its strictly ordered sequence.
    pub fn validate_inputs<'a>(
        &self,
        events: impl Iterator<Item = &'a CarryEventV1>,
    ) -> FinancialResult<()> {
        let mut observations = BTreeMap::new();
        for event in events {
            if let Some(row) = FxValidityV1::from_event(event) {
                if observations
                    .insert(row.event_id, (event, row))
                    .is_some_and(|(prior, _)| prior != event)
                {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
            }
        }
        let mut observations: Vec<_> = observations.into_values().collect();
        observations.sort_unstable_by_key(|(event, row)| {
            (
                row.available_at,
                event.microstep,
                row.source_id,
                row.source_sequence,
                row.event_id,
            )
        });
        let mut seen = self.seeds.clone();
        for (_, row) in observations {
            if let Some(previous) = seen.get(&row.asset) {
                previous.validate_successor(&row)?;
            }
            seen.insert(row.asset, row);
        }
        Ok(())
    }

    pub(super) fn validate_restored(
        &self,
        root: &CarrySessionV1,
        source: &CarrySessionV1,
    ) -> FinancialResult<()> {
        self.validate_inputs(source.economic.values())?;
        let mut observed: Vec<_> = source
            .clock
            .dispatched_events_v2()
            .filter_map(|(ordinal, clock)| {
                let event = source.economic.get(&clock.id.0)?;
                Some((ordinal, event, FxValidityV1::from_event(event)?))
            })
            .collect();
        observed.sort_unstable_by_key(|(ordinal, _, _)| *ordinal);
        let mut validity = self.seeds.clone();
        let mut prices = root.frame.fx_to_reporting.clone();
        for (_, event, row) in observed {
            if let Some(previous) = validity.get(&row.asset) {
                previous.validate_successor(&row)?;
            }
            let price = prices
                .get_mut(usize::from(row.asset.0))
                .ok_or(FinancialErrorV1::UnknownCurrency)?;
            *price = match event.action {
                CarryActionV1::FxObservation {
                    value,
                    maximum_age_ns,
                    ..
                } => Some(FinancialPriceV1 {
                    value,
                    maximum_age_ns,
                    economic_at: row.economic_at,
                    available_at: row.available_at,
                    revision: u64::from(row.revision),
                }),
                _ => None,
            };
            validity.insert(row.asset, row);
        }
        if source.fx_validity != validity || source.frame.fx_to_reporting != prices {
            return Err(FinancialErrorV1::InvalidInput(
                "imported FX checkpoint differs from committed observations",
            ));
        }
        Ok(())
    }
}
