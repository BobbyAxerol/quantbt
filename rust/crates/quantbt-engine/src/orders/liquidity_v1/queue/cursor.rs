use super::*;
use std::sync::Arc;

/// Queue-owned print budget, not a money/account cursor. Fields are private so
/// callers cannot enlarge remaining volume or change the eligible source fact.
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct QueueTradeCursorV1 {
    event: Arc<LiquidityBookEventV1>,
    trade_id: u64,
    fact: super::super::book::TradeFact,
    known_at: i64,
    remaining_lots: i64,
    priority_cutoff: u64,
    closed: bool,
    qualified: Option<QualifiedQueueTradeV1>,
}

impl QueueTradeCursorV1 {
    pub fn symbol(&self) -> u32 {
        self.event.symbol
    }
    pub fn epoch(&self) -> u64 {
        self.event.epoch
    }
    pub fn sequence(&self) -> u64 {
        self.event.sequence
    }
    pub fn trade_id(&self) -> u64 {
        self.trade_id
    }
    pub fn aggressor_side(&self) -> i8 {
        self.fact.side
    }
    pub fn price_ticks(&self) -> i64 {
        self.fact.price
    }
    pub fn original_lots(&self) -> i64 {
        self.fact.lots
    }
    pub fn remaining_lots(&self) -> i64 {
        self.remaining_lots
    }
    pub fn known_at(&self) -> i64 {
        self.known_at
    }
    /// Fixed source eligibility time; known_at() is the execution/cancel clock.
    pub fn source_known_at(&self) -> i64 {
        self.qualified
            .as_ref()
            .map_or(self.known_at, |token| token.source_known_at)
    }
    pub fn is_closed(&self) -> bool {
        self.closed
    }

    pub(super) fn from_qualified(token: &QualifiedQueueTradeV1, execution_at: i64) -> Self {
        Self {
            event: Arc::clone(&token.event),
            trade_id: token.trade_id,
            fact: token.fact.clone(),
            known_at: execution_at,
            remaining_lots: token.fact.lots,
            priority_cutoff: token.priority_cutoff,
            closed: false,
            qualified: Some(token.clone()),
        }
    }

