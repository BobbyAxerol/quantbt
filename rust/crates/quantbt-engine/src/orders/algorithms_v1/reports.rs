use super::{protection::refused_remainder, state::ExitFamily, validation::*, *};
use crate::account::native_currency::{FinancialErrorV1 as Error, FinancialResult};
use crate::orders::execution_v1::*;

impl AlgorithmStateV1 {
    pub(super) fn apply_report(
        &mut self,
        report: &OrderReportV1,
        evaluate_cached_price: bool,
    ) -> FinancialResult<()> {
        let bound = (self.spec.maximum_actions * 16).min(MAXIMUM_ALGORITHM_REPORTS_V1);
        if self.reports.len() >= bound || report.fees.len() > 16 {
            return Err(Error::Capacity);
        }
        let index = self
            .children
            .iter()
            .position(|child| child.place.order_id == report.order_id)
            .ok_or(Error::InvalidInput("algorithm unknown child report"))?;
        let child = &self.children[index];
        let place_rejection = report.kind == OrderReportKindV1::Rejected
            && child.pending.as_ref().is_some_and(|pending| {
                pending.kind == AlgorithmPendingV1::Submit
                    && pending.command_id == report.command_id
            })
            && report.accepted_count == 0
            && report.filled_count == 0
            && report.working_count == 0
            && report.actual_fill_lots == 0
            && (report.terminal_unfilled_count == count(child.place.demand)
                || report.terminal_unfilled_count == 0);
        let retained_rejection = child.terminal
            && child.accepted == 0
            && child.filled == 0
            && child.lots == 0
            && child.working == 0
            && child
                .last_report_key
                .and_then(|(_, id)| self.reports.get(&id))
                .is_some_and(|known| {
                    known.order_id == report.order_id
                        && known.kind == OrderReportKindV1::Rejected
                        && known.accepted_count == 0
                        && known.filled_count == 0
                        && known.working_count == 0
                        && known.actual_fill_lots == 0
                        && known.terminal_unfilled_count == report.terminal_unfilled_count
                })
            && report.kind == OrderReportKindV1::Rejected
            && report.accepted_count == 0
            && report.filled_count == 0
            && report.working_count == 0
            && report.actual_fill_lots == 0
            && report.terminal_unfilled_count == count(child.place.demand);
        if report
            .task_id
            .is_some_and(|value| value != self.spec.template.task_id)
            || report
                .symbol
                .is_some_and(|value| value != self.spec.template.symbol)
            || report
                .account
                .is_some_and(|value| value != self.spec.template.account)
            || report.side.is_some_and(|value| value != child.place.side)
            || report.available_at < report.economic_at
            || report.received_at < report.available_at
        {
            return Err(Error::InvalidInput("algorithm report identity/times"));
        }
        if [
            report.accepted_count,
            report.filled_count,
            report.working_count,
            report.terminal_unfilled_count,
            report.actual_fill_lots,
        ]
        .iter()
        .any(|value| *value < 0)
            || (!(place_rejection || retained_rejection)
                && i128::from(report.filled_count)
                    + i128::from(report.working_count)
                    + i128::from(report.terminal_unfilled_count)
                    != i128::from(report.accepted_count))
            || report.accepted_count > count(child.place.demand)
            || (matches!(child.place.demand, OrderDemandV1::Lots(_))
                && report.filled_count != report.actual_fill_lots)
        {
            return Err(Error::InvalidInput("algorithm canonical quantity snapshot"));
        }
        let issued = self
            .commands
            .iter()
            .find(|cmd| cmd.command_id == report.command_id);
        let command_known = issued.is_some_and(|command| {
            match &command.kind {
                OrderCommandKindV1::Place(place) => {
                    place.order_id == report.order_id && report.kind != OrderReportKindV1::Amended
                }
                OrderCommandKindV1::Cancel { order_id } => {
                    *order_id == report.order_id && report.kind != OrderReportKindV1::Amended
                }
                // A terminal fill may have retired the pending command before its ACK.
                OrderCommandKindV1::Amend {
                    order_id,
                    revision_id,
                    ..
                } => {
                    *order_id == report.order_id
                        && (report.kind != OrderReportKindV1::Amended
                            || *revision_id == report.revision_id)
                }
            }
        });
        let external_cancel_known = self.external_cancels.get(&report.command_id)
            == Some(&report.order_id)
            && matches!(
                report.kind,
                OrderReportKindV1::CancelPending
                    | OrderReportKindV1::Canceled
                    | OrderReportKindV1::Rejected
                    | OrderReportKindV1::Filled
                    | OrderReportKindV1::Corrected
                    | OrderReportKindV1::Reconciled
                    | OrderReportKindV1::Expired
            );
        if !command_known && !external_cancel_known {
            return Err(Error::InvalidInput("algorithm report command identity"));
        }
        if matches!(
            self.spec.policy,
            AlgorithmPolicyV1::Chase { .. } | AlgorithmPolicyV1::Slicing { .. }
        ) {
            self.validate_entry_response(issued.map(|cmd| &cmd.kind), child, report)?;
        }
        let supplied_at = self.actor_at(report);
        let at = supplied_at.max(self.frontier.unwrap_or(supplied_at));
        self.advance(at)?;
        if self.children[index].role == AlgorithmChildRoleV1::Entry
            && let Some(basis) = &mut self.fill_bracket
        {
            basis.observe_entry_report(report)?;
        }
        self.apply_child_report(index, report, at)?;
        self.reports.insert(report.report_id, report.clone());
        self.push_trace(
            at,
            Some(report.order_id),
            AlgorithmTraceKindV1::Report {
                report_id: report.report_id,
                kind: report.kind,
            },
        );
        self.reconcile_fill_bracket(at)?;
        self.reconcile_protection_activation(at)?;
        self.reconcile_protection_rearm(at)?;
        if evaluate_cached_price {
            self.evaluate_known_protection(at)?;
        }
        let (filled, _, committed) = self.entry_totals()?;
        if i128::from(filled) + i128::from(committed) > i128::from(count(self.spec.template.demand))
        {
            self.stop(
                "KNOWN_TARGET_OVERRUN",
                AlgorithmCancelCauseV1::ProtectionCorrection,
                at,
            );
        }
        let (_, entry_lots, _) = self.entry_totals()?;
        let (exit_lots, exit_commitment) = self.exit_totals()?;
        let open_lots = self.known_right(entry_lots, exit_lots);
        // A modeled stop may never receive another price or decision wake.
        // Report the stranded position on the terminal admission receipt.
        // Elsewhere the wake of this receipt decides, with the rules it knows.
        if !evaluate_cached_price
            && let Some(reason) = refused_remainder(report.reason)
            && place_rejection
            && self.children[index].role == AlgorithmChildRoleV1::Stop
            && self.children.iter().all(|child| child.terminal)
            && open_lots > 0
            && self.children[index].place.demand == OrderDemandV1::Lots(open_lots)
        {
            self.stop(reason, AlgorithmCancelCauseV1::ProtectionCorrection, at);
        }
        if protective(&self.spec.policy)
            && i128::from(exit_lots) + i128::from(exit_commitment) > i128::from(entry_lots)
        {
            // An authoritative correction cannot be undone here. Preserve it,
            // stop creating exits, and ask the owner to cancel excess exposure.
            self.stop(
                "KNOWN_PROTECTION_CORRECTION_EXCESS",
                AlgorithmCancelCauseV1::ProtectionCorrection,
                at,
            );
        }
        Ok(())
    }

