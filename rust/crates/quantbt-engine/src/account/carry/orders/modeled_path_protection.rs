//! Dispatch a modeled price path through the existing native bracket owner.

use super::{
    bar_path::{BarPath, BarPathBoundary, BarPathCondition, BarPathCrossing, BarPathCursor},
    metadata::event_times,
    modeled_path_execution::{ModeledProtectionFillV1, limit_touch_from},
    modeled_path_suffix::Source,
    risk::OrderRiskClocks,
    scheduling::ModeledProtectionCommandPhase,
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{algorithms_v1::*, execution_v1::*},
    session::causal_clock::ActorV1,
};
use quantbt_domain::{contingent_contract::QuantitySpecV1, ids::AccountId};

const SCOPE: FinancialErrorV1 = FinancialErrorV1::InvalidInput("MODELED_BAR_PATH_PROTECTION_SCOPE");

pub(super) fn valid_modeled_protection(
    owner: &AlgorithmSpecV1,
    symbol: u32,
    account: AccountId,
    end: i64,
    allow_short: bool,
) -> bool {
    owner.locus == AlgorithmLocusV1::Native
        && owner.template.symbol == symbol
        && owner.template.account == account
        && (owner.template.side == 1 || (allow_short && owner.template.side == -1))
        && matches!(owner.template.style, OrderStyleV1::Limit { .. })
        && matches!(owner.template.demand, OrderDemandV1::Lots(_))
        && owner.template.tif == OrderTimeInForceV1::Gtc
        && !owner.template.reduce_only
        && !owner.template.post_only
        && owner.deadline_at > end
        && matches!(&owner.policy, AlgorithmPolicyV1::FillBracket { spec }
            if matches!(spec.activation, ProtectionActivationV1::PartialFill | ProtectionActivationV1::FullFill)
                && spec.source == TriggerSourceV1::Last
                && spec.oco == OcoCancelV1::Fill
                && spec.stop_limit.is_some()
                && spec.stop_expires_at.is_none()
                && matches!(spec.take_profits.as_slice(), [tp] if matches!(tp.quantity, QuantitySpecV1::Share { .. })))
}

impl OrderExecutionStateV1 {
    pub(super) fn modeled_path_protection_enabled(&self) -> bool {
        !self.algorithms.is_empty()
            && self
                .liquidity
                .as_ref()
                .is_some_and(|book| book.spec().fidelity.modeled_suffix_bounds().is_some())
    }
}

type Agenda = [(BarPathCursor, ModeledBarPathSuffixStepV1)];

fn start() -> BarPathBoundary {
    BarPathBoundary {
        start: BarPath::open(),
        include_start: true,
    }
}

fn after(cursor: BarPathCursor) -> BarPathBoundary {
    BarPathBoundary {
        start: cursor,
        include_start: false,
    }
}

impl CarrySessionV1 {
    pub(super) fn protection_owner_for_order(
        &self,
        order_id: u64,
    ) -> FinancialResult<&AlgorithmStateV1> {
        let order = self.order_execution.as_ref().ok_or(SCOPE)?;
        if !order.modeled_path_protection_enabled() {
            return Err(SCOPE);
        }
        order
            .algorithms
            .values()
            .find(|owner| owner.owns_order(order_id))
            .ok_or(SCOPE)
    }

    pub(super) fn modeled_protection_deadline_wake(&self, event: &CarryEventV1) -> bool {
        matches!(event.action, CarryActionV1::Order(OrderActionV1::AlgorithmWake {
            policy_id, locus: AlgorithmLocusV1::Native,
        }) if self.order_execution.as_ref().is_some_and(|order| {
            order.modeled_path_protection_enabled() && order.algorithms.get(&policy_id)
                .is_some_and(|owner| owner.spec().deadline_at == event.available_at)
        }))
    }