    fn eligible(&self, entry: &Segment) -> bool {
        matches!(entry, Segment::Own { priority, known_at, .. }
            if *priority < self.priority_cutoff && *known_at <= self.source_known_at())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QueueTradeStepPlanV1 {
    book_before: LiquidityStateV1,
    before: QueueStateV1,
    after: QueueStateV1,
    grant: Option<QueueGrantV1>,
    cursor_after: QueueTradeCursorV1,
    duplicate: bool,
}

impl QueueTradeStepPlanV1 {
    pub fn base_generation(&self) -> u64 {
        self.before.generation()
    }
    pub fn grant(&self) -> Option<&QueueGrantV1> {
        self.grant.as_ref()
    }
    pub fn cursor(&self) -> &QueueTradeCursorV1 {
        &self.cursor_after
    }
    pub fn duplicate(&self) -> bool {
        self.duplicate
    }
}

impl QueueStateV1 {
    pub(in crate::orders::liquidity_v1) fn rebind_checkpoint_owner(
        &mut self,
        old: u64,
        new: u64,
    ) -> FinancialResult<()> {
        let generation = self
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        if let Some(cursor) = &mut self.active_cursor
            && let Some(token) = &mut cursor.qualified
        {
            token.rebind_checkpoint_owner(old, new)?;
        }
        self.generation = generation;
        Ok(())
    }

    /// Opens ONE print globally. This registers identity/budget only: no external
    /// estimate or own quantity is consumed until commit_step. Reopening the
    /// active exact print returns its CURRENT cursor; a closed retry is a no-op.
    /// This API stays strict-current; deferred dispatch uses qualify_trade and
    /// begin_qualified_trade instead.
    pub fn begin_trade(
        &mut self,
        book: &LiquidityStateV1,
        event: &LiquidityBookEventV1,
        known_at: i64,
    ) -> FinancialResult<QueueTradeCursorV1> {
        let (trade_id, fact) = super::trade::current_print(book, event, known_at)?;
        self.open_cursor(QueueTradeCursorV1 {
            event: Arc::new(event.clone()),
            trade_id,
            remaining_lots: fact.lots,
            fact,
            known_at,
            priority_cutoff: self.next_priority,
            closed: false,
            qualified: None,
        })
    }

    pub(super) fn open_cursor(
        &mut self,
        mut cursor: QueueTradeCursorV1,
    ) -> FinancialResult<QueueTradeCursorV1> {
        if let Some(active) = &self.active_cursor {
            return if active.event.as_ref() == cursor.event.as_ref()
                && active.known_at == cursor.known_at
                && active.priority_cutoff == cursor.priority_cutoff
                && active.qualified == cursor.qualified
            {
                Ok(active.clone())
            } else {
                invalid("another print cursor is active")
            };
        }
        let key = (cursor.symbol(), cursor.epoch(), cursor.trade_id);
        let duplicate = if let Some(previous) = self.prints.get(&key) {
            if previous != &cursor.fact {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            true
        } else {
            false
        };
        cursor.remaining_lots = if duplicate { 0 } else { cursor.fact.lots };
        cursor.closed = duplicate;
        if duplicate {
            return Ok(cursor);
        }
        if self.prints.len() >= MAXIMUM_RETAINED_IDENTITIES_V1 {
            return Err(FinancialErrorV1::Capacity);
        }
        let mut next = self.clone();
        next.advance_source(cursor.symbol(), cursor.epoch(), cursor.known_at)?;
        next.active_cursor = Some(cursor.clone());
        increment(&mut next.counters.trades, 1)?;
        increment(&mut next.generation, 1)?;
        *self = next;
        Ok(cursor)
    }

    /// Stages external progress and AT MOST ONE own grant. A rejected financial
    /// preflight can cancel that own entry at the print clock and re-preview the
    /// unchanged cursor. Earlier committed steps are never rolled back/refunded.
    pub fn preview_step(
        &self,
        book: &LiquidityStateV1,
        cursor: &QueueTradeCursorV1,
    ) -> FinancialResult<QueueTradeStepPlanV1> {
        self.preview_funded_step(book, cursor, &BTreeMap::new())
    }

    /// A grant can be limited for this print only. Skipped leaves retain
    /// their original place for the next print. There is no extra cursor
    /// state in the checkpoint or debit for a skipped quantity.
    pub(crate) fn preview_funded_step(
        &self,
        book: &LiquidityStateV1,
        cursor: &QueueTradeCursorV1,
        limits: &BTreeMap<u64, i64>,
    ) -> FinancialResult<QueueTradeStepPlanV1> {
        if let Some(token) = &cursor.qualified {
            token.validate(book, cursor.known_at)?;
        } else {
            super::trade::current_print(book, cursor.event.as_ref(), cursor.known_at)?;
        }
        if cursor.closed {
            let key = (cursor.symbol(), cursor.epoch(), cursor.trade_id);
            if self.active_cursor.is_some() || self.prints.get(&key) != Some(&cursor.fact) {
                return Err(FinancialErrorV1::StalePreview);
            }
            return Ok(QueueTradeStepPlanV1 {
                book_before: book.clone(),
                before: self.clone(),
                after: self.clone(),
                grant: None,
                cursor_after: cursor.clone(),
                duplicate: true,
            });
        }
        if self.active_cursor.as_ref() != Some(cursor) {
            return Err(FinancialErrorV1::StalePreview);
        }
        let mut after = self.clone();
        let (grant, cursor_after) = after.step_inner(limits)?;
        increment(&mut after.generation, 1)?;
        Ok(QueueTradeStepPlanV1 {
            book_before: book.clone(),
            before: self.clone(),
            after,
            grant,
            cursor_after,
            duplicate: false,
        })
    }

    pub fn commit_step<T>(
        &mut self,
        book: &LiquidityStateV1,
        plan: QueueTradeStepPlanV1,
        financial_commit: impl FnOnce() -> FinancialResult<T>,
    ) -> FinancialResult<T> {
        if *self != plan.before || *book != plan.book_before {
            return Err(FinancialErrorV1::StalePreview);
        }
        let result = financial_commit()?;
        *self = plan.after;
        Ok(result)
    }

    fn step_inner(
        &mut self,
        limits: &BTreeMap<u64, i64>,
    ) -> FinancialResult<(Option<QueueGrantV1>, QueueTradeCursorV1)> {
        let mut cursor = self
            .active_cursor
            .clone()
            .ok_or(FinancialErrorV1::StalePreview)?;
        let key = (cursor.symbol(), -cursor.fact.side, cursor.fact.price);
        let eligible = |cursor: &QueueTradeCursorV1, entry: &Segment| {
            cursor.eligible(entry)
                && !matches!(entry, Segment::Own {id, ..} if limits.get(id) == Some(&0))
        };
        if !self
            .groups
            .get(&key)
            .is_some_and(|group| group.iter().any(|entry| eligible(&cursor, entry)))
        {
            return Ok((None, self.close_active_cursor()?));
        }
        let mut grant = None;
        if let Some(mut group) = self.groups.remove(&key) {
            let mut skipped = Vec::new();
            while cursor.remaining_lots > 0 {
                let Some(segment) = group.pop_front() else {
                    break;
                };
                increment(&mut self.counters.entries_visited, 1)?;
                match segment {
                    Segment::External(lots) => {
                        let removed = lots.min(cursor.remaining_lots);
                        cursor.remaining_lots = cursor
                            .remaining_lots
                            .checked_sub(removed)
                            .ok_or(FinancialErrorV1::Overflow)?;
                        let remainder = lots
                            .checked_sub(removed)
                            .ok_or(FinancialErrorV1::Overflow)?;
                        increment(
                            &mut self.counters.external_lots_removed,
                            u64::try_from(removed).map_err(|_| FinancialErrorV1::Overflow)?,
                        )?;
                        if remainder > 0 {
                            group.push_front(Segment::External(remainder));
                        }
                    }
                    Segment::Own {
                        id,
                        lots,
                        priority,
                        known_at,
                    } => {
                        if priority >= cursor.priority_cutoff || known_at > cursor.source_known_at()
                        {
                            group.push_front(Segment::Own {
                                id,
                                lots,
                                priority,
                                known_at,
                            });
                            break;
                        }
                        let limit = limits.get(&id).copied().unwrap_or(lots);
                        if limit < 0 {
                            return invalid("negative print grant limit");
                        }
                        if limit == 0 {
                            skipped.push(segment);
                            continue;
                        }
                        let granted = lots.min(cursor.remaining_lots).min(limit);
                        cursor.remaining_lots = cursor
                            .remaining_lots
                            .checked_sub(granted)
                            .ok_or(FinancialErrorV1::Overflow)?;
                        let remainder = lots
                            .checked_sub(granted)
                            .ok_or(FinancialErrorV1::Overflow)?;
                        increment(
                            &mut self.counters.lots_granted,
                            u64::try_from(granted).map_err(|_| FinancialErrorV1::Overflow)?,
                        )?;
                        grant = Some(QueueGrantV1 {
                            order_id: id,
                            symbol: cursor.symbol(),
                            side: -cursor.fact.side,
                            price_ticks: cursor.fact.price,
                            lots: granted,
                            trade_id: cursor.trade_id,
                        });
                        if remainder > 0 {
                            group.push_front(Segment::Own {
                                id,
                                lots: remainder,
                                priority,
                                known_at,
                            });
                        } else {
                            self.active.remove(&id);
                        }
                        break;
                    }
                }
            }
            for segment in skipped.into_iter().rev() {
                group.push_front(segment);
            }
            if group
                .iter()
                .any(|entry| matches!(entry, Segment::Own { .. }))
            {
                self.groups.insert(key, group);
            }
        }
        let has_eligible_own = self
            .groups
            .get(&key)
            .is_some_and(|group| group.iter().any(|entry| eligible(&cursor, entry)));
        self.active_cursor = Some(cursor.clone());
        if cursor.remaining_lots == 0 || !has_eligible_own {
            cursor = self.close_active_cursor()?;
        }
        Ok((grant, cursor))
    }

    /// Used by gap invalidation as well as terminal steps. Residual old print
    /// capacity is discarded, never made available to a future resting order.
    pub(super) fn close_active_cursor(&mut self) -> FinancialResult<QueueTradeCursorV1> {
        let mut cursor = self
            .active_cursor
            .take()
            .ok_or(FinancialErrorV1::StalePreview)?;
        let key = (cursor.symbol(), cursor.epoch(), cursor.trade_id);
        if !self.prints.contains_key(&key) && self.prints.len() >= MAXIMUM_RETAINED_IDENTITIES_V1 {
            return Err(FinancialErrorV1::Capacity);
        }
        self.prints.insert(key, cursor.fact.clone());
        cursor.remaining_lots = 0;
        cursor.closed = true;
        Ok(cursor)
    }
}