    // Chase and slicing may issue multiple commands for one child. Check provenance
    // before a stale snapshot can be discarded or settle a pending edit.
    fn validate_entry_response(
        &self,
        command: Option<&OrderCommandKindV1>,
        child: &super::state::Child,
        report: &OrderReportV1,
    ) -> FinancialResult<()> {
        use OrderReportKindV1 as Kind;
        let terms = match command {
            Some(OrderCommandKindV1::Place(place)) => Some(place.revision_id),
            Some(OrderCommandKindV1::Amend { revision_id, .. }) => Some(*revision_id),
            _ => None,
        };
        let live_revision = child.place.revision_id;
        let slicing = matches!(self.spec.policy, AlgorithmPolicyV1::Slicing { .. });
        // Chase only reprices, and slices never amend. An adjustment
        // belongs to the accepted execution terms, never to a cancel.
        let adjustment = matches!(report.kind, Kind::Corrected | Kind::Reconciled);
        if adjustment
            && (terms != Some(report.revision_id)
                || report.accepted_count != count(child.place.demand))
        {
            return Err(Error::InvalidInput("entry adjustment lacks accepted terms"));
        }
        if child.terminal
            && child
                .last_report_key
                .is_some_and(|key| (report.available_at, report.report_id) > key)
        {
            // An older working snapshot may legitimately arrive late.
            if (slicing || adjustment) && report.working_count != 0 {
                return Err(Error::InvalidInput("closed entry cannot resume working"));
            }
            if slicing
                && !adjustment
                && (report.filled_count != child.filled || report.actual_fill_lots != child.lots)
            {
                return Err(Error::InvalidInput(
                    "closed slice changed without correction",
                ));
            }
        }
        if slicing {
            if report.kind == Kind::AmendPending {
                return Err(Error::InvalidInput("unexpected slice amendment"));
            }
            if report.revision_id != live_revision {
                return Err(Error::InvalidInput("slice report revision mismatch"));
            }
            if matches!(report.kind, Kind::Canceled | Kind::Expired) && report.working_count != 0 {
                return Err(Error::InvalidInput("terminal slice still working"));
            }
        } else if report.kind == Kind::Canceled && report.working_count != 0 {
            return Err(Error::InvalidInput("canceled chase still working"));
        }
        let valid = match report.kind {
            Kind::Accepted => {
                matches!(command, Some(OrderCommandKindV1::Place(_)))
                    && terms == Some(report.revision_id)
            }
            // Executions and automatic terminal reports belong to the
            // accepted terms, even after a subsequent price change.
            Kind::Filled | Kind::Expired => terms == Some(report.revision_id),
            Kind::Canceled if terms.is_some() => terms == Some(report.revision_id),
            // The controller serializes its own requests. An external
            // cancel can race an amend and arrive on an older revision.
            Kind::Rejected | Kind::Canceled | Kind::CancelPending if command.is_none() => {
                let pending_revision = child.pending.as_ref().is_some_and(|pending| {
                    pending.kind == AlgorithmPendingV1::Amend
                        && pending.revision == report.revision_id
                });
                let stale = child
                    .last_report_key
                    .is_some_and(|key| (report.available_at, report.report_id) < key);
                live_revision == report.revision_id
                    || pending_revision
                    || (stale
                        && report.kind != Kind::Canceled
                        && self.reports.values().any(|old| {
                            old.order_id == report.order_id
                                && old.revision_id == report.revision_id
                                && matches!(old.kind, Kind::Accepted | Kind::Amended | Kind::Filled)
                        }))
            }
            Kind::Rejected | Kind::Canceled
                if matches!(
                    command,
                    Some(OrderCommandKindV1::Cancel { .. } | OrderCommandKindV1::Amend { .. })
                ) =>
            {
                report.revision_id == live_revision
            }
            _ => true,
        };
        if !valid {
            return Err(Error::InvalidInput(if slicing {
                "slice command mismatch"
            } else {
                "chase command or revision mismatch"
            }));
        }
        // Exact retries are handled by on_report. A new report ID cannot
        // reverse a prior command decision. A fill is evidence of acceptance.
        let accepted = |kind| match kind {
            Kind::Accepted | Kind::Amended | Kind::Filled | Kind::Canceled | Kind::Expired => {
                Some(true)
            }
            Kind::Corrected | Kind::Reconciled => Some(true),
            Kind::Rejected => Some(false),
            _ => None,
        };
        if let Some(decision) = accepted(report.kind)
            && let Some(previous) = self
                .reports
                .values()
                .rev()
                .filter(|old| old.command_id == report.command_id)
                .find_map(|old| accepted(old.kind))
            && decision != previous
        {
            return Err(Error::DuplicateConflict);
        }
        Ok(())
    }

