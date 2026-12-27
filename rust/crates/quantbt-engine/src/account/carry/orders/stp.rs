//! Account groups and cancellations for explicitly synthetic depth. Own
//! orders stay in the order arena, separate from the external book.
use super::algorithm_guards::{PROTECTION_UNDER_STP, protective};
use super::depth_fills::{DepthDebit, DepthFillPolicy};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::*},
};
use quantbt_domain::ids::{AccountId, OrderHandle};

const CANCEL_TAKER: &str = "STP_CANCEL_TAKER";
const CANCEL_MAKER: &str = "STP_CANCEL_MAKER";
const CANCEL_BOTH: &str = "STP_CANCEL_BOTH";

fn account_mode(
    accounts: &[SyntheticStpAccountV1],
    account: AccountId,
) -> Option<SyntheticStpAccountV1> {
    accounts
        .binary_search_by_key(&account, |row| row.account)
        .ok()
        .map(|index| accounts[index])
}

impl CarrySessionV1 {
    pub(super) fn synthetic_stp_accounts(&self) -> Option<&[SyntheticStpAccountV1]> {
        match &self.economic.get(&LIQUIDITY_SETUP_EVENT_ID)?.action {
            CarryActionV1::Order(OrderActionV1::ConfigureSyntheticDepthStp {
                accounts, ..
            }) => Some(accounts),
            _ => None,
        }
    }

    pub(super) fn validate_synthetic_depth_stp(
        &self,
        event_id: u64,
        liquidity: &LiquiditySpecV1,
        accounts: &[SyntheticStpAccountV1],
    ) -> FinancialResult<()> {
        if event_id != LIQUIDITY_SETUP_EVENT_ID
            || liquidity.fidelity != LiquidityFidelityV1::Synthetic
            || accounts.is_empty()
            || accounts.len() > 256
            || accounts.len() != self.account.plan.accounts.len()
            || accounts
                .windows(2)
                .any(|pair| pair[0].account >= pair[1].account)
            || self
                .account
                .plan
                .accounts
                .iter()
                .any(|&id| account_mode(accounts, id).is_none())
        {
            return Err(FinancialErrorV1::InvalidInput(
                "synthetic depth STP account scope",
            ));
        }
        if self
            .order_execution
            .as_ref()
            .is_some_and(|owner| owner.algorithms.values().any(|s| protective(s.spec())))
        {
            return Err(FinancialErrorV1::InvalidInput(PROTECTION_UNDER_STP));
        }
        for row in self.economic.values() {
            match &row.action {
                CarryActionV1::Order(OrderActionV1::ConfigureFees { .. }) => {
                    return Err(FinancialErrorV1::InvalidInput(
                        "synthetic depth STP requires fixed fees",
                    ));
                }
                CarryActionV1::Order(
                    OrderActionV1::ConfigurePackages(specs)
                    | OrderActionV1::ConfigurePackagesControlled { specs, .. }
                    | OrderActionV1::ConfigurePackagesBudgeted { specs, .. },
                ) if specs.iter().any(|plan| plan.policy.uses_atomic_execution()) => {
                    return Err(FinancialErrorV1::InvalidInput(
                        "synthetic depth STP cannot combine with atomic package matching",
                    ));
                }
                _ => {}
            }
        }
        Ok(())
    }

