//! Bind executable depth to the venue price constraints in force at dispatch.

use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::*},
};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) struct DepthPriceRules {
    tick_multiple: i64,
    lower: Option<i64>,
    upper: Option<i64>,
}

impl DepthPriceRules {
    pub(super) fn new(binding: &OrderInstrumentBindingV1, tick_multiple: i64) -> Self {
        Self {
            tick_multiple,
            lower: binding.lower_price_ticks,
            upper: binding.upper_price_ticks,
        }
    }

    fn permits(self, price: i64) -> bool {
        price > 0
            && price % self.tick_multiple == 0
            && self.lower.is_none_or(|lower| price >= lower)
            && self.upper.is_none_or(|upper| price <= upper)
    }

    pub(super) fn validate_source(self, row: &LiquidityBookEventV1) -> FinancialResult<()> {
        let event_price_invalid = match row.kind {
            LiquidityEventKindV1::Trade { price_ticks, .. }
            | LiquidityEventKindV1::Bar { price_ticks, .. } => !self.permits(price_ticks),
            LiquidityEventKindV1::ModeledBarPathV1 {
                open_ticks,
                high_ticks,
                low_ticks,
                close_ticks,
                ..
            } => [open_ticks, high_ticks, low_ticks, close_ticks]
                .into_iter()
                .any(|price| !self.permits(price)),
            _ => false,
        };
        if event_price_invalid
            || row
                .levels
                .iter()
                .any(|level| !self.permits(level.price_ticks))
        {
            return Err(FinancialErrorV1::InvalidInput(
                "depth source violates active price rules",
            ));
        }
        Ok(())
    }
}

impl CarrySessionV1 {
    pub(in crate::account::carry) fn validate_depth_definition_checkpoint(
        &self,
    ) -> FinancialResult<()> {
        let Some(owner) = &self.order_execution else {
            return Ok(());
        };
        let Some(book) = &owner.liquidity else {
            return Ok(());
        };
        for level in book
            .snapshots()
            .into_iter()
            .filter(|level| level.valid && level.displayed_lots > 0)
        {
            let invalid =
                || FinancialErrorV1::InvalidInput("depth checkpoint violates active price rules");
            let binding = owner.bindings.get(&level.symbol).ok_or_else(invalid)?;
            let tick = owner
                .price_tick_multiples
                .get(&level.symbol)
                .copied()
                .filter(|tick| *tick > 0)
                .ok_or_else(invalid)?;
            if !DepthPriceRules::new(binding, tick).permits(level.price_ticks) {
                return Err(invalid());
            }
        }
        let mut last = BTreeMap::new();
        let changes: BTreeSet<_> = owner
            .definition_history
            .iter()
            .filter_map(|(definition, tick)| {
                let symbol = definition.binding.symbol;
                let rules = DepthPriceRules::new(&definition.binding, *tick);
                last.insert(symbol, rules)
                    .filter(|old| *old != rules)
                    .map(|_| (symbol, definition.stamp.revision))
            })
            .collect();
        if changes.is_empty() {
            return Ok(());
        }

        // Compare actual dispatched reset and fill causes. Pending observations
        // and numeric event IDs cannot establish an executable new epoch.
        let mut fills = BTreeMap::<_, BTreeSet<_>>::new();
        for entry in owner
            .reports
            .values()
            .filter(|entry| entry.report.kind == OrderReportKindV1::Filled)
        {
            if self.economic.get(&entry.cause).is_some_and(|event| {
                matches!(
                    event.action,
                    CarryActionV1::Order(
                        OrderActionV1::LiquidityMatch { .. } | OrderActionV1::LiquidityPrint { .. }
                    )
                )
            }) && let Some(symbol) = entry.report.symbol
            {
                fills.entry(entry.cause).or_default().insert(symbol);
            }
        }
        let mut dispatched: Vec<_> = self
            .clock
            .dispatched_events_v2()
            .filter_map(|(ordinal, clock)| {
                self.economic.get(&clock.id.0).map(|event| (ordinal, event))
            })
            .filter(|(_, event)| {
                matches!(
                    event.action,
                    CarryActionV1::Order(
                        OrderActionV1::Liquidity(_) | OrderActionV1::Definition { .. }
                    )
                ) || fills.contains_key(&event.event_id)
            })
            .collect();
        dispatched.sort_unstable_by_key(|(ordinal, _)| *ordinal);
        let mut epochs = BTreeMap::new();
        let mut awaiting_reset = BTreeSet::new();
        for (_, event) in dispatched {
            match &event.action {
                CarryActionV1::Order(OrderActionV1::Definition { definition, .. }) => {
                    let symbol = definition.binding.symbol;
                    if epochs.contains_key(&symbol)
                        && changes.contains(&(symbol, definition.stamp.revision))
                    {
                        awaiting_reset.insert(symbol);
                    }
                }
                CarryActionV1::Order(OrderActionV1::Liquidity(row)) => {
                    let epoch = epochs.entry(row.symbol).or_insert(row.epoch);
                    if matches!(row.kind, LiquidityEventKindV1::Snapshot { reset: true })
                        && row.previous_sequence.is_none()
                        && row.epoch > *epoch
                    {
                        *epoch = row.epoch;
                        awaiting_reset.remove(&row.symbol);
                    }
                }
                _ => {
                    if fills
                        .get(&event.event_id)
                        .is_some_and(|symbols| !symbols.is_disjoint(&awaiting_reset))
                    {
                        return Err(FinancialErrorV1::InvalidInput(
                            "depth checkpoint filled before definition epoch reset",
                        ));
                    }
                }
            }
        }
        if awaiting_reset
            .iter()
            .any(|&symbol| book.symbol_view(symbol).is_some_and(|view| view.valid))
        {
            return Err(FinancialErrorV1::InvalidInput(
                "depth checkpoint has no definition epoch reset",
            ));
        }
        Ok(())
    }
}