    pub(super) fn permits_modeled_deadline_cancels(
        &self,
        cause: u64,
        commands: &[OrderCommandV1],
    ) -> bool {
        self.economic.get(&cause).is_some_and(|event| {
            let CarryActionV1::Order(OrderActionV1::AlgorithmWake { policy_id, .. }) = event.action else {
                return false;
            };
            self.modeled_protection_deadline_wake(event) && commands.iter().all(|row| {
                matches!(row.kind, OrderCommandKindV1::Cancel { order_id }
                    if self.protection_owner_for_order(order_id).is_ok_and(|owner| owner.spec().policy_id == policy_id))
            })
        })
    }

    fn protection_agenda(&self, id: u64, symbol: u32) -> FinancialResult<(Source, &Agenda)> {
        let agenda = self.economic.get(&id).ok_or(SCOPE)?;
        let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionAgendaV1 {
            symbol: bound,
            steps,
            failed: false,
        }) = &agenda.action
        else {
            return Err(SCOPE);
        };
        if *bound != symbol {
            return Err(SCOPE);
        }
        Ok((self.modeled_suffix_source(agenda, symbol)?, steps))
    }

    pub(super) fn modeled_order_risk_clocks(
        &self,
        event: &CarryEventV1,
    ) -> FinancialResult<OrderRiskClocks> {
        use ModeledBarPathSuffixStepV1::{
            Admit, Funding, Maintenance, RevisionTouch, RiskObservation, Touch,
        };
        use ModeledBarProtectionActionV1::{Command, Plain};
        let posting_at = event.available_at;
        // An auxiliary market's scheduled entries have plain touches on its
        // own path. Ingress binds them to its first opening.
        if let CarryActionV1::Order(OrderActionV1::ModeledBarPathSuffixStepV1 {
            symbol,
            step:
                Touch {
                    segment,
                    distance_ticks,
                    ..
                }
                | RevisionTouch {
                    segment,
                    distance_ticks,
                    ..
                },
            failed: false,
        }) = &event.action
            && self.modeled_cross_markets().is_some_and(|markets| {
                *symbol != markets.primary_symbol
                    && markets.symbols().any(|market| market == *symbol)
            })
        {
            let source = self.modeled_suffix_source(event, *symbol)?;
            let assessment_at = source
                .geometry
                .cursor_at(
                    source.open_at,
                    source.close_at,
                    BarPathCursor {
                        segment: *segment,
                        distance_ticks: *distance_ticks,
                    },
                )
                .ok_or(SCOPE)?;
            return Ok(OrderRiskClocks {
                assessment_at,
                posting_at,
            });
        }
        let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
            symbol,
            agenda,
            cursor,
            action,
            ..
        }) = &event.action
        else {
            return Ok(posting_at.into());
        };
        if !self.modeled_maintenance_enabled() {
            return Ok(posting_at.into());
        }
        let (source, _) = self.protection_agenda(*agenda, *symbol)?;
        // A child command generated by a visit uses that visit's risk
        // cutoff, including the exact source clock for a point or arrival.
        let action = if matches!(action, Command(_)) {
            let [cause] = event.causes.as_slice() else {
                return Err(SCOPE);
            };
            let parent = self.economic.get(cause).ok_or(SCOPE)?;
            let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                agenda: parent_agenda,
                cursor: parent_cursor,
                action,
                ..
            }) = &parent.action
            else {
                return Err(SCOPE);
            };
            if parent_agenda != agenda || parent_cursor != cursor {
                return Err(SCOPE);
            }
            action
        } else {
            action
        };
        let assessment_at = match *action {
            Plain(Admit { arrival_event }) => self.modeled_suffix_arrival(arrival_event)?.0,
            Plain(
                RiskObservation { source_event }
                | Funding { source_event }
                | Maintenance { source_event },
            ) => self.modeled_risk_input(&source, source_event)?.available_at,
            _ => source
                .geometry
                .cursor_at(source.open_at, source.close_at, *cursor)
                .ok_or(SCOPE)?,
        };
        Ok(OrderRiskClocks {
            assessment_at,
            posting_at,
        })
    }

    /// Only dispatch one cursor visit at a time. Native child commands run
    /// before the sibling continuation generated by the same visit.
    pub(super) fn advance_modeled_protection(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
        agenda: u64,
        next: u32,
        previous: Option<BarPathCursor>,
    ) -> FinancialResult<()> {
        use ModeledBarProtectionActionV1::{ChildTouch, Observe, Plain};
        let (source, steps) = self.protection_agenda(agenda, symbol)?;
        let order = self.order_execution.as_ref().ok_or(SCOPE)?;
        let boundary = previous.map_or_else(start, after);
        let mut picked = steps
            .get(next as usize)
            .map(|(at, step)| (*at, Plain(step.clone())));
        for owner in order.algorithms.values() {
            for (role, ticks) in owner.modeled_path_trigger_levels(source.close_at)? {
                let long = owner.spec().template.side == 1;
                let below = match role {
                    AlgorithmChildRoleV1::Stop => long,
                    AlgorithmChildRoleV1::TakeProfit { .. } => !long,
                    _ => return Err(SCOPE),
                };
                let goal = if below {
                    BarPathCondition::AtOrBelow(ticks)
                } else {
                    BarPathCondition::AtOrAbove(ticks)
                };
                if let Some(hit) = source.geometry.first_crossing(boundary, goal)
                    && picked.as_ref().is_none_or(|(at, action)| {
                        hit.cursor < *at || (hit.cursor == *at && matches!(action, Plain(_)))
                    })
                {
                    picked = Some((
                        hit.cursor,
                        Observe {
                            price_ticks: hit.price_ticks,
                        },
                    ));
                }
            }
        }

        if self.modeled_suffix_capacity(&source, symbol)? > 0 {
            for handle in order.indexes.active_priority_iter() {
                let item = order.orders.get(handle).ok_or(SCOPE)?;
                let id = item.place.order_id;
                if !item.place.reduce_only
                    || self.protection_owner_for_order(id).is_err()
                    || self.economic.values().any(|event| {
                        matches!(event.action,
                        CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                            agenda: old,
                            action: ChildTouch { order_id, .. },
                            ..
                        }) if old == agenda && order_id == id)
                    })
                {
                    continue;
                }
                let birth = self.modeled_protection_birth(item, agenda, &source)?;
                let hit = limit_touch_from(
                    &source.geometry,
                    &item.place,
                    birth.map_or_else(start, |(_, at)| after(at)),
                )?;
                if let Some(hit) = hit
                    && previous.is_none_or(|old| hit.cursor >= old)
                    && picked.as_ref().is_none_or(|(at, action)| {
                        hit.cursor < *at
                            || (hit.cursor == *at
                                && match action {
                                    Plain(
                                        ModeledBarPathSuffixStepV1::Admit { .. }
                                        | ModeledBarPathSuffixStepV1::RiskObservation { .. }
                                        | ModeledBarPathSuffixStepV1::Funding { .. }
                                        | ModeledBarPathSuffixStepV1::Maintenance { .. },
                                    ) => true,
                                    Plain(
                                        ModeledBarPathSuffixStepV1::Touch { order_id, .. }
                                        | ModeledBarPathSuffixStepV1::RevisionTouch {
                                            order_id, ..
                                        },
                                    ) => self.order_snapshot(*order_id).is_ok_and(|(_, plain)| {
                                        (item.sequence, id) < (plain.sequence, *order_id)
                                    }),
                                    _ => false,
                                })
                    })
                {
                    picked = Some((
                        hit.cursor,
                        ChildTouch {
                            order_id: id,
                            price_ticks: hit.price_ticks,
                            birth: birth.map(|(id, _)| id),
                        },
                    ));
                }
            }
        }
        let Some((cursor, action)) = picked else {
            return Ok(());
        };
        let next = next
            .checked_add(u32::from(matches!(action, Plain(_))))
            .ok_or(SCOPE)?;
        let phase = ModeledProtectionCommandPhase {
            symbol,
            agenda,
            next,
            cursor,
            times: event_times(event),
        };
        self.schedule_order_actions(
            ActorV1::Exchange,
            source.event_id,
            vec![(phase.visit(action), phase.times)],
        )
    }

    fn modeled_protection_birth(
        &self,
        order: &NativeOrderV1,
        agenda: u64,
        source: &Source,
    ) -> FinancialResult<Option<(u64, BarPathCursor)>> {
        let revision = order.lifecycle.current_revision().ok_or(SCOPE)?;
        for event in self.economic.values() {
            if let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                agenda: owner,
                cursor,
                action: ModeledBarProtectionActionV1::Command(command),
                ..
            }) = &event.action
                && *owner == agenda
                && command.command_id == revision.command.0
                && matches!(&command.kind, OrderCommandKindV1::Place(place) if place == &order.place)
            {
                return Ok(Some((event.event_id, *cursor)));
            }
        }
        if revision.effective_at.0 <= source.open_at {
            return Ok(None);
        }
        Err(SCOPE)
    }

    pub(super) fn verify_modeled_protection_touch(
        &self,
        event: &CarryEventV1,
        order: &NativeOrderV1,
    ) -> FinancialResult<(BarPathCrossing, Option<u64>)> {
        let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
            symbol,
            agenda,
            cursor,
            action:
                ModeledBarProtectionActionV1::ChildTouch {
                    order_id,
                    price_ticks,
                    birth,
                },
            ..
        }) = &event.action
        else {
            return Err(SCOPE);
        };
        let (source, _) = self.protection_agenda(*agenda, *symbol)?;
        if self.modeled_suffix_source(event, *symbol)?.event_id != source.event_id
            || !order.place.reduce_only
            || order.place.symbol != *symbol
            || order.place.order_id != *order_id
            || self.protection_owner_for_order(*order_id).is_err()
        {
            return Err(SCOPE);
        }
        let recorded = self.modeled_protection_birth(order, *agenda, &source)?;
        if recorded.map(|(id, _)| id) != *birth {
            return Err(SCOPE);
        }
        if let Some((id, _)) = recorded {
            let (_, Some(birth_serial)) = self.clock.registered_dispatch_v1(id).ok_or(SCOPE)?
            else {
                return Err(SCOPE);
            };
            if self
                .clock
                .registered_dispatch_v1(event.event_id)
                .is_some_and(|(_, serial)| serial.is_some_and(|actual| actual <= birth_serial))
            {
                return Err(SCOPE);
            }
        }
        let hit = limit_touch_from(
            &source.geometry,
            &order.place,
            recorded.map_or_else(start, |(_, at)| after(at)),
        )?
        .ok_or(SCOPE)?;
        if (hit.cursor, hit.price_ticks) != (*cursor, *price_ticks) {
            return Err(SCOPE);
        }
        Ok((hit, *birth))
    }

    pub(super) fn modeled_protection_fill_lineage(
        &self,
        fill: &CarryEventV1,
        child: &NativeOrderV1,
    ) -> FinancialResult<ModeledProtectionFillV1> {
        use ModeledBarProtectionActionV1::{Command, Observe};
        let revision = child.lifecycle.current_revision().ok_or(SCOPE)?;
        let authorization_report_id = self
            .protection_owner_for_order(child.place.order_id)?
            .modeled_path_activation_report_id()
            .ok_or(SCOPE)?;
        let state = self.order_execution.as_ref().ok_or(SCOPE)?;
        let parent = state.reports.get(&authorization_report_id).ok_or(SCOPE)?;
        let command = self.economic.values().find(|row| matches!(
            &row.action,
            CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                action: Command(value), ..
            }) if value.command_id == revision.command.0
                && matches!(&value.kind, OrderCommandKindV1::Place(place) if place == &child.place)
        )).ok_or(SCOPE)?;
        let serial = |id| {
            self.clock
                .registered_dispatch_v1(id)
                .and_then(|(_, serial)| serial)
                .ok_or(SCOPE)
        };
        if parent.report.fill_delta_lots <= 0
            || parent.report.kind != OrderReportKindV1::Filled
            || !(serial(parent.cause)? < serial(command.event_id)?
                && serial(command.event_id)? < serial(fill.event_id)?)
        {
            return Err(SCOPE);
        }
        let [cause] = command.causes.as_slice() else {
            return Err(SCOPE);
        };
        let trigger = self.economic.get(cause).and_then(|row| match row.action {
            CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                cursor,
                action: Observe { price_ticks },
                ..
            }) => Some((row.event_id, cursor, price_ticks)),
            _ => None,
        });
        Ok(ModeledProtectionFillV1 {
            authorization_report_id,
            command_event_id: command.event_id,
            revision_id: revision.id.0,
            trigger,
        })
    }

    // The continuation runs after all local commands from one path visit.
    // Only a confirmed sibling cancellation can free committed exit lots.
    // Match the dispatch cause, since many visits share a minute close.
    fn released_protection_lots(&self, continuation: &CarryEventV1) -> bool {
        let [visit] = continuation.causes.as_slice() else {
            return false;
        };
        let Some(state) = self.order_execution.as_ref() else {
            return false;
        };
        state.reports.values().rev().any(|row| {
            row.report.kind == OrderReportKindV1::Canceled
                && row.report.terminal_unfilled_count > 0
                && self.economic.get(&row.cause).is_some_and(|command| {
                    command.causes.as_slice() == [*visit]
                        && matches!(&command.action, CarryActionV1::Order(
                            OrderActionV1::ModeledBarProtectionVisitV1 {
                                action: ModeledBarProtectionActionV1::Command(OrderCommandV1 {
                                    kind: OrderCommandKindV1::Cancel { order_id }, ..
                                }), ..
                            }
                        ) if *order_id == row.report.order_id)
                })
        })
    }

    pub(super) fn validate_modeled_protection_history(&self) -> FinancialResult<()> {
        use ModeledBarProtectionActionV1::*;
        let mut cursors = Vec::new();
        let mut risk_visits = std::collections::BTreeSet::new();
        for row in self.economic.values() {
            let CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                symbol,
                agenda,
                next,
                cursor,
                action,
                ..
            }) = &row.action
            else {
                continue;
            };
            let (source, steps) = self.protection_agenda(*agenda, *symbol)?;
            let (node, serial) = self
                .clock
                .registered_dispatch_v1(row.event_id)
                .ok_or(SCOPE)?;
            if row.available_at != source.close_at
                || *next as usize > steps.len()
                || source.geometry.ticks_at(*cursor).is_none()
                || row.source_id != (1 << 63) | row.event_id
                || node.times != event_times(row)
            {
                return Err(SCOPE);
            }
            if let Some(serial) = serial {
                cursors.push((*agenda, serial, *cursor, *next));
            }
            match action {
                Plain(step) => {
                    if row.causes.as_slice() != [source.event_id]
                        || next
                            .checked_sub(1)
                            .and_then(|index| steps.get(index as usize))
                            .is_none_or(|(at, bound)| at != cursor || bound != step)
                    {
                        return Err(SCOPE);
                    }
                    if let ModeledBarPathSuffixStepV1::RiskObservation { source_event }
                    | ModeledBarPathSuffixStepV1::Funding { source_event }
                    | ModeledBarPathSuffixStepV1::Maintenance { source_event } = step
                    {
                        let raw = self.modeled_risk_input(&source, *source_event)?;
                        if source.arrival_boundary(raw.available_at)?.start != *cursor
                            || !risk_visits.insert((*source_event, 0))
                            || !matches!(
                                (step, &raw.action),
                                (
                                    ModeledBarPathSuffixStepV1::Maintenance { .. },
                                    CarryActionV1::Order(
                                        OrderActionV1::MaintenanceCheck(_)
                                            | OrderActionV1::MaintenanceCheckBySide { .. }
                                            | OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. }
                                    )
                                ) | (
                                    ModeledBarPathSuffixStepV1::RiskObservation { .. },
                                    CarryActionV1::MarkObservation { .. }
                                        | CarryActionV1::FxObservation { .. }
                                ) | (
                                    ModeledBarPathSuffixStepV1::Funding { .. },
                                    CarryActionV1::FundingEntitlement { .. }
                                        | CarryActionV1::FundingEntitlementBySide { .. }
                                        | CarryActionV1::FundingPayment { .. }
                                        | CarryActionV1::FundingCorrection { .. }
                                )
                            )
                        {
                            return Err(SCOPE);
                        }
                    }
                }
                Observe { price_ticks } => {
                    if row.causes.as_slice() != [source.event_id]
                        || source.geometry.ticks_at(*cursor) != Some(*price_ticks)
                    {
                        return Err(SCOPE);
                    }
                }
                ChildTouch { order_id, .. } => {
                    let (_, order) = self.order_snapshot(*order_id)?;
                    self.verify_modeled_protection_touch(row, &order)?;
                }
                MaintenanceOrder { source_event, .. }
                | MaintenanceMatch { source_event, .. }
                | MaintenanceDetection { source_event, .. } => {
                    let [cause] = row.causes.as_slice() else {
                        return Err(SCOPE);
                    };
                    let parent = self.economic.get(cause).ok_or(SCOPE)?;
                    let stage = match action {
                        MaintenanceOrder { .. } => 1,
                        MaintenanceMatch { .. } => 2,
                        _ => 3,
                    };
                    if !risk_visits.insert((*source_event, stage))
                        || !matches!(&parent.action, CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                            agenda: old, next: index, cursor: at,
                            action: Plain(ModeledBarPathSuffixStepV1::Maintenance { source_event: raw }),
                            failed: false, ..
                        }) if old == agenda && index == next && at == cursor && raw == source_event)
                    {
                        return Err(SCOPE);
                    }
                    if stage == 3 {
                        if !self.modeled_maintenance_is_detection(*source_event) {
                            return Err(SCOPE);
                        }
                    } else {
                        let raw = self.modeled_risk_input(&source, *source_event)?;
                        if let Some(detection) = self.modeled_maintenance_detection_id(raw)
                            && !self.modeled_maintenance_breached(*agenda, detection)?
                        {
                            return Err(SCOPE);
                        }
                        self.validate_modeled_maintenance_action(&source, action)?;
                    }
                }
                Command(_) | Continue => {
                    let [cause] = row.causes.as_slice() else {
                        return Err(SCOPE);
                    };
                    let parent = self.economic.get(cause).ok_or(SCOPE)?;
                    if !matches!(&parent.action, CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                        agenda: old, next: index, cursor: at, action: previous, ..
                    }) if old == agenda && index == next && at == cursor
                        && (matches!(previous, Plain(_) | Observe { .. } | ChildTouch { .. })
                            || (matches!(previous, Continue) && self.released_protection_lots(parent))))
                    {
                        return Err(SCOPE);
                    }
                }
            }
        }
        cursors.sort_unstable();
        if cursors
            .windows(2)
            .any(|rows| rows[0].0 == rows[1].0 && (rows[0].2 > rows[1].2 || rows[0].3 > rows[1].3))
        {
            return Err(SCOPE);
        }
        Ok(())
    }

    pub(super) fn reconcile_modeled_protection_reports(
        &mut self,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        let order = self.order_execution.as_ref().ok_or(SCOPE)?;
        let reports: Vec<_> = order
            .reports
            .values()
            .filter(|row| row.cause == event.event_id)
            .map(|row| row.report.clone())
            .collect();
        if reports.is_empty() {
            return Ok(());
        }
        for (id, next) in order.prepare_algorithm_reports(
            AlgorithmLocusV1::Native,
            &reports,
            event.available_at,
            false,
        )? {
            self.order_execution
                .as_mut()
                .expect("order owner")
                .algorithms
                .insert(id, next);
        }
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    pub(super) fn execute_modeled_protection(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
        agenda: u64,
        next: u32,
        cursor: BarPathCursor,
        action: &ModeledBarProtectionActionV1,
    ) -> FinancialResult<()> {
        use ModeledBarProtectionActionV1::*;
        let (source, steps) = self.protection_agenda(agenda, symbol)?;
        if source.close_at != event.available_at {
            return Err(SCOPE);
        }
        match action {
            Plain(step) => {
                if next
                    .checked_sub(1)
                    .and_then(|index| steps.get(index as usize))
                    .is_none_or(|(at, bound)| *at != cursor || bound != step)
                {
                    return Err(SCOPE);
                }
                match *step {
                    ModeledBarPathSuffixStepV1::RiskObservation { source_event } => {
                        self.execute_modeled_risk_observation(&source, source_event)?;
                    }
                    ModeledBarPathSuffixStepV1::Funding { source_event } => {
                        self.execute_modeled_funding(&source, source_event)?;
                    }
                    ModeledBarPathSuffixStepV1::Maintenance { source_event } => {
                        let phase = ModeledProtectionCommandPhase {
                            symbol,
                            agenda,
                            next,
                            cursor,
                            times: event_times(event),
                        };
                        if self.stage_modeled_maintenance_point(
                            event,
                            &source,
                            source_event,
                            phase,
                        )? {
                            return Ok(());
                        }
                    }
                    _ => self.execute_modeled_path_suffix_step(event, symbol, step)?,
                }
            }
            Observe { price_ticks } => {
                if source.geometry.ticks_at(cursor) != Some(*price_ticks) {
                    return Err(SCOPE);
                }
                let orders = self.order_execution.as_mut().ok_or(SCOPE)?;
                let mut staged = orders.algorithms.clone();
                for owner in staged.values_mut() {
                    owner.on_modeled_path_price(*price_ticks, source.close_at)?;
                }
                orders.algorithms = staged;
            }
            Command(command) => return self.order_command_arrival(event, command),
            MaintenanceOrder { command, .. } => {
                self.validate_modeled_maintenance_action(&source, action)?;
                return self.order_command_arrival(event, command);
            }
            MaintenanceMatch {
                source_event,
                order_id,
            } => {
                self.validate_modeled_maintenance_action(&source, action)?;
                return self.match_modeled_maintenance_point(
                    event,
                    &source,
                    *source_event,
                    *order_id,
                );
            }
            MaintenanceDetection { source_event, .. } => {
                if !self.modeled_maintenance_is_detection(*source_event) {
                    return Err(SCOPE);
                }
                return self.advance_modeled_protection(event, symbol, agenda, next, Some(cursor));
            }
            Continue if !self.released_protection_lots(event) => {
                return self.advance_modeled_protection(event, symbol, agenda, next, Some(cursor));
            }
            // Reconcile the released amount at this cursor. Any new child
            // still has to wait for a strictly later touch after its birth.
            Continue => {}
            ChildTouch {
                order_id,
                price_ticks,
                ..
            } => {
                let (handle, order) = self.order_snapshot(*order_id)?;
                self.verify_modeled_protection_touch(event, &order)?;
                self.fill_modeled_suffix_touch(event, &source, handle, order, *price_ticks)?;
            }
        }
        self.reconcile_modeled_protection_reports(event)?;

        let order = self.order_execution.as_ref().ok_or(SCOPE)?;
        let mut staged = order.algorithms.clone();
        let multiple = *order.price_tick_multiples.get(&symbol).ok_or(SCOPE)?;
        let mut commands = Vec::new();
        for owner in staged.values_mut() {
            commands.extend(owner.decide(source.close_at, &[], multiple)?.commands);
        }
        if !commands.is_empty() {
            let phase = ModeledProtectionCommandPhase {
                symbol,
                agenda,
                next,
                cursor,
                times: event_times(event),
            };
            self.stage_modeled_protection_commands(event.event_id, &commands, phase)?;
        }
        self.order_execution
            .as_mut()
            .expect("order owner")
            .algorithms = staged;
        if commands.is_empty() {
            self.advance_modeled_protection(event, symbol, agenda, next, Some(cursor))?;
        }
        Ok(())
    }
}
