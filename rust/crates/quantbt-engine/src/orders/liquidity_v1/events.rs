use super::book::{Bar, BarFact, Level, SymbolBook, TradeFact};
use super::*;
use std::collections::BTreeSet;
use std::sync::Arc;

impl LiquidityBookEventV1 {
    pub(super) fn starts_epoch(&self, previous: Option<(u64, i64)>, at: i64) -> bool {
        matches!(self.kind, LiquidityEventKindV1::Snapshot { reset: true })
            && self.previous_sequence.is_none()
            && previous.is_none_or(|(epoch, known)| self.epoch > epoch && at >= known)
    }
}

impl LiquidityStateV1 {
    /// Price-rule activation invalidates matching without erasing source facts.
    pub(crate) fn invalidate_symbol_at(&mut self, symbol: u32, at: i64) -> FinancialResult<()> {
        let Some(book) = self.symbols.get_mut(&symbol) else {
            return Ok(());
        };
        if at < book.known_at {
            return invalid("liquidity query precedes current source frontier");
        }
        if book.valid {
            let gaps = self
                .counters
                .gaps
                .checked_add(1)
                .ok_or(FinancialErrorV1::Overflow)?;
            increment(&mut self.generation, 1)?;
            self.counters.gaps = gaps;
        }
        book.valid = false;
        book.known_at = at;
        book.invalidated_at = Some(at);
        Ok(())
    }

    /// Arithmetic/shape errors are atomic. Identity conflicts deliberately
    /// invalidate matching AND return DuplicateConflict; a caller must not
    /// catch that error and continue using the formerly valid book.
    /// Exact retries never advance clocks or renew freshness.
    pub fn apply(
        &mut self,
        event: &LiquidityBookEventV1,
        known_at: i64,
    ) -> FinancialResult<LiquidityApplyV1> {
        self.apply_observed(event, known_at, known_at)
    }

    /// Source time ages each price. Availability still controls when the
    /// source chain can advance and the book can be queried or matched.
    pub(crate) fn apply_observed(
        &mut self,
        event: &LiquidityBookEventV1,
        observed_at: i64,
        available_at: i64,
    ) -> FinancialResult<LiquidityApplyV1> {
        if observed_at > available_at {
            return invalid("liquidity available before its observation");
        }
        self.apply_event(event, available_at, |next, row, at| {
            next.apply_new(row, at, observed_at)
        })
    }

    pub(crate) fn receive(
        &mut self,
        event: &LiquidityBookEventV1,
        observed_at: i64,
        available_at: i64,
        source_dispatch: usize,
    ) -> FinancialResult<()> {
        // A superseded receipt must not invalidate the client's reset.
        // An actual source regression AFTER that reset is still a gap,
        // even when the exchange timestamps tie.
        let current = self.symbols.get(&event.symbol);
        if current.is_some_and(|book| {
            event.epoch < book.epoch
                && book
                    .reset_dispatch
                    .is_some_and(|reset| source_dispatch < reset)
        }) {
            return Ok(());
        }
        let epoch = current.map(|book| book.epoch);
        if !matches!(event.kind, LiquidityEventKindV1::MarketHalt) {
            let result = self.apply_observed(event, observed_at, available_at)?;
            if result == LiquidityApplyV1::Applied
                && matches!(event.kind, LiquidityEventKindV1::Snapshot { reset: true })
            {
                self.symbols
                    .get_mut(&event.symbol)
                    .expect("applied reset")
                    .reset_dispatch = Some(source_dispatch);
            }
            return Ok(());
        }
        self.apply_event(event, available_at, |next, event, available_at| {
            if epoch.is_some_and(|epoch| event.epoch > epoch) {
                next.symbols.remove(&event.symbol);
            }
            next.record_halt(event, available_at)
        })
        .map(|_| ())
    }

