use super::*;

pub(super) fn current_print(
    book: &LiquidityStateV1,
    event: &LiquidityBookEventV1,
    known_at: i64,
) -> FinancialResult<(u64, super::super::book::TradeFact)> {
    let (trade_id, fact) = match &event.kind {
        LiquidityEventKindV1::Trade {
            trade_id,
            aggressor_side,
            price_ticks,
            lots,
        } => (
            *trade_id,
            super::super::book::TradeFact {
                side: *aggressor_side,
                price: *price_ticks,
                lots: *lots,
            },
        ),
        _ => return invalid("queue preview requires an aggressor trade print"),
    };
    let source = book
        .symbols
        .get(&event.symbol)
        .ok_or(FinancialErrorV1::InvalidInput(
            "queue print has no reconstructed book",
        ))?;
    if !source.valid
        || source.epoch != event.epoch
        || source.sequence != event.sequence
        || source.known_at != known_at
        || book
            .identities
            .get(&(event.symbol, event.epoch, event.sequence))
            .is_none_or(|value| value.as_ref() != event)
    {
        return invalid("queue print is not the current valid source frontier");
    }
    check_side(fact.side)?;
    check_price(fact.price)?;
    if fact.lots <= 0 {
        return invalid("queue print lots must be positive");
    }
    Ok((trade_id, fact))
}

impl QueueStateV1 {
    /// Independent all-grants API; public per-order financial matching should
    /// use begin_trade/preview_step/commit_step instead. Preview only the CURRENT
    /// successfully reconstructed book print. Source
    /// ordering across book/trade streams must already be resolved by admission;
    /// a timestamp alone does not establish that ordering. An old print cannot
    /// be replayed against newly resting orders. Remaining print budget is never
    /// carried forward to later orders or reused by a duplicate trade ID.
    pub fn preview_trade(
        &self,
        book: &LiquidityStateV1,
        event: &LiquidityBookEventV1,
        known_at: i64,
    ) -> FinancialResult<QueueTradePlanV1> {
        if self.active_cursor.is_some() {
            return invalid("all-grants API conflicts with active print cursor");
        }
        let (trade_id, fact) = current_print(book, event, known_at)?;
        let key = (event.symbol, event.epoch, trade_id);
        let duplicate = if let Some(previous) = self.prints.get(&key) {
            if previous != &fact {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            true
        } else {
            false
        };
        if !duplicate && self.prints.len() >= MAXIMUM_RETAINED_IDENTITIES_V1 {
            return Err(FinancialErrorV1::Capacity);
        }
        let mut after = self.clone();
        after.advance_source(event.symbol, event.epoch, known_at)?;
        let mut grants = Vec::new();
        if !duplicate {
            after.apply_print(event.symbol, trade_id, &fact, known_at, &mut grants)?;
            after.prints.insert(key, fact);
            increment(&mut after.counters.trades, 1)?;
        }
        if after != *self {
            increment(&mut after.generation, 1)?;
        }
        Ok(QueueTradePlanV1 {
            book_before: book.clone(),
            before: self.clone(),
            after,
            grants,
            duplicate,
        })
    }

    pub fn commit_trade<T>(
        &mut self,
        book: &LiquidityStateV1,
        plan: QueueTradePlanV1,
        financial_commit: impl FnOnce() -> FinancialResult<T>,
    ) -> FinancialResult<T> {
        if *self != plan.before || *book != plan.book_before {
            return Err(FinancialErrorV1::StalePreview);
        }
        let result = financial_commit()?;
        *self = plan.after;
        Ok(result)
    }

    fn apply_print(
        &mut self,
        symbol: u32,
        trade_id: u64,
        fact: &super::super::book::TradeFact,
        known_at: i64,
        grants: &mut Vec<QueueGrantV1>,
    ) -> FinancialResult<()> {
        let key = (symbol, -fact.side, fact.price);
        let Some(mut group) = self.groups.remove(&key) else {
            return Ok(());
        };
        let mut remaining = fact.lots;
        while remaining > 0 {
            let Some(segment) = group.pop_front() else {
                break;
            };
            increment(&mut self.counters.entries_visited, 1)?;
            match segment {
                Segment::External(lots) => {
                    let removed = lots.min(remaining);
                    remaining = remaining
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
                    known_at: arrival,
                } => {
                    if arrival > known_at {
                        return invalid("trade precedes queue eligibility");
                    }
                    let granted = lots.min(remaining);
                    remaining = remaining
                        .checked_sub(granted)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    let remainder = lots
                        .checked_sub(granted)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    increment(
                        &mut self.counters.lots_granted,
                        u64::try_from(granted).map_err(|_| FinancialErrorV1::Overflow)?,
                    )?;
                    grants.push(QueueGrantV1 {
                        order_id: id,
                        symbol,
                        side: -fact.side,
                        price_ticks: fact.price,
                        lots: granted,
                        trade_id,
                    });
                    if remainder > 0 {
                        group.push_front(Segment::Own {
                            id,
                            lots: remainder,
                            priority,
                            known_at: arrival,
                        });
                    } else {
                        self.active.remove(&id);
                    }
                }
            }
        }
        if group
            .iter()
            .any(|segment| matches!(segment, Segment::Own { .. }))
        {
            self.groups.insert(key, group);
        }
        Ok(())
    }
}
