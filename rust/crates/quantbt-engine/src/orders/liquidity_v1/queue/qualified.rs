use super::*;
use std::sync::Arc;

/// Immutable source qualification for deferred execution. No book snapshot or
/// consumption state is retained here; the event Arc shares retained history.
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct QualifiedQueueTradeV1 {
    pub(super) book_owner: u64,
    pub(super) event: Arc<LiquidityBookEventV1>,
    pub(super) trade_id: u64,
    pub(super) fact: super::super::book::TradeFact,
    pub(super) source_known_at: i64,
    pub(super) priority_cutoff: u64,
}

impl QualifiedQueueTradeV1 {
    /// Only the owning durable restore coordinator can move an already
    /// qualified fact to its freshly minted book. No new source qualification.
    pub(in crate::orders::liquidity_v1) fn rebind_checkpoint_owner(
        &mut self,
        old: u64,
        new: u64,
    ) -> FinancialResult<()> {
        if old == 0 || new == 0 || old == new || self.book_owner != old {
            return Err(FinancialErrorV1::StalePreview);
        }
        self.book_owner = new;
        Ok(())
    }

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
    pub fn source_known_at(&self) -> i64 {
        self.source_known_at
    }

    pub(super) fn validate(
        &self,
        book: &LiquidityStateV1,
        execution_at: i64,
    ) -> FinancialResult<()> {
        if book.owner != self.book_owner
            || book
                .identities
                .get(&(self.symbol(), self.epoch(), self.sequence()))
                .is_none_or(|event| event.as_ref() != self.event.as_ref())
            || book
                .trades
                .get(&(self.symbol(), self.epoch(), self.trade_id))
                != Some(&self.fact)
        {
            return Err(FinancialErrorV1::StalePreview);
        }
        let source = book
            .symbols
            .get(&self.symbol())
            .ok_or(FinancialErrorV1::InvalidInput(
                "qualified print has no source book",
            ))?;
        if !source.valid || source.epoch != self.epoch() {
            return invalid("qualified print invalidated by source gap or epoch reset");
        }
        if self.source_known_at > execution_at
            || source.known_at > execution_at
            || source.known_at < self.source_known_at
        {
            return invalid("qualified print execution precedes source frontier");
        }
        if !book.fresh(self.source_known_at, execution_at)? {
            return invalid("stale qualified queue print");
        }
        Ok(())
    }
}

impl QueueStateV1 {
    /// Qualify at observation dispatch, before later same-time arrivals. The
    /// immutable priority fence excludes those arrivals at deferred execution.
    pub fn qualify_trade(
        &self,
        book: &LiquidityStateV1,
        event: &LiquidityBookEventV1,
        source_known_at: i64,
    ) -> FinancialResult<QualifiedQueueTradeV1> {
        let (trade_id, fact) = super::trade::current_print(book, event, source_known_at)?;
        if book.trades.get(&(event.symbol, event.epoch, trade_id)) != Some(&fact) {
            return Err(FinancialErrorV1::StalePreview);
        }
        let retained = book
            .identities
            .get(&(event.symbol, event.epoch, event.sequence))
            .ok_or(FinancialErrorV1::StalePreview)?;
        Ok(QualifiedQueueTradeV1 {
            book_owner: book.owner,
            event: Arc::clone(retained),
            trade_id,
            fact,
            source_known_at,
            priority_cutoff: self.next_priority,
        })
    }

    /// Later source updates in the same valid epoch do not revoke an earlier
    /// qualification. The execution clock, not the source clock, governs cancel
    /// and rejected-grant re-preview while this cursor is active.
    pub fn begin_qualified_trade(
        &mut self,
        book: &LiquidityStateV1,
        token: &QualifiedQueueTradeV1,
        execution_at: i64,
    ) -> FinancialResult<QueueTradeCursorV1> {
        token.validate(book, execution_at)?;
        self.open_cursor(QueueTradeCursorV1::from_qualified(token, execution_at))
    }
}