    fn apply_event(
        &mut self,
        event: &LiquidityBookEventV1,
        known_at: i64,
        apply_new: impl FnOnce(
            &mut Self,
            &LiquidityBookEventV1,
            i64,
        ) -> FinancialResult<LiquidityApplyV1>,
    ) -> FinancialResult<LiquidityApplyV1> {
        let key = (event.symbol, event.epoch, event.sequence);
        if let Some(previous) = self.identities.get(&key) {
            if previous.as_ref() == event {
                if let LiquidityEventKindV1::ModeledBarPathV1 { open_at, .. } = event.kind
                    && self
                        .bars
                        .get(&(event.symbol, event.epoch, open_at))
                        .is_some_and(|bar| bar.close_at != known_at)
                {
                    return self.conflict(event.symbol, known_at);
                }
                return Ok(LiquidityApplyV1::Duplicate);
            }
            return self.conflict(event.symbol, known_at);
        }
        self.check_retained_capacity(event)?;
        self.validate_event(event, known_at)?;
        if let LiquidityEventKindV1::ModeledBarPathV1 { open_at, .. } = event.kind
            && let Some(bar) = self.bars.get(&(event.symbol, event.epoch, open_at))
        {
            // The compact bar index keeps the clock/capacity identity. Exact
            // OHLC and path are already retained in the source events.
            let exact = bar.close_at == known_at
                && self
                    .identities
                    .range((event.symbol, event.epoch, 0)..=(event.symbol, event.epoch, u64::MAX))
                    .any(|(_, previous)| previous.kind == event.kind);
            if !exact {
                return self.conflict(event.symbol, known_at);
            }
            if self.symbols.get(&event.symbol).is_some_and(|book| {
                known_at < book.known_at
                    || event.epoch < book.epoch
                    || event.sequence <= book.sequence
            }) {
                // An exact replay of an older minute has no frontier effect.
                return Ok(LiquidityApplyV1::Duplicate);
            }
        }
        let mut next = self.clone();
        let result = match apply_new(&mut next, event, known_at) {
            Err(FinancialErrorV1::DuplicateConflict) => {
                return self.conflict(event.symbol, known_at);
            }
            other => other?,
        };
        increment(&mut next.generation, 1)?;
        increment(&mut next.counters.events, 1)?;
        next.identities.insert(key, Arc::new(event.clone()));
        *self = next;
        Ok(result)
    }

    fn check_retained_capacity(&self, event: &LiquidityBookEventV1) -> FinancialResult<()> {
        if self.identities.len() >= MAXIMUM_RETAINED_IDENTITIES_V1
            || (!self.symbols.contains_key(&event.symbol)
                && self.symbols.len() >= MAXIMUM_SYMBOLS_V1)
            || event.levels.len() > MAXIMUM_RETAINED_LEVELS_PER_SYMBOL_V1
        {
            return Err(FinancialErrorV1::Capacity);
        }
        match &event.kind {
            LiquidityEventKindV1::Trade { trade_id, .. } => {
                if !self
                    .trades
                    .contains_key(&(event.symbol, event.epoch, *trade_id))
                    && self.trades.len() >= MAXIMUM_RETAINED_IDENTITIES_V1
                {
                    return Err(FinancialErrorV1::Capacity);
                }
            }
            LiquidityEventKindV1::Bar { open_at, .. }
            | LiquidityEventKindV1::ModeledBarPathV1 { open_at, .. }
                if !self
                    .bars
                    .contains_key(&(event.symbol, event.epoch, *open_at))
                    && self.bars.len() >= MAXIMUM_RETAINED_IDENTITIES_V1 =>
            {
                return Err(FinancialErrorV1::Capacity);
            }
            _ => {}
        }
        let Some(book) = self.symbols.get(&event.symbol) else {
            return Ok(());
        };
        if matches!(event.kind, LiquidityEventKindV1::Snapshot { reset: true })
            && event.epoch > book.epoch
        {
            return Ok(());
        }
        let mut additions = BTreeSet::new();
        for level in &event.levels {
            let key = (level.side, level.price_ticks);
            if !book.levels.contains_key(&key) {
                additions.insert(key);
            }
        }
        if book
            .levels
            .len()
            .checked_add(additions.len())
            .ok_or(FinancialErrorV1::Overflow)?
            > MAXIMUM_RETAINED_LEVELS_PER_SYMBOL_V1
        {
            return Err(FinancialErrorV1::Capacity);
        }
        Ok(())
    }

