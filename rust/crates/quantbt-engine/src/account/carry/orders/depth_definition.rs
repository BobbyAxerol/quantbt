//! Bind executable depth to the venue price constraints in force at dispatch.

use crate::{
    account::{carry::*, native_currency::*},
    orders::{
        algorithms_v1::{AlgorithmLocusV1, KnownRules},
        execution_v1::*,
        liquidity_v1::*,
    },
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

// Source timestamps bind displayed size to the active tick and bands.
// Trade-only reports have their own queue qualification and cannot
// create a level. Alias changes leave the price regime intact.
fn publishes_depth(row: &LiquidityBookEventV1) -> bool {
    matches!(
        row.kind,
        LiquidityEventKindV1::Snapshot { .. }
            | LiquidityEventKindV1::Absolute
            | LiquidityEventKindV1::Delta
    )
}

impl OrderExecutionStateV1 {
    /// The latest instrument definition known to this actor, once one changed.
    /// A Client knows a definition when it has received the event, and not
    /// before the exchange applied it. A definition that repeats the rules of
    /// the one before it is not a change.
    pub(super) fn known_rules(
        &self,
        symbol: u32,
        locus: AlgorithmLocusV1,
        at: i64,
        events: &BTreeMap<u64, CarryEventV1>,
    ) -> Option<KnownRules<'_>> {
        if self.definition_history.len() == self.bindings.len() {
            return None;
        }
        let applied = self.bindings.get(&symbol)?.definition_revision;
        let revision = match locus {
            AlgorithmLocusV1::Native => applied,
            AlgorithmLocusV1::Client => events
                .values()
                .filter(|event| event.available_at.max(event.received_at) <= at)
                .filter_map(|event| match &event.action {
                    CarryActionV1::Order(OrderActionV1::Definition { definition, .. })
                        if definition.binding.symbol == symbol =>
                    {
                        Some(definition.binding.definition_revision)
                    }
                    _ => None,
                })
                .filter(|revision| *revision <= applied)
                .max()
                .unwrap_or(0),
        };
        let mut known = self.definition_history.iter().rev().filter(|(def, _)| {
            def.binding.symbol == symbol && def.binding.definition_revision <= revision
        });
        let since = known.next().map_or(revision, |(latest, tick)| {
            known
                .take_while(|(older, old_tick)| {
                    old_tick == tick
                        && latest.binding
                            == OrderInstrumentBindingV1 {
                                definition_revision: latest.binding.definition_revision,
                                ..older.binding.clone()
                            }
                })
                .last()
                .map_or(latest.binding.definition_revision, |(oldest, _)| {
                    oldest.binding.definition_revision
                })
        });
        Some(KnownRules {
            revision: since,
            judged_by: &self.report_definitions,
        })
    }

    pub(super) fn depth_predates_rules(&self, row: &LiquidityBookEventV1, observed: i64) -> bool {
        if !publishes_depth(row)
            || self.definition_history.len() == self.bindings.len()
            || observed >= self.definitions[&row.symbol].stamp.effective_at
        {
            return false;
        }
        // The latest revision can be an alias. Only walk history for a
        // delayed update and stop once the source belongs to this regime.
        let mut revisions = self
            .definition_history
            .iter()
            .rev()
            .filter(|(def, _)| def.binding.symbol == row.symbol);
        let Some((current, tick)) = revisions.next() else {
            return false;
        };
        let active = DepthPriceRules::new(&current.binding, *tick);
        for (older, old_tick) in revisions {
            if DepthPriceRules::new(&older.binding, *old_tick) != active {
                return true;
            }
            if observed >= older.stamp.effective_at {
                return false;
            }
        }
        false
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
        let mut effective = BTreeMap::new();
        let mut seen_depth = BTreeSet::new();
        for (_, event) in dispatched {
            match &event.action {
                CarryActionV1::Order(OrderActionV1::Definition { definition, .. }) => {
                    let symbol = definition.binding.symbol;
                    if changes.contains(&(symbol, definition.stamp.revision)) {
                        effective.insert(symbol, definition.stamp.effective_at);
                        if epochs.contains_key(&symbol) {
                            awaiting_reset.insert(symbol);
                        }
                    }
                }
                CarryActionV1::Order(OrderActionV1::Liquidity(row)) => {
                    // Exact retries do not publish depth or renew authority.
                    if publishes_depth(row)
                        && !seen_depth.insert((row.symbol, row.epoch, row.sequence))
                    {
                        continue;
                    }
                    let epoch = epochs.entry(row.symbol).or_insert(row.epoch);
                    if matches!(row.kind, LiquidityEventKindV1::Snapshot { reset: true })
                        && row.previous_sequence.is_none()
                        && row.epoch > *epoch
                    {
                        *epoch = row.epoch;
                        awaiting_reset.remove(&row.symbol);
                    }
                    if publishes_depth(row)
                        && effective
                            .get(&row.symbol)
                            .is_some_and(|&at| event.economic_at < at)
                    {
                        awaiting_reset.insert(row.symbol);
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
