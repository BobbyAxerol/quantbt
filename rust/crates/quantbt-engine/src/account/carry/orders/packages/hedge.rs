use super::*;
use crate::account::products::{residual::*, risk::*};

impl CarrySessionV1 {
    pub(super) fn package_known_account(&self) -> FinancialResult<FinancialObservedViewV1> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let snapshot = order
            .received
            .valuation_snapshot(&order.received_opening, &self.account.plan)?;
        FinancialObservedViewV1::new(self.account.plan.clone(), snapshot, order.received.as_of)
    }

    pub(super) fn package_factor_delta(
        &self,
        state: &PackageStateV1,
        at: i64,
        native: bool,
    ) -> FinancialResult<Option<f64>> {
        let h = state
            .spec
            .hedge
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("missing hedge"))?;
        let order = self.order_execution.as_ref().expect("orders");
        let mut frame = if native {
            if let Some(template) = order.risk.as_deref() {
                self.package_live_risk_v2(template, at, true)?
                    .map_or_else(|| template.frame.clone(), |request| request.frame)
            } else {
                self.frame.clone()
            }
        } else {
            order
                .package_client_frame
                .clone()
                .ok_or(FinancialErrorV1::InvalidInput(
                    "missing received risk frame",
                ))?
        };
        // The mandate derivatives are explicitly in the risk numeraire; display
        // valuation is never silently substituted or used to fit a new factor.
        if frame.reporting_currency != h.risk_currency {
            return invalid("hedge factor/risk numeraire mismatch");
        }
        frame.as_of = at;
        let request = ProductRiskRequestV1 {
            factors: vec![h.factor.clone()],
            scenarios: vec![],
        };
        let result = if native {
            evaluate_account_product_risk_v1(&self.account, &frame, &request, state.spec.account)?
        } else {
            let view = match self.package_known_account() {
                Ok(view) => view,
                Err(FinancialErrorV1::InvalidInput(
                    "received valuation numerical uncertainty"
                    | "incomplete received economic projection",
                ))
                | Err(FinancialErrorV1::Overflow) => return Ok(None),
                Err(error) => return Err(error),
            };
            view.factor_risk(&frame, &request, state.spec.account)?
        };
        Ok(result.factors.first().and_then(|r| r.delta))
    }

    pub(super) fn package_hedge_commands(
        &self,
        state: &mut PackageStateV1,
        at: i64,
    ) -> FinancialResult<Vec<OrderCommandV1>> {
        let h = state.spec.hedge.clone().expect("hedge mandate");
        let native = state.spec.locus == AlgorithmLocusV1::Native;
        let delta = self.package_factor_delta(state, at, native)?;
        state.actual_residual = delta.map(|d| d - h.target);
        let Some(delta) = delta else {
            state.reason = Some("HEDGE_RISK_UNAVAILABLE");
            state.projected_residual = None;
            return Ok(vec![]);
        };
        let node = state
            .spec
            .nodes
            .iter()
            .find(|n| n.node_id == h.node_id)
            .expect("validated hedge node")
            .clone();
        let PackageLegActionV1::Trade(template) = &node.action else {
            return invalid("hedge trade template");
        };
        let OrderCommandKindV1::Place(place) = &template.kind else {
            return invalid("hedge place template");
        };
        let row = state.nodes.get(&h.node_id).expect("node");
        let order = self.order_execution.as_ref().expect("orders");
        let mut working = 0_i64;
        for id in &row.orders {
            let mut one = PackageLegStateV1::default();
            one.orders.push(*id);
            let counts = self.package_order_counts(&one, native)?;
            let side = order
                .commands
                .values()
                .find_map(|c| match &c.command.kind {
                    OrderCommandKindV1::Place(p) if p.order_id == *id => Some(p.side),
                    _ => None,
                })
                .ok_or(FinancialErrorV1::InvalidInput("missing hedge submission"))?;
            working = working
                .checked_add(
                    counts
                        .2
                        .checked_mul(i64::from(side))
                        .ok_or(FinancialErrorV1::Overflow)?,
                )
                .ok_or(FinancialErrorV1::Overflow)?;
        }
        let projected = delta + (working as f64) * h.exposure_per_lot - h.target;
        if !projected.is_finite() {
            return Err(FinancialErrorV1::Overflow);
        }
        state.projected_residual = Some(projected);
        let need = h.target - delta;
        // Opposite or now excessive commitments must first become cancel-effective.
        if working != 0
            && (need.signum() != ((working as f64) * h.exposure_per_lot).signum()
                || ((working as f64) * h.exposure_per_lot).abs() > need.abs() + h.tolerance)
        {
            return self.package_node_cancels(state, &node, at);
        }
        if projected.abs() <= h.tolerance
            || state.steps >= state.spec.maximum_steps
            || row.attempts >= state.spec.maximum_attempts
        {
            return Ok(vec![]);
        }
        let binding = &order.bindings[&place.symbol];
        let count = crate::orders::packages_v1::math::floor_signed_lots(
            -projected,
            h.exposure_per_lot,
            h.maximum_lots.min(binding.maximum_lots),
        )?;
        if count == 0 {
            state.reason = Some("HEDGE_LOT_DUST");
            return Ok(vec![]);
        }
        let mut command = template.clone();
        let mut p = place.clone();
        p.side = if count > 0 { 1 } else { -1 };
        p.demand = OrderDemandV1::Lots(count.abs());
        p.order_id = p
            .order_id
            .checked_add(row.attempts as u64)
            .ok_or(FinancialErrorV1::Overflow)?;
        command.command_id = command
            .command_id
            .checked_add(row.attempts as u64)
            .ok_or(FinancialErrorV1::Overflow)?;
        command.kind = OrderCommandKindV1::Place(p.clone());
        let row = state.nodes.get_mut(&h.node_id).expect("node");
        row.attempts += 1;
        row.requested_count = row
            .requested_count
            .checked_add(count.abs())
            .ok_or(FinancialErrorV1::Overflow)?;
        row.orders.push(p.order_id);
        row.disposition = "WORKING";
        row.last_at = Some(at);
        state.steps += 1;
        state.trace(
            at,
            Some(h.node_id),
            Some(p.order_id),
            "HEDGE_REQUEST",
            count,
            None,
            self.retention == FinancialRetentionV1::Audit,
        );
        Ok(vec![command])
    }

    pub(super) fn observe_package_physical(&mut self, at: i64) -> FinancialResult<()> {
        let Some(order) = &self.order_execution else {
            return Ok(());
        };
        let states: Vec<_> = order
            .packages
            .values()
            .filter(|s| s.spec.hedge.is_some() && s.spec.starts_at <= at)
            .cloned()
            .collect();
        for mut state in states {
            let delta = self.package_factor_delta(&state, at, true)?;
            let h = state.spec.hedge.as_ref().expect("hedge");
            let identity = ResidualIdentityV1 {
                account: state.spec.account,
                factor_id: h.factor.factor_id,
                factor_unit: h.factor.unit,
                risk_currency: h.risk_currency,
            };
            if state.residual.is_none() {
                state.residual = Some(ResidualAccumulatorV1::new(identity)?);
            }
            if let Some(end) = state.physical_valid_until.filter(|end| {
                *end <= at && state.physical_observed_at.is_some_and(|last| last < *end)
            }) {
                state.residual.as_mut().expect("residual").observe(
                    identity,
                    ResidualObservationV1 {
                        economic_at: end,
                        actual_delta: None,
                        target: h.target,
                        tolerance: h.tolerance,
                    },
                )?;
            }
            state.residual.as_mut().expect("residual").observe(
                identity,
                ResidualObservationV1 {
                    economic_at: at,
                    actual_delta: delta,
                    target: h.target,
                    tolerance: h.tolerance,
                },
            )?;
            state.physical_actual_residual = delta.map(|d| d - h.target);
            state.physical_observed_at = Some(at);
            state.physical_valid_until = if delta.is_some() {
                Some(self.package_factor_valid_until(&state, at)?)
            } else {
                None
            };
            self.order_execution
                .as_mut()
                .expect("orders")
                .packages
                .insert(state.spec.package_id, state);
        }
        Ok(())
    }
    fn package_factor_valid_until(&self, state: &PackageStateV1, at: i64) -> FinancialResult<i64> {
        let h = state.spec.hedge.as_ref().expect("hedge");
        let order = self.order_execution.as_ref().expect("orders");
        let frame = if let Some(template) = order.risk.as_deref() {
            self.package_live_risk_v2(template, at, true)?
                .map_or_else(|| template.frame.clone(), |request| request.frame)
        } else {
            self.frame.clone()
        };
        let mut end = i128::from(h.factor.economic_at) + i128::from(h.factor.maximum_age_ns) + 1;
        let mut price = |p: Option<FinancialPriceV1>| -> FinancialResult<()> {
            let p = p.ok_or(FinancialErrorV1::InvalidInput(
                "missing priced residual witness",
            ))?;
            end = end.min(i128::from(p.economic_at) + i128::from(p.maximum_age_ns) + 1);
            Ok(())
        };
        for (&(account, currency), b) in &self.account.state().balances {
            if account != state.spec.account {
                continue;
            }
            let net = i128::from(b.available)
                + i128::from(b.reserved)
                + i128::from(b.locked)
                + i128::from(b.receivable)
                - i128::from(b.principal)
                - i128::from(b.interest)
                - i128::from(b.payable);
            if net != 0 {
                price(frame.fx_to_reporting[currency.0 as usize])?;
            }
        }
        for (&(account, instrument), p) in &self.account.state().positions {
            if account == state.spec.account && p.lots != 0 {
                price(frame.instrument_marks[instrument.0 as usize])?;
                price(
                    frame.fx_to_reporting[self.account.plan.instruments[instrument.0 as usize]
                        .settlement
                        .0 as usize],
                )?;
            }
        }
        Ok(end.clamp(i128::from(i64::MIN), i128::from(i64::MAX)) as i64)
    }
}