    fn conflict<T>(&mut self, symbol: u32, known_at: i64) -> FinancialResult<T> {
        let mut next = self.clone();
        if let Some(book) = next.symbols.get_mut(&symbol)
            && book.valid
        {
            book.valid = false;
            book.invalidated_at = Some(known_at.max(book.known_at));
            increment(&mut next.counters.gaps, 1)?;
            increment(&mut next.generation, 1)?;
        }
        *self = next;
        Err(FinancialErrorV1::DuplicateConflict)
    }

    fn validate_event(&self, event: &LiquidityBookEventV1, known_at: i64) -> FinancialResult<()> {
        let bar_model = self.spec.fidelity.is_bar_model();
        match &event.kind {
            LiquidityEventKindV1::Snapshot { reset } => {
                if bar_model && (!*reset || !event.levels.is_empty()) {
                    return invalid("bar resynchronization requires empty explicit reset snapshot");
                }
            }
            LiquidityEventKindV1::Absolute | LiquidityEventKindV1::Delta if bar_model => {
                return invalid("book updates are not bar-conditional events");
            }
            LiquidityEventKindV1::MarketHalt
                if self.spec.fidelity != LiquidityFidelityV1::Synthetic =>
            {
                return invalid("market halt requires declared synthetic depth");
            }
            LiquidityEventKindV1::Trade {
                aggressor_side,
                price_ticks,
                lots,
                ..
            } => {
                if bar_model {
                    return invalid("bar model has no observed queue prints");
                }
                check_side(*aggressor_side)?;
                check_price(*price_ticks)?;
                if *lots <= 0 {
                    return invalid("trade lots must be positive");
                }
            }
            LiquidityEventKindV1::Bar {
                price_ticks,
                volume_lots,
                open_at,
            } => {
                if self.spec.fidelity != LiquidityFidelityV1::BarConditional {
                    return invalid("bar event requires BarConditional fidelity");
                }
                check_price(*price_ticks)?;
                if *volume_lots < 0 || *open_at >= known_at {
                    return invalid(
                        "bar requires nonnegative volume and close strictly after open",
                    );
                }
            }
            LiquidityEventKindV1::ModeledBarPathV1 {
                open_ticks,
                high_ticks,
                low_ticks,
                close_ticks,
                volume_lots,
                open_at,
                ..
            } => {
                if !self.spec.fidelity.is_modeled_path() {
                    return invalid("modeled bar path requires its declared fidelity");
                }
                if *low_ticks <= 0
                    || *low_ticks > (*open_ticks).min(*close_ticks)
                    || *high_ticks < (*open_ticks).max(*close_ticks)
                    || *volume_lots < 0
                    || *open_at >= known_at
                {
                    return invalid("modeled bar path OHLC/volume/clock envelope");
                }
            }
            _ => {}
        }
        if matches!(
            event.kind,
            LiquidityEventKindV1::Trade { .. }
                | LiquidityEventKindV1::Gap
                | LiquidityEventKindV1::MarketHalt
                | LiquidityEventKindV1::Bar { .. }
                | LiquidityEventKindV1::ModeledBarPathV1 { .. }
        ) && !event.levels.is_empty()
        {
            return invalid("non-depth event must not carry depth updates");
        }
        let mut unique = BTreeSet::new();
        for level in &event.levels {
            check_side(level.side)?;
            check_price(level.price_ticks)?;
            if !matches!(event.kind, LiquidityEventKindV1::Delta) && level.lots < 0 {
                return invalid("negative absolute displayed lots");
            }
            if !unique.insert((level.side, level.price_ticks))
                && matches!(event.kind, LiquidityEventKindV1::Snapshot { .. })
            {
                return invalid("duplicate price/side within liquidity event");
            }
        }
        Ok(())
    }

