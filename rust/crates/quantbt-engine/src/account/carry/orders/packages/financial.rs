//! Financial legs use the existing carry action and its canonical feedback.
use super::*;
use crate::account::risk::{RiskRequestV1, assess_risk_v1};

impl CarrySessionV1 {
    pub(super) fn size_package_financial(
        &self,
        state: &mut PackageStateV1,
        node: &PackageLegV1,
        action: &mut CarryActionV1,
        reference_node: Option<u64>,
    ) -> FinancialResult<()> {
        if let Some(reference) = reference_node {
            let source = state
                .nodes
                .get(&reference)
                .ok_or(FinancialErrorV1::InvalidInput(
                    "missing financial reference node",
                ))?;
            if !matches!(source.disposition, "APPLIED" | "TERMINAL_PARTIAL") {
                return invalid("financial reference has not become available to package actor");
            }
            let actual_id =
                source
                    .event_ids
                    .last()
                    .copied()
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "financial reference has no actual event",
                    ))?;
            match action {
                CarryActionV1::ClaimPayment { claim, .. } => *claim = actual_id,
                CarryActionV1::RedeemAccept { request, .. }
                | CarryActionV1::RedeemPayment { request, .. }
                | CarryActionV1::RedeemCancel { request }
                | CarryActionV1::TransferCredit { request, .. }
                | CarryActionV1::TransferReturn { request, .. } => *request = actual_id,
                _ => return invalid("financial action has no supported reference field"),
            }
        }
        if let Some(resource) = &node.resource {
            let key = (resource.account, resource.currency);
            let mut budget = self.package_resource_budget(state, node)?;
            let PackageLegActionV1::Financial { fees, .. } = &node.action else {
                return invalid("financial sizing requires a financial node");
            };
            for fee in fees.iter().filter(|fee| fee.currency == key.1) {
                budget = budget
                    .checked_sub(fee.count.max(0))
                    .ok_or(FinancialErrorV1::Overflow)?
                    .max(0);
            }
            let count = match action {
                CarryActionV1::Repay {
                    account,
                    currency,
                    budget: count,
                    ..
                } if (*account, *currency) == key => count,
                CarryActionV1::TransferRequest {
                    from,
                    currency,
                    count,
                    ..
                } if (*from, *currency) == key => count,
                CarryActionV1::RedeemRequest {
                    account,
                    asset,
                    count,
                    ..
                } if (*account, *asset) == key => count,
                _ => {
                    return invalid(
                        "resource financial action must spend matching available currency",
                    );
                }
            };
            if *count <= 0 {
                return invalid("positive financial resource demand required");
            }
            *count = (*count).min(budget);
            if *count == 0 {
                let leg = state
                    .nodes
                    .get_mut(&node.node_id)
                    .ok_or(FinancialErrorV1::InvalidInput("missing financial node"))?;
                leg.disposition = "NO_NET_OUTPUT";
                leg.reason = Some("RESOURCE_EXHAUSTED_OR_DUST");
                return Ok(());
            }
        }
        let leg = state
            .nodes
            .get_mut(&node.node_id)
            .ok_or(FinancialErrorV1::InvalidInput("missing financial node"))?;
        if leg.attempts == 0 {
            leg.requested_count = financial_count(action);
        }
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_financial(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        node_id: u64,
        action: &CarryActionV1,
        fees: &[FinancialFeeV1],
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let package = order
            .packages
            .get(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown financial package"))?;
        let node = package
            .spec
            .nodes
            .iter()
            .find(|node| node.node_id == node_id)
            .ok_or(FinancialErrorV1::InvalidInput(
                "unknown package financial node",
            ))?
            .clone();
        if !matches!(node.action, PackageLegActionV1::Financial { .. }) || fees.len() > 16 {
            return invalid("package financial action/fee capacity");
        }
        let leg = &package.nodes[&node_id];
        if leg.event_ids.contains(&event.event_id) {
            return Ok(());
        }
        if leg.disposition != "FINANCIAL_PENDING"
            || self.economic.get(&event.event_id) != Some(event)
        {
            return invalid("unsubmitted package financial event");
        }
        self.package_financial_scope(action, package.spec.account)?;
        let native = package.spec.locus == AlgorithmLocusV1::Native;
        let received_at = event
            .available_at
            .checked_add(order.profile.feedback_latency_ns)
            .ok_or(FinancialErrorV1::Overflow)?;
        let risk = if matches!(action, CarryActionV1::Borrow { .. }) {
            Some(self.package_borrow_request(event.available_at)?)
        } else {
            None
        };
        let mut resource_state = package.clone();
        let resource_budget = if node.resource.is_some() {
            Some(self.package_resource_budget(&mut resource_state, &node)?)
        } else {
            None
        };
        let mut inner = event.clone();
        inner.action = action.clone();
        inner.fees = fees.to_vec();
        inner.received_at = received_at;
        let mut stage = self.checkpoint()?;
        let (mut disposition, mut reason) = ("APPLIED", None);
        match stage.process(&inner) {
            Ok(()) => {
                if stage.report.rejected > self.report.rejected {
                    disposition = "REJECTED_OR_UNFILLED";
                    reason = Some("CARRY_ACTION_REJECTED");
                } else if stage.report.shortfalls > self.report.shortfalls {
                    disposition = "TERMINAL_PARTIAL";
                    reason = Some("CARRY_CURRENCY_SHORTFALL");
                }
                if let Some(request) = &risk
                    && !self.package_borrow_admitted(&stage, request)?
                {
                    stage = self.checkpoint()?;
                    disposition = "REJECTED_OR_UNFILLED";
                    reason = Some("PACKAGE_BORROW_COLLATERAL_RISK");
                }
                if let (Some(resource), Some(budget)) = (&node.resource, resource_budget) {
                    let before = self.balance(resource.account, resource.currency)?.available;
                    let after = stage
                        .balance(resource.account, resource.currency)?
                        .available;
                    if (i128::from(before) - i128::from(after)).max(0) > i128::from(budget) {
                        return invalid("financial resource debit exceeds allocated net output");
                    }
                }
            }
            Err(error) => {
                reason = Some(match error {
                    FinancialErrorV1::InsufficientSpendable => "INSUFFICIENT_NATIVE_CURRENCY",
                    FinancialErrorV1::BorrowCapacity => "BORROW_CAPACITY",
                    FinancialErrorV1::InsufficientLiability => "INSUFFICIENT_LIABILITY",
                    error => return Err(error),
                });
                stage = self.checkpoint()?;
                disposition = "REJECTED_OR_UNFILLED";
            }
        }
        let package = stage
            .order_execution
            .as_mut()
            .expect("orders")
            .packages
            .get_mut(&id)
            .expect("validated package");
        let leg = package.nodes.get_mut(&node_id).expect("validated node");
        leg.event_ids.push(event.event_id);
        leg.physical_disposition = disposition;
        leg.physical_at = Some(event.available_at);
        if native {
            leg.disposition = disposition;
            leg.reason = reason;
        }
        package.trace(
            event.available_at,
            Some(node_id),
            None,
            "FINANCIAL_EFFECTIVE",
            financial_count(action),
            reason,
            self.retention == FinancialRetentionV1::Audit,
        );
        // process() already queued every canonical account report. Publish this
        // later marker only after their IDs, including for a zero-posting action.
        stage.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![(
                OrderActionV1::PackageFinancialFeedback {
                    package_id: id,
                    node_id,
                },
                EventTimesV1 {
                    economic: TimestampNs(event.economic_at),
                    available: TimestampNs(event.available_at),
                    received: TimestampNs(received_at),
                },
            )],
        )?;
        self.install_order_transaction(stage);
        Ok(())
    }

    pub(in crate::account::carry::orders) fn package_financial_feedback(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        node_id: u64,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let mut package = order
            .packages
            .get(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown financial package"))?
            .clone();
        let leg = package
            .nodes
            .get(&node_id)
            .ok_or(FinancialErrorV1::InvalidInput(
                "unknown package financial node",
            ))?;
        let source = event
            .causes
            .iter()
            .copied()
            .find(|id| leg.event_ids.contains(id))
            .ok_or(FinancialErrorV1::InvalidInput(
                "financial feedback without actual event",
            ))?;
        let physical = self
            .economic
            .get(&source)
            .ok_or(FinancialErrorV1::InvalidInput(
                "missing financial source event",
            ))?;
        if self.economic.get(&event.event_id) != Some(event)
            || event.received_at < physical.available_at
            || order
                .account_reports
                .values()
                .any(|report| report.report.source_event_id == source && !report.delivered)
        {
            return invalid("financial marker precedes its canonical account feedback");
        }
        self.sync_package_reports(&mut package, event.received_at)?;
        let leg = package.nodes.get_mut(&node_id).expect("validated node");
        if package.spec.locus == AlgorithmLocusV1::Client {
            leg.disposition = leg.physical_disposition;
            leg.reason = match leg.disposition {
                "REJECTED_OR_UNFILLED" => Some("CARRY_ACTION_REJECTED"),
                "TERMINAL_PARTIAL" => Some("CARRY_CURRENCY_SHORTFALL"),
                _ => None,
            };
        }
        package.trace(
            event.received_at,
            Some(node_id),
            None,
            "FINANCIAL_FEEDBACK",
            0,
            None,
            self.retention == FinancialRetentionV1::Audit,
        );
        self.order_execution
            .as_mut()
            .expect("orders")
            .packages
            .insert(id, package);
        Ok(())
    }

    fn package_financial_scope(
        &self,
        action: &CarryActionV1,
        account: AccountId,
    ) -> FinancialResult<()> {
        let owner = match action {
            CarryActionV1::Borrow { account, .. }
            | CarryActionV1::Accrue { account, .. }
            | CarryActionV1::Repay { account, .. }
            | CarryActionV1::Recall { account, .. }
            | CarryActionV1::RedeemRequest { account, .. } => *account,
            CarryActionV1::TransferRequest { from, .. } => *from,
            CarryActionV1::ClaimPayment { claim, .. } => {
                self.state
                    .claims
                    .get(claim)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown package claim"))?
                    .account
            }
            CarryActionV1::RedeemAccept { request, .. }
            | CarryActionV1::RedeemPayment { request, .. }
            | CarryActionV1::RedeemCancel { request } => {
                self.state
                    .redemptions
                    .get(request)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown package redemption"))?
                    .account
            }
            CarryActionV1::TransferCredit { request, .. }
            | CarryActionV1::TransferReturn { request, .. } => {
                self.account
                    .state()
                    .transfer_claims
                    .get(request)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown package transfer"))?
                    .from
            }
            _ => return invalid("unsupported package financial action"),
        };
        if owner != account {
            return invalid("package financial action crosses account ownership");
        }
        Ok(())
    }

    fn package_borrow_request(&self, at: i64) -> FinancialResult<RiskRequestV1> {
        let template = self
            .order_execution
            .as_ref()
            .and_then(|order| order.risk.as_deref())
            .ok_or(FinancialErrorV1::InvalidInput(
                "package borrowing requires configured account risk",
            ))?;
        if let Some(request) = self.package_live_risk_v2(template, at, true)? {
            return Ok(request);
        }
        let mut request = template.clone();
        let original_at = request.frame.as_of;
        if original_at > at {
            return invalid("package borrowing cannot rewind risk frontier");
        }
        request.frame.as_of = at;
        request.planner = None;
        for scenario in &mut request.scenarios {
            if scenario.frame.as_of != original_at {
                return invalid("package borrow scenario frontier");
            }
            scenario.frame.as_of = at;
        }
        for horizon in &mut request.horizons {
            *horizon = (*horizon).max(at);
        }
        request.horizons.dedup();
        Ok(request)
    }

    fn package_borrow_admitted(
        &self,
        stage: &Self,
        request: &RiskRequestV1,
    ) -> FinancialResult<bool> {
        let before = assess_risk_v1(&self.account, request, &self.liquidity_ladder()?)?;
        let after = assess_risk_v1(&stage.account, request, &stage.liquidity_ladder()?)?;
        if before.actual.flags.unavailable
            || after.actual.flags.unavailable
            || before.actual.units.len() != after.actual.units.len()
        {
            return invalid("package borrow collateral/profile unavailable");
        }
        for (a, b) in before.actual.units.iter().zip(&after.actual.units) {
            let (Some(ai), Some(bi), Some(am), Some(bm)) = (
                a.initial_shortfall,
                b.initial_shortfall,
                a.maintenance_shortfall,
                b.maintenance_shortfall,
            ) else {
                return invalid("package borrow margin unavailable");
            };
            if a.account != b.account || a.liquidity.len() != b.liquidity.len() {
                return invalid("package borrow risk identity mismatch");
            }
            if bi > ai || bm > am {
                return Ok(false);
            }
            for (x, y) in a.liquidity.iter().zip(&b.liquidity) {
                if (x.account, x.currency, x.horizon) != (y.account, y.currency, y.horizon) {
                    return invalid("package borrow liquidity identity mismatch");
                }
                if x.shortfall_count == 0 && y.shortfall_count > 0 {
                    return Ok(false);
                }
            }
        }
        Ok(true)
    }
}

fn financial_count(action: &CarryActionV1) -> i64 {
    match action {
        CarryActionV1::Borrow { count, .. }
        | CarryActionV1::TransferRequest { count, .. }
        | CarryActionV1::TransferCredit { count, .. }
        | CarryActionV1::TransferReturn { count, .. }
        | CarryActionV1::ClaimPayment { count, .. }
        | CarryActionV1::RedeemRequest { count, .. } => *count,
        CarryActionV1::Repay { budget, .. } => *budget,
        CarryActionV1::RedeemAccept { input_count, .. } => *input_count,
        CarryActionV1::RedeemPayment { output_count, .. } => *output_count,
        _ => 0,
    }
}
