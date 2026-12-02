//! Audit-only pending-completion exposure through the existing risk authority.
use super::*;
use crate::{
    account::risk::*,
    orders::execution_v1::{financial::fill_operation, package_output::PackageAdverseV1},
};

impl CarrySessionV1 {
    pub(in crate::account::carry) fn package_adverse_report(
        &self,
        state: &PackageStateV1,
        at: i64,
    ) -> PackageAdverseV1 {
        if state.spec.hedge.is_none() {
            return PackageAdverseV1::unavailable("NOT_CONFIGURED");
        }
        if self.retention != FinancialRetentionV1::Audit {
            return PackageAdverseV1::unavailable("OMITTED_BY_RETENTION");
        }
        match self.package_adverse_inner(state, at) {
            Ok(value) => value,
            Err(_) => PackageAdverseV1::unavailable("UNAVAILABLE_COMPLETION_INPUTS"),
        }
    }
    fn package_adverse_inner(
        &self,
        state: &PackageStateV1,
        at: i64,
    ) -> FinancialResult<PackageAdverseV1> {
        let orders = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("missing order owner"))?;
        let h = state.spec.hedge.as_ref().expect("hedge");
        let mut request = orders
            .risk
            .as_deref()
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing completion risk profile",
            ))?
            .clone();
        let live = self.package_live_risk_v2(&request, at, true)?;
        let live_v2 = live.is_some();
        if let Some(current) = live {
            request = current;
        }
        if request.frame.reporting_currency != h.risk_currency
            || !request.commitments.is_empty()
            || !orders.fee_rules.is_empty()
        {
            return invalid("ambiguous completion numeraire/packets/volume fees");
        }
        request.frame.as_of = at;
        request.planner = None;
        if !live_v2 {
            request.horizons.clear();
        }
        request.factor_bands = vec![RiskFactorBandV1 {
            account: state.spec.account,
            factor: h.factor.clone(),
            target: h.target,
            tolerance: h.tolerance,
        }];
        for scenario in &mut request.scenarios {
            scenario.frame.as_of = at;
        }
        let mut next = orders.next_operation;
        for (_, pending) in orders.orders.iter() {
            let q = pending.lifecycle.quantities();
            if pending.place.account != state.spec.account
                || (q.working == 0 && q.pending_submission == 0)
            {
                continue;
            }
            if pending.place.reduce_only
                || pending.reserve_price_ticks <= 0
                || request.commitments.len() >= RISK_MAX_COMMITMENTS_V1
            {
                return invalid("completion requires a bounded independent full-fill packet");
            }
            let binding = self.effective_order_binding(pending)?;
            let role = if pending.place.post_only {
                OrderLiquidityRoleV1::Maker
            } else if binding.maker_fees == binding.taker_fees {
                OrderLiquidityRoleV1::Taker
            } else {
                return invalid("ambiguous completion fee role");
            };
            let lots = self.demand_lots(
                pending,
                pending.reserve_price_ticks,
                role,
                binding.maximum_lots,
            )?;
            if lots <= 0 {
                return invalid("completion dust");
            }
            while self.account.applied.contains_key(&next)
                || self
                    .account
                    .source_applied
                    .range((next, 0)..=(next, u32::MAX))
                    .next()
                    .is_some()
            {
                next = next.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
            }
            if next >= (1 << 62) {
                return Err(FinancialErrorV1::Capacity);
            }
            let mut operation = fill_operation(
                &binding,
                role,
                &self.account.plan,
                pending.place.account,
                lots.checked_mul(i64::from(pending.place.side))
                    .ok_or(FinancialErrorV1::Overflow)?,
                pending.reserve_price_ticks,
                next,
                at,
            )?;
            operation.reservation = pending.reservation_id.map(|id| ReservationUseV1 {
                id,
                required_remainder: vec![],
            });
            request.commitments.push(RiskCommitmentV1 {
                commitment_id: pending.place.order_id,
                account: pending.place.account,
                operations: vec![operation],
                initial_charge: 0.,
                maintenance_charge: 0.,
            });
            next = next.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
        }
        let report = assess_risk_v1(&self.account, &request, &self.liquidity_ladder()?)?;
        let mut values = Vec::new();
        let mut rejected = 0;
        for path in &report.completion_paths {
            if path.rejection.is_some() {
                rejected += 1;
                continue;
            }
            let unit = path
                .snapshot
                .as_ref()
                .and_then(|s| s.units.iter().find(|u| u.account == state.spec.account))
                .ok_or(FinancialErrorV1::InvalidInput(
                    "missing completion snapshot",
                ))?;
            let delta = unit
                .factors
                .iter()
                .find(|f| f.factor_id == h.factor.factor_id)
                .and_then(|f| f.delta)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "unavailable completion factor",
                ))?;
            values.push(delta - h.target);
        }
        if values.is_empty() {
            return invalid("no feasible completion state");
        }
        Ok(PackageAdverseV1 {
            status: if rejected > 0 {
                "INFEASIBLE_COMPLETIONS_PRESENT"
            } else {
                "AVAILABLE_FROZEN_PRICE_FULL_FILL_ENVELOPE"
            },
            minimum: Some(values.iter().copied().fold(f64::INFINITY, f64::min)),
            maximum: Some(values.iter().copied().fold(f64::NEG_INFINITY, f64::max)),
            paths: report.completion_paths.len(),
            rejected,
        })
    }
}