    fn apply_new(
        &mut self,
        event: &LiquidityBookEventV1,
        known_at: i64,
        observed_at: i64,
    ) -> FinancialResult<LiquidityApplyV1> {
        increment(
            &mut self.counters.levels_visited,
            u64::try_from(event.levels.len()).map_err(|_| FinancialErrorV1::Overflow)?,
        )?;
        let previous = self.symbols.get(&event.symbol).cloned();
        if matches!(event.kind, LiquidityEventKindV1::MarketHalt) {
            if previous.as_ref().is_some_and(|book| {
                known_at < book.known_at
                    || event.epoch != book.epoch
                    || event.sequence <= book.sequence
                    || event
                        .previous_sequence
                        .is_some_and(|sequence| sequence != book.sequence)
            }) || (previous.is_none() && event.previous_sequence.is_some())
            {
                return invalid("market halt source frontier");
            }
            return self.record_halt(event, known_at);
        }
        let reset = matches!(event.kind, LiquidityEventKindV1::Snapshot { reset: true });
        let explicit_new_epoch = event.starts_epoch(
            previous.as_ref().map(|book| (book.epoch, book.known_at)),
            known_at,
        );
        let eligible = if let Some(book) = &previous {
            known_at >= book.known_at
                && (explicit_new_epoch
                    || (book.valid
                        && !reset
                        && event.epoch == book.epoch
                        && event.sequence > book.sequence
                        && event
                            .previous_sequence
                            .is_none_or(|sequence| sequence == book.sequence)))
        } else {
            event.previous_sequence.is_none()
                && matches!(
                    event.kind,
                    LiquidityEventKindV1::Snapshot { .. }
                        | LiquidityEventKindV1::Bar { .. }
                        | LiquidityEventKindV1::ModeledBarPathV1 { .. }
                )
        };
        if !eligible || matches!(event.kind, LiquidityEventKindV1::Gap) {
            self.record_gap(event, known_at)?;
            return Ok(LiquidityApplyV1::Gap);
        }
        let mut book = if explicit_new_epoch {
            SymbolBook::empty(event, known_at)
        } else {
            previous
                .clone()
                .unwrap_or_else(|| SymbolBook::empty(event, known_at))
        };
        let mut result = LiquidityApplyV1::Applied;
        match &event.kind {
            LiquidityEventKindV1::Snapshot { .. } => {
                let old = book.levels.clone();
                increment(
                    &mut self.counters.levels_visited,
                    u64::try_from(book.levels.len()).map_err(|_| FinancialErrorV1::Overflow)?,
                )?;
                for value in book.levels.values_mut() {
                    value.displayed = 0;
                    value.consumed = 0;
                    value.known_at = known_at;
                    value.observed_at = observed_at;
                }
                for level in &event.levels {
                    let key = (level.side, level.price_ticks);
                    let consumed = old
                        .get(&key)
                        .map_or(0, |value| value.consumed.min(level.lots));
                    book.levels.insert(
                        key,
                        Level {
                            displayed: level.lots,
                            consumed,
                            known_at,
                            observed_at,
                        },
                    );
                }
                if reset {
                    increment(&mut self.counters.resets, 1)?;
                }
            }
            LiquidityEventKindV1::Absolute | LiquidityEventKindV1::Delta => {
                for level in &event.levels {
                    let value = book
                        .levels
                        .entry((level.side, level.price_ticks))
                        .or_insert(Level {
                            displayed: 0,
                            consumed: 0,
                            known_at,
                            observed_at,
                        });
                    let displayed = if matches!(event.kind, LiquidityEventKindV1::Delta) {
                        value
                            .displayed
                            .checked_add(level.lots)
                            .ok_or(FinancialErrorV1::Overflow)?
                    } else {
                        level.lots
                    };
                    if displayed < 0 {
                        return invalid("delta creates negative displayed lots");
                    }
                    value.displayed = displayed;
                    value.consumed = value.consumed.min(displayed);
                    value.known_at = known_at;
                    value.observed_at = observed_at;
                }
            }
            LiquidityEventKindV1::Trade {
                trade_id,
                aggressor_side,
                price_ticks,
                lots,
            } => {
                let key = (event.symbol, event.epoch, *trade_id);
                let fact = TradeFact {
                    side: *aggressor_side,
                    price: *price_ticks,
                    lots: *lots,
                };
                if let Some(old) = self.trades.get(&key) {
                    if old != &fact {
                        return Err(FinancialErrorV1::DuplicateConflict);
                    }
                    result = LiquidityApplyV1::Duplicate;
                } else {
                    self.trades.insert(key, fact);
                }
                // A print is evidence for the queue, not a second depth delta.
            }
            LiquidityEventKindV1::Bar {
                price_ticks,
                volume_lots,
                open_at,
            }
            | LiquidityEventKindV1::ModeledBarPathV1 {
                close_ticks: price_ticks,
                volume_lots,
                open_at,
                ..
            } => {
                let key = (event.symbol, event.epoch, *open_at);
                let fact = BarFact {
                    price: *price_ticks,
                    volume: *volume_lots,
                    close_at: known_at,
                };
                if let Some(old) = self.bars.get(&key) {
                    if old != &fact {
                        return Err(FinancialErrorV1::DuplicateConflict);
                    }
                    result = LiquidityApplyV1::Duplicate;
                } else {
                    if book.bar.as_ref().is_some_and(|old| *open_at < old.close_at) {
                        return invalid("bar intervals overlap or move backwards");
                    }
                    let ppm = self
                        .spec
                        .participation_ppm
                        .ok_or(FinancialErrorV1::InvalidInput("missing bar participation"))?;
                    let capacity = i128::from(*volume_lots)
                        .checked_mul(i128::from(ppm))
                        .and_then(|value| value.checked_div(1_000_000))
                        .ok_or(FinancialErrorV1::Overflow)?;
                    let capacity =
                        i64::try_from(capacity).map_err(|_| FinancialErrorV1::Overflow)?;
                    book.bar = Some(Bar {
                        price: *price_ticks,
                        volume: *volume_lots,
                        capacity,
                        consumed: 0,
                        open_at: *open_at,
                        close_at: known_at,
                    });
                    self.bars.insert(key, fact);
                }
            }
            LiquidityEventKindV1::Gap | LiquidityEventKindV1::MarketHalt => {
                unreachable!("unavailable market handled before reconstruction");
            }
        }
        self.validate_book(&book)?;
        book.epoch = event.epoch;
        book.sequence = event.sequence;
        book.known_at = known_at;
        book.valid = true;
        book.invalidated_at = None;
        self.symbols.insert(event.symbol, book);
        if explicit_new_epoch {
            self.halted_symbols.remove(&event.symbol);
        }
        Ok(result)
    }

