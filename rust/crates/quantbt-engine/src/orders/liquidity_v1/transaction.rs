use super::*;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LiquidityConsumptionPlanV1 {
    pub(super) before: LiquidityStateV1,
    pub(super) after: LiquidityStateV1,
    debits: Vec<LiquidityConsumptionV1>,
    known_at: i64,
}

impl LiquidityConsumptionPlanV1 {
    pub fn base_generation(&self) -> u64 {
        self.before.generation()
    }
    pub fn consumptions(&self) -> &[LiquidityConsumptionV1] {
        &self.debits
    }
    pub fn known_at(&self) -> i64 {
        self.known_at
    }
}

impl LiquidityStateV1 {
    /// All requested levels are staged, or none are consumed. Whole-demand FOK,
    /// order/account generations, rounding and journal packet admission remain
    /// the financial/session owner's responsibility.
    pub fn preview_consumption(
        &self,
        debits: &[LiquidityConsumptionV1],
        known_at: i64,
    ) -> FinancialResult<LiquidityConsumptionPlanV1> {
        let mut after = self.clone();
        for debit in debits {
            after.consume_at(*debit, known_at)?;
        }
        Ok(LiquidityConsumptionPlanV1 {
            before: self.clone(),
            after,
            debits: debits.to_vec(),
            known_at,
        })
    }

    pub fn commit_consumption<T>(
        &mut self,
        plan: LiquidityConsumptionPlanV1,
        financial_commit: impl FnOnce() -> FinancialResult<T>,
    ) -> FinancialResult<T> {
        if *self != plan.before {
            return Err(FinancialErrorV1::StalePreview);
        }
        let result = financial_commit()?;
        *self = plan.after;
        Ok(result)
    }
}

/// Hold exclusive book/queue borrows through the journal commit. All matching
/// validation precedes the closure; publication after success is infallible.
/// Use an empty book-debit plan if passive grants only consume the print budget.
/// This combines the independent all-grants API, not public per-order journals.
pub fn commit_liquidity_and_queue_v1<T>(
    book: &mut LiquidityStateV1,
    book_plan: LiquidityConsumptionPlanV1,
    queue: &mut QueueStateV1,
    queue_plan: QueueTradePlanV1,
    financial_commit: impl FnOnce() -> FinancialResult<T>,
) -> FinancialResult<T> {
    if *book != book_plan.before || *book != queue_plan.book_before || *queue != queue_plan.before {
        return Err(FinancialErrorV1::StalePreview);
    }
    let result = financial_commit()?;
    *book = book_plan.after;
    *queue = queue_plan.after;
    Ok(result)
}