    fn apply_child_report(
        &mut self,
        index: usize,
        report: &OrderReportV1,
        at: i64,
    ) -> FinancialResult<()> {
        let child = &mut self.children[index];
        let matching = child
            .pending
            .as_ref()
            .is_some_and(|row| row.command_id == report.command_id);
        let pending_kind = child.pending.as_ref().map(|row| row.kind);
        // A fill can overtake the response to a different command. It owns
        // the newer quantities, but cannot acknowledge that amend or cancel.
        let key = (report.available_at, report.report_id);
        let stale = child.last_report_key.is_some_and(|old| key < old);
        if stale
            && !(matching
                && matches!(
                    (pending_kind, report.kind),
                    (
                        Some(AlgorithmPendingV1::Amend),
                        OrderReportKindV1::Amended | OrderReportKindV1::Rejected
                    ) | (
                        Some(AlgorithmPendingV1::Cancel),
                        OrderReportKindV1::Rejected
                    )
                ))
        {
            return Ok(());
        }
        if !stale
            && (report.filled_count < child.filled || report.actual_fill_lots < child.lots)
            && !matches!(
                report.kind,
                OrderReportKindV1::Corrected | OrderReportKindV1::Reconciled
            )
        {
            return Err(Error::InvalidInput(
                "algorithm cumulative regression without correction",
            ));
        }
        let place_rejected = matching
            && pending_kind == Some(AlgorithmPendingV1::Submit)
            && report.kind == OrderReportKindV1::Rejected;
        // Execution evidence on the requested revision proves its terms
        // even if it closes the child before the ACK. A partial still
        // waits for the response. Use the requested limit, not the fill.
        let amended_execution = matches!(
            report.kind,
            OrderReportKindV1::Filled
                | OrderReportKindV1::Corrected
                | OrderReportKindV1::Reconciled
        ) && child.pending.as_ref().is_some_and(|pending| {
            pending.kind == AlgorithmPendingV1::Amend && pending.revision == report.revision_id
        });
        // An external cancel snapshot can be the first proof that the
        // amendment took effect. Bind its terms before terminal cleanup,
        // without treating the external response as our own amend ACK.
        let external_snapshot = self.external_cancels.get(&report.command_id)
            == Some(&report.order_id)
            && matches!(
                report.kind,
                OrderReportKindV1::Canceled
                    | OrderReportKindV1::Rejected
                    | OrderReportKindV1::CancelPending
            )
            && child.pending.as_ref().is_some_and(|pending| {
                pending.kind == AlgorithmPendingV1::Amend && pending.revision == report.revision_id
            });
        if external_snapshot
            || matching && (report.kind == OrderReportKindV1::Amended || amended_execution)
        {
            let pending = child
                .pending
                .as_ref()
                .ok_or(Error::InvalidInput("algorithm amendment state"))?;
            if pending.kind != AlgorithmPendingV1::Amend || report.revision_id != pending.revision {
                return Err(Error::InvalidInput("algorithm amendment revision"));
            }
            if let Some(price_ticks) = pending.price {
                child.place.style = OrderStyleV1::Limit { price_ticks };
            }
            child.place.revision_id = pending.revision;
        }
        let prior_lots = child.lots;
        if !stale {
            child.accepted = report.accepted_count;
            child.filled = report.filled_count;
            child.lots = report.actual_fill_lots;
            child.working = report.working_count;
            child.last_report_key = Some(key);
            let closed = matches!(
                report.kind,
                OrderReportKindV1::Canceled | OrderReportKindV1::Expired
            ) || place_rejected
                || (report.accepted_count > 0
                    && report.working_count == 0
                    && report.filled_count + report.terminal_unfilled_count
                        == report.accepted_count);
            // A terminal snapshot is authoritative; a late pending notice must not
            // resurrect it. Corrections may change fills, never invent new leaves.
            child.terminal |= closed;
        }
        if child.terminal {
            child.pending = None;
            child.working = 0;
        } else if (pending_kind == Some(AlgorithmPendingV1::Submit) && report.accepted_count > 0)
            || (matching
                && matches!(
                    report.kind,
                    OrderReportKindV1::Accepted
                        | OrderReportKindV1::Amended
                        | OrderReportKindV1::Rejected
                ))
        {
            child.pending = None;
        }
        let cancel_rejected = matching
            && pending_kind == Some(AlgorithmPendingV1::Cancel)
            && report.kind == OrderReportKindV1::Rejected;
        let role = child.role;
        let positive_fill = child.lots > prior_lots;
        if positive_fill && role != AlgorithmChildRoleV1::Entry {
            self.protection_fill(role, at);
        }
        if cancel_rejected {
            self.stop(
                "KNOWN_CANCEL_REJECTED",
                AlgorithmCancelCauseV1::ProtectionCorrection,
                at,
            );
        }
        Ok(())
    }

    fn protection_fill(&mut self, role: AlgorithmChildRoleV1, at: i64) {
        let Some(oco) = self.bracket_oco() else {
            return;
        };
        if oco != OcoCancelV1::Fill {
            return;
        }
        let stop_filled = role == AlgorithmChildRoleV1::Stop;
        if stop_filled {
            self.protection.winner = Some(ExitFamily::Stop);
        }
        for index in 0..self.children.len() {
            let sibling = match self.children[index].role {
                AlgorithmChildRoleV1::Entry => stop_filled,
                AlgorithmChildRoleV1::Stop => !stop_filled,
                AlgorithmChildRoleV1::TakeProfit { .. } => stop_filled,
            };
            if sibling {
                self.request_cancel(index, AlgorithmCancelCauseV1::OcoFill, at);
            }
        }
    }
}
