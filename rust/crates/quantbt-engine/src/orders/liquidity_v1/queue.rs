use super::*;
use std::collections::{BTreeMap, BTreeSet, VecDeque};

mod cursor;
mod qualified;
mod trade;
pub use cursor::{QueueTradeCursorV1, QueueTradeStepPlanV1};
pub use qualified::QualifiedQueueTradeV1;

#[cfg(test)]
mod bounds;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QueueTradePlanV1 {
    pub(super) book_before: LiquidityStateV1,
    pub(super) before: QueueStateV1,
    pub(super) after: QueueStateV1,
    grants: Vec<QueueGrantV1>,
    duplicate: bool,
}

impl QueueTradePlanV1 {
    pub fn base_generation(&self) -> u64 {
        self.before.generation()
    }
    pub fn grants(&self) -> &[QueueGrantV1] {
        &self.grants
    }
    pub fn duplicate(&self) -> bool {
        self.duplicate
    }
}

type PriceKey = (u32, i8, i64);

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
enum Segment {
    External(i64),
    Own {
        id: u64,
        lots: i64,
        priority: u64,
        known_at: i64,
    },
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
struct Source {
    epoch: u64,
    known_at: i64,
    valid: bool,
}

/// Risk-averse displayed estimate, not exchange-observed queue rank. Only exact
/// price, eligible aggressor prints can grant; there is no inferred sweep,
/// probabilistic cancellation allocation or hidden quantity. The session owner
/// applies submit/amend/effective-cancel latency and only rests eligible orders.
#[derive(Clone, Debug, Default, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct QueueStateV1 {
    generation: u64,
    next_priority: u64,
    counters: QueueCountersV1,
    sources: BTreeMap<u32, Source>,
    groups: BTreeMap<PriceKey, VecDeque<Segment>>,
    active: BTreeMap<u64, PriceKey>,
    seen_orders: BTreeSet<u64>,
    prints: BTreeMap<(u32, u64, u64), super::book::TradeFact>,
    resets: BTreeMap<(u32, u64), (i64, Vec<BookLevelV1>)>,
    active_cursor: Option<QueueTradeCursorV1>,
}

impl QueueStateV1 {
    pub fn new() -> Self {
        Self::default()
    }
    pub fn generation(&self) -> u64 {
        self.generation
    }
    pub fn counters(&self) -> QueueCountersV1 {
        self.counters
    }
    pub(crate) fn has_order(&self, order_id: u64) -> bool {
        self.active.contains_key(&order_id)
    }
    pub fn trade_cursor(&self) -> Option<&QueueTradeCursorV1> {
        self.active_cursor.as_ref()
    }

    /// Existing estimated external quantity never shrinks on a quote/cancel.
    /// New external increments go behind older own orders but ahead of this new
    /// order. This preserves own FIFO without moving additions ahead of seniors.
    pub fn rest(&mut self, order: QueueRestV1) -> FinancialResult<()> {
        self.rest_at_back(order, false)
    }

    /// The order owner verified a live revision. Enter with fresh priority
    /// even if an earlier projection used the same order ID or maker lots.
    pub(crate) fn rest_admitted_order(&mut self, order: QueueRestV1) -> FinancialResult<()> {
        self.rest_at_back(order, true)
    }

