use super::*;

impl CarrySessionV1 {
    pub(super) fn sync_package_reports(
        &self,
        state: &mut PackageStateV1,
        at: i64,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let native = state.spec.locus == AlgorithmLocusV1::Native;
        for node in state.nodes.values_mut() {
            for (&id, pending) in &order.reports {
                if !node.orders.contains(&pending.report.order_id)
                    || (!native && !pending.delivered)
                    || !node.received_reports.insert(id)
                {
                    continue;
                }
                for delta in &pending.effects.balances {
                    let value = node.net_outputs.entry(delta.key).or_default();
                    *value = value
                        .checked_add(
                            i128::from(delta.after.available) - i128::from(delta.before.available),
                        )
                        .ok_or(FinancialErrorV1::Overflow)?;
                }
            }
            for (&id, pending) in &order.account_reports {
                if !node.event_ids.contains(&pending.report.source_event_id)
                    || (!native && !pending.delivered)
                    || !node.received_account_reports.insert(id)
                {
                    continue;
                }
                for delta in &pending.effects.balances {
                    let value = node.net_outputs.entry(delta.key).or_default();
                    *value = value
                        .checked_add(
                            i128::from(delta.after.available) - i128::from(delta.before.available),
                        )
                        .ok_or(FinancialErrorV1::Overflow)?;
                }
            }
            if !node.orders.is_empty() {
                let views = self.package_order_counts(node, native)?;
                if views.3 {
                    node.disposition =
                        if views.1 >= node.requested_count && node.requested_count > 0 {
                            "FILLED"
                        } else if views.1 > 0 {
                            "TERMINAL_PARTIAL"
                        } else {
                            "REJECTED_OR_UNFILLED"
                        };
                } else {
                    node.disposition = "WORKING";
                }
            }
        }
        state.actor_at = Some(at);
        Ok(())
    }

    /// (gross lots, filled demand, live commitment, all terminal), from one actor.
    pub(super) fn package_order_counts(
        &self,
        node: &PackageLegStateV1,
        native: bool,
    ) -> FinancialResult<(i64, i64, i64, bool)> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let mut lots = 0_i64;
        let mut filled = 0_i64;
        let mut live = 0_i64;
        let mut terminal = true;
        for id in &node.orders {
            if native {
                if let Some(row) = order
                    .aliases
                    .resolve(*id as i64)
                    .and_then(|h| order.orders.get(h))
                {
                    let q = row.lifecycle.quantities();
                    lots = lots
                        .checked_add(row.actual_fill_lots)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    filled = filled
                        .checked_add(
                            i64::try_from(q.filled).map_err(|_| FinancialErrorV1::Overflow)?,
                        )
                        .ok_or(FinancialErrorV1::Overflow)?;
                    let count = q
                        .working
                        .checked_add(q.pending_submission)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    live = live
                        .checked_add(i64::try_from(count).map_err(|_| FinancialErrorV1::Overflow)?)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    terminal &= count == 0;
                } else {
                    terminal = false;
                }
            } else {
                let view = order
                    .received_reports_snapshot()
                    .into_iter()
                    .filter(|r| r.order_id == *id && r.known_quantities.is_some())
                    .max_by_key(|r| (r.available_at, r.report_id));
                if let Some(row) = view {
                    let q = row.known_quantities.expect("filtered known quantities");
                    lots = lots
                        .checked_add(q.actual_fill_lots)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    filled = filled
                        .checked_add(q.filled_count)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    live = live
                        .checked_add(q.working_count)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    terminal &= q.working_count == 0
                        && matches!(
                            row.kind,
                            OrderReportKindV1::Rejected
                                | OrderReportKindV1::Canceled
                                | OrderReportKindV1::Expired
                                | OrderReportKindV1::Filled
                                | OrderReportKindV1::Reconciled
                                | OrderReportKindV1::Corrected
                        );
                } else {
                    terminal = false;
                    for submitted in order.commands.values() {
                        if let OrderCommandKindV1::Place(p) = &submitted.command.kind {
                            if p.order_id == *id {
                                live = live
                                    .checked_add(match p.demand {
                                        OrderDemandV1::Lots(n)
                                        | OrderDemandV1::Quote { count: n, .. } => n,
                                    })
                                    .ok_or(FinancialErrorV1::Overflow)?;
                                break;
                            }
                        }
                    }
                }
            }
        }
        Ok((lots, filled, live, terminal))
    }
}
