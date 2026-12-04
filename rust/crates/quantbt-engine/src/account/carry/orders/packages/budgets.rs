//! Read the same committed fills and physical reservation journal at admission.
use super::*;

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn package_cash_budget_refusal(
        &self,
        proposed: &NativeOrderV1,
        preview: &FinancialPreviewV1,
    ) -> FinancialResult<Option<&'static str>> {
        let Some(event) = self.economic.get(&PACKAGE_SETUP_EVENT_ID) else {
            return Ok(None);
        };
        let CarryActionV1::Order(OrderActionV1::ConfigurePackagesBudgeted { budgets, .. }) =
            &event.action
        else {
            return Ok(None);
        };
        let Some(reservation_id) = proposed.reservation_id else {
            return Ok(None);
        };
        let projection = preview
            .projected_reservation(&self.account, reservation_id)?
            .ok_or(FinancialErrorV1::InvalidReservation)?;
        let orders = self.order_execution.as_ref().expect("order owner");
        let live = &self.account.state().reservations;
        let candidate = proposed.place.order_id;
        for budget in budgets
            .iter()
            .filter(|budget| budget.account == proposed.place.account)
        {
            let proposed_count = held_count(&projection, budget.currency);
            if proposed_count == 0 {
                continue;
            }
            let mut members = BTreeSet::new();
            for id in &budget.package_ids {
                let package = orders
                    .packages
                    .get(id)
                    .ok_or(FinancialErrorV1::InvalidInput(
                        "package cash budget requires configured packages",
                    ))?;
                members.extend(
                    package
                        .nodes
                        .values()
                        .flat_map(|node| node.orders.iter().copied()),
                );
            }
            if !members.contains(&candidate) {
                continue;
            }
            let mut held = proposed_count;
            let mut spent = 0i128;
            for id in members {
                if id != candidate {
                    let reservation = orders
                        .aliases
                        .resolve(id as i64)
                        .and_then(|handle| orders.orders.get(handle))
                        .and_then(|order| order.reservation_id)
                        .and_then(|id| live.get(&id));
                    if let Some(reservation) = reservation {
                        held += held_count(reservation, budget.currency);
                    }
                }
                for report_id in orders.report_ids_by_order.get(&id).into_iter().flatten() {
                    let report = &orders.reports[report_id];
                    if report.report.kind == OrderReportKindV1::Filled {
                        for delta in &report.effects.balances {
                            if delta.key == (budget.account, budget.currency) {
                                spent += cash(delta.before) - cash(delta.after);
                            }
                        }
                    }
                }
            }
            if spent.max(0) + held > i128::from(budget.maximum_count) {
                return Ok(Some("PACKAGE_INTERNAL_CASH_LIMIT"));
            }
        }
        Ok(None)
    }
}

fn held_count(reservation: &FinancialReservationV1, currency: CurrencyId) -> i128 {
    reservation
        .remaining
        .iter()
        .filter(|row| row.currency == currency)
        .map(|row| i128::from(row.count))
        .sum()
}

fn cash(balance: NativeBalanceV1) -> i128 {
    i128::from(balance.available) + i128::from(balance.reserved)
}
