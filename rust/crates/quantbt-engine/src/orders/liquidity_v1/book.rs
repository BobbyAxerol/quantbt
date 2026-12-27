use super::*;
use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};

static NEXT_LIQUIDITY_OWNER: AtomicU64 = AtomicU64::new(1);

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct Level {
    pub displayed: i64,
    pub consumed: i64,
    pub known_at: i64,
    // Rebound from retained source events on durable restore. The wire and
    // public known_at field continue to carry availability, including delays.
    #[serde(skip)]
    pub observed_at: i64,
}

impl Level {
    pub fn available(&self) -> i64 {
        // Constructors and every mutation maintain 0 <= consumed <= displayed.
        self.displayed - self.consumed
    }
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct Bar {
    pub price: i64,
    pub volume: i64,
    pub capacity: i64,
    pub consumed: i64,
    pub open_at: i64,
    pub close_at: i64,
}

impl Bar {
    fn view(&self) -> LiquidityBarViewV1 {
        LiquidityBarViewV1 {
            price_ticks: self.price,
            volume_lots: self.volume,
            capacity_lots: self.capacity,
            consumed_lots: self.consumed,
            available_lots: self.capacity - self.consumed,
            open_at: self.open_at,
            close_at: self.close_at,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct SymbolBook {
    pub epoch: u64,
    // Client-only cursor derived from dispatched reset feedback on restore.
    #[serde(skip)]
    pub reset_dispatch: Option<usize>,
    pub sequence: u64,
    pub known_at: i64,
    pub valid: bool,
    pub invalidated_at: Option<i64>,
    pub levels: BTreeMap<(i8, i64), Level>,
    pub bar: Option<Bar>,
}

impl SymbolBook {
    pub fn empty(event: &LiquidityBookEventV1, known_at: i64) -> Self {
        Self {
            epoch: event.epoch,
            reset_dispatch: None,
            sequence: event.sequence,
            known_at,
            valid: false,
            invalidated_at: Some(known_at),
            levels: BTreeMap::new(),
            bar: None,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct TradeFact {
    pub side: i8,
    pub price: i64,
    pub lots: i64,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct BarFact {
    pub price: i64,
    pub volume: i64,
    pub close_at: i64,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct LiquidityStateV1 {
    pub(super) owner: u64,
    pub(super) spec: LiquiditySpecV1,
    pub(super) generation: u64,
    pub(super) counters: LiquidityCountersV1,
    pub(super) symbols: BTreeMap<u32, SymbolBook>,
    pub(super) identities: BTreeMap<(u32, u64, u64), Arc<LiquidityBookEventV1>>,
    pub(super) trades: BTreeMap<(u32, u64, u64), TradeFact>,
    pub(super) bars: BTreeMap<(u32, u64, i64), BarFact>,
    // Derived from the source identities on restore to preserve the wire layout.
    #[serde(skip)]
    pub(super) halted_symbols: BTreeSet<u32>,
}

impl LiquidityStateV1 {
    /// Restore price clocks only from the source chain actually applied to this
    /// book. The session also retains future inputs and unreceived updates.
    pub(crate) fn rebind_level_clocks<'a>(
        &mut self,
        sources: impl Iterator<Item = (&'a LiquidityBookEventV1, i64, i64)>,
    ) -> FinancialResult<()> {
        if self.symbols.values().all(|book| book.levels.is_empty()) {
            return Ok(());
        }
        // A later retry of a sequence cannot refresh it. At tied availability,
        // the highest applied sequence touching that exact price wins.
        let mut clocks = BTreeMap::new();
        for (row, observed, available) in sources {
            let key = (row.symbol, row.epoch, row.sequence);
            if row.levels.is_empty() || self.identities.get(&key).map(AsRef::as_ref) != Some(row) {
                continue;
            }
            clocks
                .entry(key)
                .and_modify(|old: &mut (i64, i64)| {
                    *old = (*old).min((available, observed));
                })
                .or_insert((available, observed));
        }
        for (&symbol, book) in &mut self.symbols {
            if book.levels.is_empty() {
                continue;
            }
            for level in book.levels.values_mut() {
                level.observed_at = level.known_at;
            }
            for (key, &(available, observed)) in
                clocks.range((symbol, book.epoch, 0)..=(symbol, book.epoch, book.sequence))
            {
                if observed > available {
                    return invalid("liquidity source clock");
                }
                for update in &self.identities[key].levels {
                    if let Some(level) = book.levels.get_mut(&(update.side, update.price_ticks))
                        && level.known_at == available
                    {
                        level.observed_at = observed;
                    }
                }
            }
        }
        Ok(())
    }

    /// A durable continuation starts a new live preview lifetime. Market facts,
    /// consumption and counters remain unchanged; only nonce/generation rotate.
    pub(crate) fn rotate_checkpoint_authority(&mut self) -> FinancialResult<(u64, u64)> {
        if self.owner == 0 {
            return Err(FinancialErrorV1::StalePreview);
        }
        let generation = self
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        let mut fresh = Self::new(self.spec.clone())?;
        // A new process can start its counter at the persisted nonce. Reserve
        // that value and mint again rather than resurrecting the old lifetime.
        if fresh.owner == self.owner {
            fresh = Self::new(self.spec.clone())?;
        }
        let old = self.owner;
        self.owner = fresh.owner;
        self.generation = generation;
        if self.spec.fidelity == LiquidityFidelityV1::Synthetic {
            self.halted_symbols = self
                .symbols
                .iter()
                .filter_map(|(&symbol, book)| {
                    (!book.valid
                        && self
                            .identities
                            .range((symbol, book.epoch, 0)..=(symbol, book.epoch, book.sequence))
                            .rev()
                            .any(|(_, event)| {
                                matches!(event.kind, LiquidityEventKindV1::MarketHalt)
                            }))
                    .then_some(symbol)
                })
                .collect();
        }
        Ok((old, self.owner))
    }

    pub fn new(spec: LiquiditySpecV1) -> FinancialResult<Self> {
        if spec.maximum_levels > MAXIMUM_LEVELS_V1 {
            return Err(FinancialErrorV1::Capacity);
        }
        if spec.maximum_levels == 0 || spec.maximum_age_ns < 0 {
            return invalid("liquidity level/age bounds");
        }
        match spec.fidelity {
            fidelity if fidelity.is_bar_model() => {
                if !matches!(spec.participation_ppm, Some(0..=1_000_000)) {
                    return invalid("bar requires explicit finite participation ppm");
                }
            }
            LiquidityFidelityV1::ObservedL1 if spec.maximum_levels != 1 => {
                return invalid("observed L1 permits exactly one accessible level per side");
            }
            _ => {}
        }
        if !spec.fidelity.is_bar_model() && spec.participation_ppm.is_some() {
            return invalid("participation ppm is only implemented for BarConditional");
        }
        Ok(Self {
            owner: NEXT_LIQUIDITY_OWNER
                .try_update(Ordering::Relaxed, Ordering::Relaxed, |value| {
                    value.checked_add(1)
                })
                .map_err(|_| FinancialErrorV1::Capacity)?,
            spec,
            generation: 0,
            counters: LiquidityCountersV1::default(),
            symbols: BTreeMap::new(),
            identities: BTreeMap::new(),
            trades: BTreeMap::new(),
            bars: BTreeMap::new(),
            halted_symbols: BTreeSet::new(),
        })
    }

    pub fn spec(&self) -> &LiquiditySpecV1 {
        &self.spec
    }
    pub fn generation(&self) -> u64 {
        self.generation
    }
    pub fn counters(&self) -> LiquidityCountersV1 {
        self.counters
    }

    pub fn symbol_view(&self, symbol: u32) -> Option<LiquiditySymbolViewV1> {
        let book = self.symbols.get(&symbol)?;
        Some(LiquiditySymbolViewV1 {
            symbol,
            epoch: book.epoch,
            sequence: book.sequence,
            valid: book.valid,
            known_at: book.known_at,
            invalidated_at: book.invalidated_at,
            truncated: [1, -1]
                .iter()
                .any(|side| self.ranked(book, *side).len() > self.spec.maximum_levels),
            retained_levels: book.levels.len(),
            bar: book.bar.as_ref().map(Bar::view),
        })
    }

    /// Audit reconstruction, including zero-size tombstones and inaccessible
    /// tail. Bar bid/ask rows are aliases, NOT two independent capacities.
    pub fn snapshots(&self) -> Vec<LiquidityLevelViewV1> {
        self.views(None)
    }

    /// No historical rewind: symbols beyond this cutoff are omitted. Stale
    /// or configured-depth-inaccessible retained rows have valid=false.
    pub fn snapshots_at(&self, known_at: i64) -> Vec<LiquidityLevelViewV1> {
        self.views(Some(known_at))
    }

    /// Use only with a selected row from this immutable actor snapshot.
    /// Bar capacities are known and observed together at close.
    pub(crate) fn reference_observed_at(&self, row: &LiquidityLevelViewV1) -> FinancialResult<i64> {
        let book = self
            .symbols
            .get(&row.symbol)
            .filter(|book| (book.epoch, book.sequence) == (row.epoch, row.sequence))
            .ok_or(FinancialErrorV1::StalePreview)?;
        if let Some(bar) = &book.bar {
            return Ok(bar.close_at);
        }
        book.levels
            .get(&(row.side, row.price_ticks))
            .filter(|level| level.known_at == row.known_at)
            .map(|level| level.observed_at)
            .ok_or(FinancialErrorV1::StalePreview)
    }

    fn views(&self, cutoff: Option<i64>) -> Vec<LiquidityLevelViewV1> {
        let mut output = Vec::new();
        for (&symbol, book) in &self.symbols {
            if cutoff.is_some_and(|at| at < book.known_at) {
                continue;
            }
            if let Some(bar) = &book.bar {
                for side in [1, -1] {
                    output.push(LiquidityLevelViewV1 {
                        symbol,
                        side,
                        price_ticks: bar.price,
                        displayed_lots: bar.capacity,
                        consumed_lots: bar.consumed,
                        available_lots: bar.capacity - bar.consumed,
                        epoch: book.epoch,
                        sequence: book.sequence,
                        valid: !self.spec.fidelity.is_modeled_path()
                            && book.valid
                            && cutoff
                                .is_none_or(|at| self.fresh(bar.close_at, at).unwrap_or(false)),
                        known_at: bar.close_at,
                    });
                }
            }
            let mut accessible_levels = BTreeSet::new();
            if cutoff.is_some() {
                for side in [1, -1] {
                    for (price, _) in self
                        .ranked(book, side)
                        .into_iter()
                        .take(self.spec.maximum_levels)
                    {
                        accessible_levels.insert((side, price));
                    }
                }
            }
            for (&(side, price), level) in &book.levels {
                let accessible = cutoff.is_none() || accessible_levels.contains(&(side, price));
                output.push(LiquidityLevelViewV1 {
                    symbol,
                    side,
                    price_ticks: price,
                    displayed_lots: level.displayed,
                    consumed_lots: level.consumed,
                    available_lots: level.available(),
                    epoch: book.epoch,
                    sequence: book.sequence,
                    valid: book.valid
                        && accessible
                        && cutoff
                            .is_none_or(|at| self.fresh(level.observed_at, at).unwrap_or(false)),
                    known_at: level.known_at,
                });
            }
        }
        output.sort_by(|a, b| {
            a.symbol
                .cmp(&b.symbol)
                .then(b.side.cmp(&a.side))
                .then_with(|| {
                    if a.side == 1 {
                        b.price_ticks.cmp(&a.price_ticks)
                    } else {
                        a.price_ticks.cmp(&b.price_ticks)
                    }
                })
        });
        output
    }

    pub(crate) fn market_halted(&self, symbol: u32) -> bool {
        self.halted_symbols.contains(&symbol)
    }

    /// Exchange clock of the latest book fact this actor has for the symbol.
    pub(crate) fn last_known_at(&self, symbol: u32) -> Option<i64> {
        self.symbols.get(&symbol).map(|book| book.known_at)
    }

    pub fn levels_for(
        &self,
        symbol: u32,
        order_side: i8,
        limit: Option<i64>,
        known_at: i64,
    ) -> FinancialResult<Vec<BookLevelV1>> {
        check_side(order_side)?;
        if let Some(price) = limit {
            check_price(price)?;
        }
        let book = self
            .symbols
            .get(&symbol)
            .ok_or(FinancialErrorV1::InvalidInput("unknown liquidity symbol"))?;
        if !book.valid {
            return invalid("liquidity invalid until new-epoch reset snapshot");
        }
        if known_at < book.known_at {
            return invalid("liquidity query precedes current source frontier");
        }
        if self.spec.fidelity.is_modeled_path() {
            // Modeled path capacity is usable only by the sealed path matcher.
            return Ok(Vec::new());
        }
        let permitted = |price| {
            limit.is_none_or(|bound| {
                if order_side == 1 {
                    price <= bound
                } else {
                    price >= bound
                }
            })
        };
        if let Some(bar) = &book.bar {
            if !self.fresh(bar.close_at, known_at)? {
                return invalid("stale bar liquidity");
            }
            let available = bar
                .capacity
                .checked_sub(bar.consumed)
                .ok_or(FinancialErrorV1::Overflow)?;
            return Ok(if available > 0 && permitted(bar.price) {
                vec![BookLevelV1 {
                    side: -order_side,
                    price_ticks: bar.price,
                    lots: available,
                }]
            } else {
                Vec::new()
            });
        }
        let levels = self.ranked(book, -order_side);
        let mut output = Vec::new();
        let mut any_fresh = false;
        // Rank by displayed depth BEFORE overlay/freshness filtering. Consuming
        // a level must not reveal unqualified levels beyond the configured cap.
        for (price, level) in levels.iter().take(self.spec.maximum_levels) {
            if !self.fresh(level.observed_at, known_at)? {
                continue;
            }
            any_fresh = true;
            if level.available() > 0 && permitted(*price) {
                output.push(BookLevelV1 {
                    side: -order_side,
                    price_ticks: *price,
                    lots: level.available(),
                });
            }
        }
        if !levels.is_empty() && !any_fresh {
            return invalid("stale displayed liquidity");
        }
        Ok(output)
    }

    /// Low-level current-frontier mutation. A later matching time must first
    /// use levels_for or preview_consumption with that actual time.
    pub fn consume(
        &mut self,
        symbol: u32,
        book_side: i8,
        price: i64,
        lots: i64,
    ) -> FinancialResult<()> {
        let at = self
            .symbols
            .get(&symbol)
            .ok_or(FinancialErrorV1::InvalidInput("unknown liquidity symbol"))?
            .known_at;
        let mut next = self.clone();
        next.consume_at(
            LiquidityConsumptionV1 {
                symbol,
                book_side,
                price_ticks: price,
                lots,
            },
            at,
        )?;
        *self = next;
        Ok(())
    }

    pub(super) fn consume_at(
        &mut self,
        debit: LiquidityConsumptionV1,
        at: i64,
    ) -> FinancialResult<()> {
        check_debit(debit)?;
        let available = self
            .levels_for(debit.symbol, -debit.book_side, Some(debit.price_ticks), at)?
            .into_iter()
            .find(|v| v.price_ticks == debit.price_ticks)
            .map(|v| v.lots)
            .unwrap_or(0);
        if debit.lots > available {
            return invalid("liquidity consumption exceeds accessible capacity");
        }
        let book = self
            .symbols
            .get_mut(&debit.symbol)
            .ok_or(FinancialErrorV1::StalePreview)?;
        let consumed = if let Some(bar) = book.bar.as_mut() {
            &mut bar.consumed
        } else {
            &mut book
                .levels
                .get_mut(&(debit.book_side, debit.price_ticks))
                .ok_or(FinancialErrorV1::StalePreview)?
                .consumed
        };
        *consumed = consumed
            .checked_add(debit.lots)
            .ok_or(FinancialErrorV1::Overflow)?;
        self.record_consumption(debit.lots)
    }

    /// Retained source aliases for the current minute share the same cap.
    /// No generic quote or later matching clock can consume this minute.
    pub(crate) fn modeled_bar_path_available(
        &self,
        symbol: u32,
        epoch: u64,
        sequence: u64,
        at: i64,
    ) -> FinancialResult<i64> {
        let (bar, _, _) = self.modeled_bar_path(symbol, epoch, sequence, at)?;
        bar.capacity
            .checked_sub(bar.consumed)
            .ok_or(FinancialErrorV1::Overflow)
    }

    pub(super) fn modeled_bar_path(
        &self,
        symbol: u32,
        epoch: u64,
        sequence: u64,
        at: i64,
    ) -> FinancialResult<(&Bar, i64, i64)> {
        let Some(book) = self.symbols.get(&symbol).filter(|book| {
            self.spec.fidelity.is_modeled_path()
                && book.valid
                && book.epoch == epoch
                && sequence <= book.sequence
                && book.known_at == at
        }) else {
            return invalid("modeled bar path consumption requires the active source at close");
        };
        let Some(bar) = book.bar.as_ref().filter(|bar| bar.close_at == at) else {
            return invalid("modeled bar path consumption requires the active source at close");
        };
        if let Some(event) = self.identities.get(&(symbol, epoch, sequence))
            && let LiquidityEventKindV1::ModeledBarPathV1 {
                high_ticks,
                low_ticks,
                close_ticks,
                volume_lots,
                open_at,
                ..
            } = event.kind
            && event.symbol == symbol
            && event.epoch == epoch
            && event.sequence == sequence
            && open_at == bar.open_at
            && close_ticks == bar.price
            && volume_lots == bar.volume
        {
            return Ok((bar, low_ticks, high_ticks));
        }
        invalid("modeled bar path consumption requires the active source at close")
    }

    pub(super) fn record_consumption(&mut self, lots: i64) -> FinancialResult<()> {
        increment(&mut self.generation, 1)?;
        increment(&mut self.counters.consumptions, 1)?;
        increment(
            &mut self.counters.lots_consumed,
            u64::try_from(lots).map_err(|_| FinancialErrorV1::Overflow)?,
        )?;
        Ok(())
    }

    pub(crate) fn fresh(&self, observed_at: i64, at: i64) -> FinancialResult<bool> {
        if at < observed_at {
            return Ok(false);
        }
        Ok(at.abs_diff(observed_at) <= self.spec.maximum_age_ns as u64)
    }

    fn ranked<'a>(&self, book: &'a SymbolBook, side: i8) -> Vec<(i64, &'a Level)> {
        let mut levels: Vec<_> = book
            .levels
            .iter()
            .filter(|((s, _), v)| *s == side && v.displayed > 0)
            .map(|((_, price), level)| (*price, level))
            .collect();
        levels.sort_by(|(a, _), (b, _)| if side == 1 { b.cmp(a) } else { a.cmp(b) });
        levels
    }
}

pub(super) fn check_debit(debit: LiquidityConsumptionV1) -> FinancialResult<()> {
    check_side(debit.book_side)?;
    check_price(debit.price_ticks)?;
    if debit.lots <= 0 {
        return invalid("liquidity consumption must be positive");
    }
    Ok(())
}