    fn record_halt(
        &mut self,
        event: &LiquidityBookEventV1,
        known_at: i64,
    ) -> FinancialResult<LiquidityApplyV1> {
        self.record_gap(event, known_at)?;
        self.halted_symbols.insert(event.symbol);
        Ok(LiquidityApplyV1::Gap)
    }

    fn record_gap(&mut self, event: &LiquidityBookEventV1, known_at: i64) -> FinancialResult<()> {
        let book = self
            .symbols
            .entry(event.symbol)
            .or_insert_with(|| SymbolBook::empty(event, known_at));
        book.valid = false;
        book.invalidated_at = Some(known_at.max(book.known_at));
        if book.epoch == event.epoch && event.sequence > book.sequence {
            book.sequence = event.sequence;
        }
        book.known_at = book.known_at.max(known_at);
        increment(&mut self.counters.gaps, 1)
    }

    fn validate_book(&mut self, book: &SymbolBook) -> FinancialResult<()> {
        let mut best_bid: Option<i64> = None;
        let mut best_ask: Option<i64> = None;
        let mut bids = 0usize;
        let mut asks = 0usize;
        for (&(side, price), value) in &book.levels {
            increment(&mut self.counters.levels_visited, 1)?;
            if value.displayed < 0 || value.consumed < 0 || value.consumed > value.displayed {
                return invalid("invalid displayed-overlay invariant");
            }
            if value.displayed == 0 {
                continue;
            }
            if side == 1 {
                bids = bids.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
                best_bid = Some(best_bid.map_or(price, |old| old.max(price)));
            } else {
                asks = asks.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
                best_ask = Some(best_ask.map_or(price, |old| old.min(price)));
            }
        }
        if best_bid.zip(best_ask).is_some_and(|(bid, ask)| bid >= ask) {
            return invalid("crossed or locked displayed book");
        }
        if self.spec.fidelity == LiquidityFidelityV1::ObservedL1 && (bids > 1 || asks > 1) {
            return invalid("observed L1 cannot supply multiple price levels per side");
        }
        Ok(())
    }
}
