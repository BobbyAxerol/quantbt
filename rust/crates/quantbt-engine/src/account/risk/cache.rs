use super::{assessment::assess_risk_v1, types::*};
use crate::account::{carry::LiquidityPointV1, native_currency::*};
use std::collections::BTreeMap;

#[derive(Clone, PartialEq)]
struct CacheKey {
    plan: SharedFinancialPlanV1,
    state: FinancialStateV1,
    opening: FinancialStateV1,
    history: Vec<FinancialOperationV1>,
    applied: BTreeMap<u64, FinancialOperationV1>,
    source_applied: BTreeMap<(u64, u32), u64>,
    owner: u64,
    generation: u64,
    last_committed: Option<u64>,
    last_available_at: Option<i64>,
    request: RiskRequestV1,
    ladder: Vec<LiquidityPointV1>,
}

/// A bounded one-entry structural cache. No digest can alias financial states.
#[derive(Default)]
pub struct RiskCacheV1 {
    entry: Option<(CacheKey, RiskReportV1)>,
    pub cache_hits: u64,
    pub recomputations: u64,
}

impl RiskCacheV1 {
    pub fn assess(
        &mut self,
        account: &FinancialAccountV1,
        request: &RiskRequestV1,
        carry_ladder: &[LiquidityPointV1],
    ) -> FinancialResult<RiskReportV1> {
        if account.poisoned {
            return Err(FinancialErrorV1::Poisoned);
        }
        // External-cause completion is private financial authority. If a packet
        // refers to one, recompute rather than cache an unobservable dependency.
        let external_cause = request
            .commitments
            .iter()
            .flat_map(|p| &p.operations)
            .chain(
                request
                    .planner
                    .iter()
                    .flat_map(|p| &p.actions)
                    .flat_map(|p| &p.operations),
            )
            .any(|op| {
                op.causation_id
                    .is_some_and(|id| !account.applied.contains_key(&id))
            });
        if external_cause {
            self.entry = None;
            self.recomputations = self.recomputations.saturating_add(1);
            return assess_risk_v1(account, request, carry_ladder);
        }
        let key = CacheKey {
            plan: account.plan.clone(),
            state: account.state.clone(),
            opening: account.opening.clone(),
            history: account.history.clone(),
            applied: account.applied.clone(),
            source_applied: account.source_applied.clone(),
            owner: account.owner,
            generation: account.generation,
            last_committed: account.last_committed,
            last_available_at: account.last_available_at,
            request: request.clone(),
            ladder: carry_ladder.to_vec(),
        };
        if let Some((_, value)) = self.entry.as_ref().filter(|(old, _)| old == &key) {
            self.cache_hits = self.cache_hits.saturating_add(1);
            return Ok(value.clone());
        }
        self.recomputations = self.recomputations.saturating_add(1);
        let report = assess_risk_v1(account, request, carry_ladder)?;
        self.entry = Some((key, report.clone()));
        Ok(report)
    }

    pub fn clear(&mut self) {
        self.entry = None;
    }
}