    pub(super) fn synthetic_stp_admission_rejection(
        &self,
        order: &NativeOrderV1,
        kind: OrderInstrumentKindV1,
    ) -> Option<&'static str> {
        let scoped = account_mode(self.synthetic_stp_accounts()?, order.place.account)?;
        let package_position_close = order.place.reduce_only
            && matches!(kind, OrderInstrumentKindV1::Position { .. })
            && self.order_execution.as_ref().is_some_and(|owner| {
                owner.packages.values().any(|package| {
                    package
                        .nodes
                        .values()
                        .any(|node| node.orders.contains(&order.place.order_id))
                })
            });
        if (order.place.reduce_only && !package_position_close)
            || !matches!(order.place.demand, OrderDemandV1::Lots(_))
        {
            return Some("STP_POLICY_REQUIRES_ORDINARY_LOTS");
        }
        if scoped.mode == SyntheticStpModeV1::CancelBoth
            && order.place.tif == OrderTimeInForceV1::Fok
        {
            return Some("STP_CANCEL_BOTH_FOK_UNSUPPORTED");
        }
        None
    }

    pub(super) fn synthetic_stp_crosses_maker(&self, order: &NativeOrderV1) -> bool {
        let Some(accounts) = self.synthetic_stp_accounts() else {
            return false;
        };
        let Some(scope) = account_mode(accounts, order.place.account) else {
            return false;
        };
        // Admission precedes assignment of the new priority. The current
        // sequence can still refer to submission or the pre-amend revision.
        // Check the opposite resting orders at the actual arrival.
        self.crossing_synthetic_stp_makers(order, accounts, scope.group, None)
            .next()
            .is_some()
    }

    fn crossing_synthetic_stp_makers<'a>(
        &'a self,
        order: &'a NativeOrderV1,
        accounts: &'a [SyntheticStpAccountV1],
        group: u64,
        before_sequence: Option<u64>,
    ) -> impl Iterator<Item = (i64, u64, u64)> + 'a {
        let state = self.order_execution.as_ref().expect("orders");
        state
            .indexes
            .active_priority_iter()
            .filter_map(move |handle| {
                let maker = state.orders.get(handle)?;
                let outside_priority = match before_sequence {
                    Some(limit) => maker.sequence >= limit,
                    // A pending immediate order cannot rest, even if its
                    // matching event is still queued at this timestamp.
                    None => matches!(
                        maker.place.tif,
                        OrderTimeInForceV1::Ioc | OrderTimeInForceV1::Fok
                    ),
                };
                if maker.place.symbol != order.place.symbol
                    || maker.place.side != -order.place.side
                    || outside_priority
                    || !maker.lifecycle.lifecycle().is_working()
                    || account_mode(accounts, maker.place.account)?.group != group
                {
                    return None;
                }
                let OrderStyleV1::Limit { price_ticks } = maker.place.style else {
                    return None;
                };
                let price = i64::from(order.place.side) * price_ticks;
                if matches!(order.place.style, OrderStyleV1::Limit { price_ticks }
                if price > i64::from(order.place.side) * price_ticks)
                {
                    return None;
                }
                Some((price, maker.sequence, maker.place.order_id))
            })
    }

    /// Returns true when this order was handled at an own-maker price boundary.
    pub(super) fn match_synthetic_stp(
        &mut self,
        event: &CarryEventV1,
        handle: OrderHandle,
        order: &NativeOrderV1,
        levels: &[BookLevelV1],
    ) -> FinancialResult<bool> {
        let Some(accounts) = self.synthetic_stp_accounts() else {
            return Ok(false);
        };
        let scope = account_mode(accounts, order.place.account).ok_or(
            FinancialErrorV1::InvalidInput("synthetic STP taker account"),
        )?;
        let mut makers: Vec<_> = self
            .crossing_synthetic_stp_makers(order, accounts, scope.group, Some(order.sequence))
            .collect();
        if makers.is_empty() {
            return Ok(false);
        }
        makers.sort_unstable();

        let binding = self.order_binding(order)?;
        let math = crate::orders::execution_v1::financial::fill_math(
            binding,
            OrderLiquidityRoleV1::Taker,
            order.place.side,
            &self.account.plan,
        )?;
        let mut remaining = i64::try_from(order.lifecycle.quantities().leaves)
            .map_err(|_| FinancialErrorV1::Overflow)?;
        let fok = order.place.tif == OrderTimeInForceV1::Fok;
        if order.place.reduce_only {
            let capacity = self.reducible_order_lots(order)?.min(binding.maximum_lots);
            if capacity == 0 || (fok && capacity < remaining) {
                // The normal depth path handles the terminal remainder. An
                // impossible close must leave the own maker untouched.
                return Ok(false);
            }
            remaining = remaining.min(capacity);
        }
        let mut prefix = 0;
        let mut reached = Vec::new();
        for (price, _, id) in makers {
            while let Some(level) = levels
                .get(prefix)
                .filter(|row| i64::from(order.place.side) * row.price_ticks < price)
            {
                let step =
                    math.exact_lot_multiple(binding.price_quantum.amount(level.price_ticks)?)?;
                remaining -= remaining.min(level.lots) / step * step;
                if remaining == 0 {
                    break;
                }
                prefix += 1;
            }
            if remaining == 0 {
                break;
            }
            reached.push(id);
            if scope.mode != SyntheticStpModeV1::CancelMaker {
                break;
            }
        }
        if reached.is_empty() {
            return Ok(false);
        }
        let role = OrderLiquidityRoleV1::Taker;
        let taker = order.place.order_id;
        match scope.mode {
            SyntheticStpModeV1::CancelTaker if fok => {
                self.terminate_order(event, taker, CANCEL_TAKER)?
            }
            SyntheticStpModeV1::CancelTaker => {
                self.fill_depth_order_with_remainder(
                    event,
                    handle,
                    order.clone(),
                    &levels[..prefix],
                    role,
                    DepthFillPolicy {
                        debit: DepthDebit::Book,
                        cancel_remainder: Some(CANCEL_TAKER),
                    },
                )?;
            }
            SyntheticStpModeV1::CancelBoth => {
                let mut stage = self.checkpoint()?;
                let filled = stage.fill_depth_order_with_remainder(
                    event,
                    handle,
                    order.clone(),
                    &levels[..prefix],
                    role,
                    DepthFillPolicy {
                        debit: DepthDebit::Book,
                        cancel_remainder: Some(CANCEL_BOTH),
                    },
                )?;
                // A depth-risk or funds rejection does not authorize the maker cancellation.
                let reached_boundary = filled || stage.last_stp_reason(taker) == Some(CANCEL_BOTH);
                if reached_boundary {
                    stage.terminate_order(event, reached[0], CANCEL_BOTH)?;
                }
                self.install_order_transaction(stage);
            }
            SyntheticStpModeV1::CancelMaker => {
                let mut stage = self.checkpoint()?;
                for id in reached {
                    stage.terminate_order(event, id, CANCEL_MAKER)?;
                }
                let filled =
                    stage.fill_depth_order(event, handle, order.clone(), levels, role, true)?;
                let reason = stage.last_stp_reason(taker);
                if !filled
                    && (fok || reason.is_some_and(|reason| reason != "NO_TRADABLE_REMAINDER"))
                {
                    // Abandon both the preview consumption and maker releases.
                    self.terminate_order(
                        event,
                        taker,
                        reason.unwrap_or("FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"),
                    )?;
                } else {
                    let (_, next) = stage.order_snapshot(taker)?;
                    stage.rest_liquidity_order(event, &next)?;
                    self.install_order_transaction(stage);
                }
            }
        }
        Ok(true)
    }

    fn last_stp_reason(&self, order_id: u64) -> Option<&'static str> {
        let state = self.order_execution()?;
        let id = state.report_ids_by_order.get(&order_id)?.last()?;
        state.order_report(*id)?.reason
    }
}