    fn rest_at_back(&mut self, order: QueueRestV1, admitted: bool) -> FinancialResult<()> {
        if self.active_cursor.is_some() {
            return invalid("finish active print before resting another order");
        }
        let mut next = self.clone();
        let reinsert = admitted && next.seen_orders.contains(&order.order_id);
        if reinsert && let Some(&(symbol, side, _)) = next.active.get(&order.order_id) {
            if (symbol, side) != (order.symbol, order.side) {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            next.remove_order(order.order_id)?;
        }
        next.rest_inner(order, reinsert)?;
        increment(&mut next.generation, 1)?;
        *self = next;
        Ok(())
    }

    fn rest_inner(&mut self, order: QueueRestV1, reinsert: bool) -> FinancialResult<()> {
        check_side(order.side)?;
        check_price(order.price_ticks)?;
        if order.lots <= 0 || order.external_displayed_lots < 0 {
            return invalid("queue requires positive own and nonnegative external lots");
        }
        if self.active.contains_key(&order.order_id)
            || (!reinsert && self.seen_orders.contains(&order.order_id))
        {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        if !reinsert && self.seen_orders.len() >= MAXIMUM_RETAINED_IDENTITIES_V1 {
            return Err(FinancialErrorV1::Capacity);
        }
        let key = (order.symbol, order.side, order.price_ticks);
        if !self.groups.contains_key(&key)
            && self
                .groups
                .keys()
                .filter(|key| key.0 == order.symbol)
                .count()
                >= MAXIMUM_RETAINED_LEVELS_PER_SYMBOL_V1
        {
            return Err(FinancialErrorV1::Capacity);
        }
        self.advance_source(order.symbol, order.epoch, order.known_at)?;
        let group = self.groups.entry(key).or_default();
        let external = group.iter().try_fold(0i64, |sum, segment| match segment {
            Segment::External(lots) => sum.checked_add(*lots).ok_or(FinancialErrorV1::Overflow),
            _ => Ok(sum),
        })?;
        if order.external_displayed_lots > external {
            let addition = order
                .external_displayed_lots
                .checked_sub(external)
                .ok_or(FinancialErrorV1::Overflow)?;
            group.push_back(Segment::External(addition));
        }
        let priority = self.next_priority;
        increment(&mut self.next_priority, 1)?;
        group.push_back(Segment::Own {
            id: order.order_id,
            lots: order.lots,
            priority,
            known_at: order.known_at,
        });
        Self::validate_group(group)?;
        self.active.insert(order.order_id, key);
        self.seen_orders.insert(order.order_id);
        Ok(())
    }

    /// Effective cancellation only. A pending cancel must NOT call this method;
    /// until effectiveness, its quantity remains eligible for late fills.
    pub fn cancel(&mut self, order_id: u64, known_at: i64) -> FinancialResult<bool> {
        let Some(&(symbol, _, _)) = self.active.get(&order_id) else {
            return Ok(false);
        };
        self.check_cursor_clock(known_at)?;
        let mut next = self.clone();
        next.advance_clock(symbol, known_at)?;
        next.remove_order(order_id)?;
        increment(&mut next.generation, 1)?;
        *self = next;
        Ok(true)
    }

    /// Returns whether priority was lost. Same-price reduction keeps priority;
    /// a price change or size increase rejoins after all existing own orders.
    pub fn amend(
        &mut self,
        order_id: u64,
        price_ticks: i64,
        lots: i64,
        external_displayed_lots: i64,
        known_at: i64,
    ) -> FinancialResult<bool> {
        check_price(price_ticks)?;
        self.check_cursor_clock(known_at)?;
        if lots <= 0 || external_displayed_lots < 0 {
            return invalid("invalid queue amendment quantity");
        }
        let &(symbol, side, old_price) = self
            .active
            .get(&order_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown queue order"))?;
        let mut next = self.clone();
        next.advance_clock(symbol, known_at)?;
        let epoch = next
            .sources
            .get(&symbol)
            .ok_or(FinancialErrorV1::StalePreview)?
            .epoch;
        let group = next
            .groups
            .get_mut(&(symbol, side, old_price))
            .ok_or(FinancialErrorV1::StalePreview)?;
        let segment = group
            .iter_mut()
            .find(|entry| matches!(entry, Segment::Own { id, .. } if *id == order_id))
            .ok_or(FinancialErrorV1::StalePreview)?;
        let priority_lost = match segment {
            Segment::Own { lots: old_lots, .. }
                if old_price == price_ticks && lots <= *old_lots =>
            {
                *old_lots = lots;
                false
            }
            _ => true,
        };
        if priority_lost {
            if next.active_cursor.is_some() {
                return invalid("finish active print before losing queue priority");
            }
            next.remove_order(order_id)?;
            next.rest_inner(
                QueueRestV1 {
                    order_id,
                    symbol,
                    epoch,
                    side,
                    price_ticks,
                    lots,
                    external_displayed_lots,
                    known_at,
                },
                true,
            )?;
        }
        increment(&mut next.generation, 1)?;
        *self = next;
        Ok(priority_lost)
    }

    /// An unattributed cancellation is deliberately not an ahead-reduction API.
    /// Invalidate on the same source gap as the book; orders remain working.
    pub fn invalidate(&mut self, symbol: u32, known_at: i64) -> FinancialResult<()> {
        let mut next = self.clone();
        if let Some(source) = next.sources.get_mut(&symbol) {
            if known_at < source.known_at {
                return invalid("retrograde queue invalidation");
            }
            if source.valid {
                source.valid = false;
                source.known_at = known_at;
                increment(&mut next.counters.gaps, 1)?;
                increment(&mut next.generation, 1)?;
            }
        }
        if next
            .active_cursor
            .as_ref()
            .is_some_and(|cursor| cursor.symbol() == symbol)
        {
            next.close_active_cursor()?;
        }
        *self = next;
        Ok(())
    }

    /// Explicit new-epoch estimation reset preserves own FIFO/remaining lots.
    /// Caller must supply a declared displayed estimate for EVERY working price;
    /// unknown/truncated prices cannot silently become zero ahead. Exact reset
    /// retries remain no-ops even after subsequent fills.
    pub fn reset_symbol(
        &mut self,
        symbol: u32,
        epoch: u64,
        levels: &[BookLevelV1],
        known_at: i64,
    ) -> FinancialResult<()> {
        if let Some(previous) = self.resets.get(&(symbol, epoch)) {
            return if previous.0 == known_at && previous.1.as_slice() == levels {
                Ok(())
            } else {
                Err(FinancialErrorV1::DuplicateConflict)
            };
        }
        if self.active_cursor.is_some() {
            return invalid("invalidate or finish active print before queue reset");
        }
        if self.resets.len() >= MAXIMUM_RETAINED_IDENTITIES_V1
            || levels.len() > MAXIMUM_RETAINED_LEVELS_PER_SYMBOL_V1
            || (!self.sources.contains_key(&symbol) && self.sources.len() >= MAXIMUM_SYMBOLS_V1)
        {
            return Err(FinancialErrorV1::Capacity);
        }
        if self
            .sources
            .get(&symbol)
            .is_some_and(|source| epoch <= source.epoch || known_at < source.known_at)
        {
            return invalid("queue reset requires later epoch and nonretrograde time");
        }
        let mut displayed = BTreeMap::new();
        for level in levels {
            check_side(level.side)?;
            check_price(level.price_ticks)?;
            if level.lots < 0
                || displayed
                    .insert((level.side, level.price_ticks), level.lots)
                    .is_some()
            {
                return invalid("invalid queue reset displayed estimate");
            }
        }
        let mut next = self.clone();
        for (&(s, side, price), group) in &mut next.groups {
            if s != symbol {
                continue;
            }
            let ahead = *displayed
                .get(&(side, price))
                .ok_or(FinancialErrorV1::InvalidInput(
                    "queue reset missing working price",
                ))?;
            group.retain(|segment| matches!(segment, Segment::Own { .. }));
            if ahead > 0 {
                group.push_front(Segment::External(ahead));
            }
            Self::validate_group(group)?;
        }
        next.sources.insert(
            symbol,
            Source {
                epoch,
                known_at,
                valid: true,
            },
        );
        next.resets
            .insert((symbol, epoch), (known_at, levels.to_vec()));
        increment(&mut next.counters.resets, 1)?;
        increment(&mut next.generation, 1)?;
        *self = next;
        Ok(())
    }

    pub fn orders(&self) -> FinancialResult<Vec<QueueOrderViewV1>> {
        let mut output = Vec::new();
        for (&(symbol, side, price), group) in &self.groups {
            let source = self
                .sources
                .get(&symbol)
                .ok_or(FinancialErrorV1::StalePreview)?;
            let mut external = 0i64;
            let mut own = 0i64;
            for segment in group {
                match segment {
                    Segment::External(lots) => {
                        external = external
                            .checked_add(*lots)
                            .ok_or(FinancialErrorV1::Overflow)?
                    }
                    Segment::Own {
                        id,
                        lots,
                        priority,
                        known_at,
                    } => {
                        output.push(QueueOrderViewV1 {
                            order_id: *id,
                            symbol,
                            epoch: source.epoch,
                            side,
                            price_ticks: price,
                            remaining_lots: *lots,
                            external_ahead_lots: external,
                            own_ahead_lots: own,
                            priority: *priority,
                            valid: source.valid,
                            known_at: *known_at,
                        });
                        own = own.checked_add(*lots).ok_or(FinancialErrorV1::Overflow)?;
                    }
                }
            }
        }
        output.sort_by_key(|order| order.priority);
        Ok(output)
    }

    fn advance_source(&mut self, symbol: u32, epoch: u64, known_at: i64) -> FinancialResult<()> {
        if let Some(source) = self.sources.get(&symbol) {
            if source.epoch != epoch || !source.valid {
                return invalid("queue needs explicit epoch reset");
            }
        } else {
            if self.sources.len() >= MAXIMUM_SYMBOLS_V1 {
                return Err(FinancialErrorV1::Capacity);
            }
            self.sources.insert(
                symbol,
                Source {
                    epoch,
                    known_at,
                    valid: true,
                },
            );
        }
        self.advance_clock(symbol, known_at)
    }

    fn advance_clock(&mut self, symbol: u32, known_at: i64) -> FinancialResult<()> {
        let source = self
            .sources
            .get_mut(&symbol)
            .ok_or(FinancialErrorV1::StalePreview)?;
        if known_at < source.known_at {
            return invalid("retrograde queue clock");
        }
        source.known_at = known_at;
        Ok(())
    }

    fn remove_order(&mut self, id: u64) -> FinancialResult<()> {
        let key = self
            .active
            .remove(&id)
            .ok_or(FinancialErrorV1::StalePreview)?;
        let group = self
            .groups
            .get_mut(&key)
            .ok_or(FinancialErrorV1::StalePreview)?;
        group.retain(|segment| !matches!(segment, Segment::Own { id: own, .. } if *own == id));
        if !group
            .iter()
            .any(|segment| matches!(segment, Segment::Own { .. }))
        {
            self.groups.remove(&key);
        }
        Ok(())
    }

    fn validate_group(group: &VecDeque<Segment>) -> FinancialResult<()> {
        let mut external = 0i64;
        let mut own = 0i64;
        for segment in group {
            match segment {
                Segment::External(lots) => {
                    external = external
                        .checked_add(*lots)
                        .ok_or(FinancialErrorV1::Overflow)?
                }
                Segment::Own { lots, .. } => {
                    own = own.checked_add(*lots).ok_or(FinancialErrorV1::Overflow)?
                }
            }
        }
        Ok(())
    }

    fn check_cursor_clock(&self, known_at: i64) -> FinancialResult<()> {
        if self
            .active_cursor
            .as_ref()
            .is_some_and(|cursor| cursor.known_at() != known_at)
        {
            return invalid("finish active print before advancing queue command clock");
        }
        Ok(())
    }
}
