//! Order execution over an explicitly modeled intraminute suffix.

use std::collections::{BTreeMap, BTreeSet};

use super::{
    bar_path::{BarPath, BarPathBoundary, BarPathCursor},
    depth_fills::{DepthDebit, DepthFillPolicy},
    metadata::event_times,
    modeled_path_execution::limit_touch_from,
    modeled_path_funding::modeled_liquidity_open,
    modeled_path_lifecycle::revision_touch,
    scheduling::public_order_latency,
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::*},
    session::causal_clock::{ActorV1, ClockPhaseV1},
};

const SUFFIX_SOURCE: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("MODELED_BAR_PATH_SUFFIX_SOURCE");
const PUBLIC_SUBMIT_CAPACITY: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("MODELED_BAR_PATH_SUFFIX_PUBLIC_SUBMISSION_CAPACITY");

pub(super) struct Source {
    pub(super) event_id: u64,
    pub(super) open_at: i64,
    pub(super) close_at: i64,
    pub(super) epoch: u64,
    pub(super) sequence: u64,
    pub(super) geometry: BarPath,
}

impl Source {
    pub(super) fn arrival_boundary(&self, at: i64) -> FinancialResult<BarPathBoundary> {
        self.geometry
            .arrival_boundary(self.open_at, self.close_at, at)
            .ok_or(SUFFIX_SOURCE)
    }

    fn check_touch(
        &self,
        symbol: u32,
        place: &OrderPlaceV1,
        boundary: BarPathBoundary,
        step: &ModeledBarPathSuffixStepV1,
    ) -> FinancialResult<()> {
        let ModeledBarPathSuffixStepV1::Touch {
            order_id,
            segment,
            distance_ticks,
            price_ticks,
            ..
        } = *step
        else {
            return Err(SUFFIX_SOURCE);
        };
        let touch = limit_touch_from(&self.geometry, place, boundary)?.ok_or(SUFFIX_SOURCE)?;
        if place.symbol != symbol
            || place.order_id != order_id
            || (
                touch.cursor.segment,
                touch.cursor.distance_ticks,
                touch.price_ticks,
            ) != (segment, distance_ticks, price_ticks)
        {
            return Err(SUFFIX_SOURCE);
        }
        Ok(())
    }
}

#[derive(PartialEq, Eq, PartialOrd, Ord)]
struct StepOrder {
    cursor: BarPathCursor,
    arrival_step: bool,
    priority_at: i64,
    point_phase: u8,
    priority: u64,
}

impl CarrySessionV1 {
    pub(super) fn modeled_path_suffix_bounds(&self) -> Option<(i64, i64)> {
        self.order_execution
            .as_ref()?
            .liquidity
            .as_ref()?
            .spec()
            .fidelity
            .modeled_suffix_bounds()
    }

    fn unpublished_suffix_closes(&self, at: i64) -> impl Iterator<Item = (&CarryEventV1, i64)> {
        self.economic.values().filter_map(move |source| {
            if source.available_at > at || !self.modeled_delayed_bar(source) {
                return None;
            }
            let publication = self.nominal_model_receipt(source).ok()?;
            (at <= publication).then_some((source, publication))
        })
    }

    /// An errored callback may be visible before a completed minute's
    /// economic result reaches the client.
    pub fn modeled_suffix_callback_partial_is_private(&self) -> bool {
        self.modeled_path_suffix_bounds().is_some()
            && self
                .order_execution
                .as_ref()
                .and_then(|order| order.last_decision)
                .is_some_and(|(_, at)| self.unpublished_suffix_closes(at).next().is_some())
    }

    pub(super) fn guard_modeled_suffix_callback_capacity(
        &self,
        at: i64,
        commands: &[OrderCommandV1],
    ) -> FinancialResult<()> {
        if commands.is_empty() || self.modeled_path_suffix_bounds().is_none() {
            return Ok(());
        }
        let closes: BTreeMap<_, _> = self
            .unpublished_suffix_closes(at)
            .map(|(source, publication)| (source.event_id, (source, publication)))
            .collect();
        if closes.is_empty() {
            return Ok(());
        }
        let order = self.order_execution.as_ref().expect("order owner");
        let hidden_step = |id: u64| {
            let Some(event) = self.economic.get(&id) else {
                return false;
            };
            let root = match &event.action {
                CarryActionV1::Order(
                    OrderActionV1::ModeledBarPathSuffixStepV1 { .. }
                    | OrderActionV1::ModeledBarProtectionAgendaV1 { .. },
                ) => Some(event),
                CarryActionV1::Order(OrderActionV1::ModeledBarProtectionVisitV1 {
                    agenda, ..
                }) => self.economic.get(agenda),
                CarryActionV1::Order(OrderActionV1::CommandArrival(_)) => {
                    return event.causes.iter().any(|cause| {
                        self.economic.get(cause).is_some_and(|wake| {
                            self.modeled_protection_deadline_wake(wake)
                                && closes.values().any(|&(source, publication)| {
                                    (source.available_at..=publication).contains(&wake.available_at)
                                })
                        })
                    });
                }
                _ => None,
            };
            root.is_some_and(|row| row.causes.iter().any(|source| closes.contains_key(source)))
        };
        let protected = order.modeled_path_protection_enabled();
        let maintenance: Vec<_> = if self.modeled_maintenance_enabled() {
            self.economic
                .values()
                .filter_map(|row| match &row.action {
                    CarryActionV1::Order(
                        OrderActionV1::MaintenanceCheck(check)
                        | OrderActionV1::MaintenanceCheckBySide {
                            authority: check, ..
                        },
                    ) => Some(check),
                    _ => None,
                })
                .collect()
        } else {
            Vec::new()
        };
        let private_commands: BTreeSet<_> = if protected {
            self.economic
                .values()
                .filter_map(|event| match &event.action {
                    CarryActionV1::Order(
                        OrderActionV1::ModeledBarProtectionVisitV1 {
                            action:
                                ModeledBarProtectionActionV1::Command(command)
                                | ModeledBarProtectionActionV1::MaintenanceOrder { command, .. },
                            ..
                        }
                        | OrderActionV1::CommandArrival(command),
                    ) if hidden_step(event.event_id) => Some(command.command_id),
                    _ => None,
                })
                .collect()
        } else {
            BTreeSet::new()
        };
        let mut requested_ids = commands
            .iter()
            .map(|row| row.command_id)
            .filter(|id| !order.commands.contains_key(id) || private_commands.contains(id))
            .collect::<BTreeSet<_>>();
        let requested = requested_ids.len();
        if requested == 0 {
            return Ok(());
        }
        // Validate command shapes before budgeting the public arrivals.
        self.guard_modeled_path_commands(commands)?;
        if protected {
            // Charge both declared bounds before revealing any private children.
            let specs = order.algorithms.values().map(|owner| owner.spec());
            let internal = |id, base: fn(&_) -> u64| {
                specs
                    .clone()
                    .any(|spec| id >= base(spec) && id - base(spec) <= spec.maximum_actions as u64)
            };
            let public_orders = order
                .orders
                .iter()
                .filter(|(_, row)| {
                    !internal(row.place.order_id, |spec| spec.template.order_id)
                        && !maintenance
                            .iter()
                            .any(|check| check.order_id == row.place.order_id)
                })
                .count();
            let public_commands = order
                .commands
                .keys()
                .filter(|id| {
                    !internal(**id, |spec| spec.command_id_base)
                        && !maintenance.iter().any(|check| check.command_id == **id)
                })
                .count();
            let new_orders = if self.modeled_path_lifecycle_enabled() {
                commands
                    .iter()
                    .filter(|row| requested_ids.contains(&row.command_id))
                    .filter_map(|row| match &row.kind {
                        OrderCommandKindV1::Place(place) => Some(place.order_id),
                        _ => None,
                    })
                    .collect::<BTreeSet<_>>()
                    .len()
            } else {
                requested
            };
            let reserved_actions = specs
                .map(|spec| spec.maximum_actions)
                .fold(maintenance.len(), usize::saturating_add);
            if public_orders
                .saturating_add(reserved_actions)
                .saturating_add(new_orders)
                > order.profile.maximum_orders
                || public_commands
                    .saturating_add(reserved_actions)
                    .saturating_add(requested)
                    > order
                        .profile
                        .maximum_orders
                        .saturating_mul(order.profile.maximum_reports_per_order)
            {
                return Err(PUBLIC_SUBMIT_CAPACITY);
            }
        }
        let mut arrivals = BTreeMap::<i64, (usize, usize, u32)>::new();
        if self.modeled_path_lifecycle_enabled() {
            for command in commands {
                if requested_ids.remove(&command.command_id) {
                    let arrival = at
                        .checked_add(public_order_latency(&order.profile, command))
                        .ok_or(FinancialErrorV1::Overflow)?;
                    arrivals.entry(arrival).or_default().0 += 1;
                }
            }
        } else {
            let arrival = at
                .checked_add(order.profile.submit_latency_ns)
                .ok_or(FinancialErrorV1::Overflow)?;
            arrivals.insert(arrival, (requested, 0, 0));
        }
        let mut public_total = 0usize;
        let hidden_expiry = |id: u64| {
            self.economic.get(&id).is_some_and(|event| {
                matches!(
                    event.action,
                    CarryActionV1::Order(OrderActionV1::Expire { .. })
                ) && event.causes.iter().any(|cause| hidden_step(*cause))
            })
        };
        // A payment can be a no-op. Charge the potential feedback in the
        // declared private reserve regardless of whether cash actually moved.
        let hidden_funding_receipt = |id: u64| {
            self.economic.get(&id).is_some_and(|event| {
                matches!(event.action, CarryActionV1::FundingPayment { .. })
                    && closes.values().any(|(bar, _)| {
                        modeled_liquidity_open(bar).is_some_and(|open| {
                            (open..bar.available_at).contains(&event.available_at)
                        })
                    })
            })
        };
        for node in self.clock.registered_events() {
            let hidden = hidden_step(node.id.0)
                || (matches!(
                    node.phase,
                    ClockPhaseV1::Feedback | ClockPhaseV1::ExpiryBoundary
                ) && node
                    .causes
                    .iter()
                    .any(|cause| hidden_step(cause.0) || hidden_expiry(cause.0)))
                || (node.phase == ClockPhaseV1::Feedback
                    && self.economic.get(&node.id.0).is_some_and(|event| {
                        matches!(
                            event.action,
                            CarryActionV1::Order(OrderActionV1::AccountFeedback { .. })
                        )
                    })
                    && node
                        .causes
                        .iter()
                        .any(|cause| hidden_funding_receipt(cause.0)));
            if !hidden {
                public_total += 1;
                if let Some((_, public_at_arrival, microstep_at_arrival)) =
                    arrivals.get_mut(&node.at.ts.0)
                {
                    *public_at_arrival += 1;
                    *microstep_at_arrival = (*microstep_at_arrival).max(node.at.microstep);
                }
            }
        }
        // Each retained command can contribute at most an admission, a touch
        // and one receipt for each on a given private source. Reserve from
        // submitted commands, which the client already knows, before testing
        // capacity. Neither a fill nor a hidden no-op buys more capacity.
        let steps_per_close = order
            .commands
            .len()
            .saturating_sub(private_commands.len())
            .saturating_mul(2);
        // Up to two trigger visits per minute. Each policy action has a
        // command, continuation, receipt, and at most one expiry or fill
        // visit with its receipt. All bounds depend on the declared policy.
        let protection_slots = order
            .algorithms
            .values()
            .filter(|_| protected)
            .map(|owner| 8usize.saturating_add(owner.spec().maximum_actions.saturating_mul(6)))
            .fold(0, usize::saturating_add)
            .saturating_add(if self.modeled_maintenance_enabled() {
                let observations = self
                    .economic
                    .values()
                    .filter(|row| self.defer_modeled_risk_input(row))
                    .count();
                observations
                    .saturating_mul(2)
                    .saturating_add(maintenance.len().saturating_mul(16))
            } else {
                0
            });
        let private_total = steps_per_close
            .saturating_mul(2)
            .saturating_add(protection_slots)
            .saturating_mul(closes.len());
        let budget = self.clock.config();
        if public_total
            .saturating_add(private_total)
            .saturating_add(requested)
            > budget.max_events
        {
            return Err(PUBLIC_SUBMIT_CAPACITY);
        }
        for (arrival, (requested_here, public_at_arrival, mut microstep_at_arrival)) in arrivals {
            let publishes_at_arrival = closes.values().any(|&(_, until)| arrival == until);
            let mut private_at_arrival = 0usize;
            for &(source, publication) in closes.values() {
                if source.available_at == arrival && (steps_per_close > 0 || protection_slots > 0) {
                    let steps = steps_per_close.saturating_add(protection_slots);
                    private_at_arrival = private_at_arrival.saturating_add(steps);
                    // The source enqueues the dispatcher, which enqueues all
                    // suffix steps at the next microstep. Budget the same depth
                    // even when the hidden path produced no steps.
                    let extra_depth = if protection_slots == 0 {
                        0
                    } else {
                        u32::try_from(steps).unwrap_or(u32::MAX)
                    };
                    microstep_at_arrival = microstep_at_arrival.max(
                        source
                            .microstep
                            .saturating_add(2)
                            .saturating_add(extra_depth),
                    );
                }
                // Account receipts may also inherit a later publication from a
                // different closed source on the same account.
                if publishes_at_arrival && arrival >= publication {
                    private_at_arrival = private_at_arrival
                        .saturating_add(steps_per_close)
                        .saturating_add(protection_slots);
                } else if protected
                    && order.algorithms.values().any(|owner| {
                        let deadline = owner.spec().deadline_at;
                        arrival == deadline
                            || deadline.checked_add(order.profile.feedback_latency_ns)
                                == Some(arrival)
                    })
                {
                    private_at_arrival = private_at_arrival.saturating_add(protection_slots);
                }
            }
            if public_at_arrival
                .saturating_add(private_at_arrival)
                .saturating_add(requested_here)
                > budget.max_events_per_timestamp
                || arrival == at && microstep_at_arrival >= budget.max_microstep
            {
                return Err(PUBLIC_SUBMIT_CAPACITY);
            }
        }
        Ok(())
    }

    pub(super) fn defer_modeled_path_arrival(&mut self, event: &CarryEventV1) -> bool {
        if !self
            .modeled_path_suffix_bounds()
            .is_some_and(|(open, end)| (open..end).contains(&event.economic_at))
        {
            return false;
        }
        // For this profile the existing liquidity arrival set holds dispatched
        // command-event IDs until the source close admits each command.
        self.order_execution
            .as_mut()
            .expect("order owner")
            .liquidity_arrivals
            .insert(event.event_id);
        true
    }

    pub(super) fn modeled_suffix_source(
        &self,
        event: &CarryEventV1,
        symbol: u32,
    ) -> FinancialResult<Source> {
        let [source_id] = event.causes.as_slice() else {
            return Err(SUFFIX_SOURCE);
        };
        let source = self.economic.get(source_id).ok_or(SUFFIX_SOURCE)?;
        let CarryActionV1::Order(OrderActionV1::Liquidity(row)) = &source.action else {
            return Err(SUFFIX_SOURCE);
        };
        let LiquidityEventKindV1::ModeledBarPathV1 {
            path,
            open_ticks,
            high_ticks,
            low_ticks,
            close_ticks,
            open_at,
            ..
        } = row.kind
        else {
            return Err(SUFFIX_SOURCE);
        };
        if row.symbol != symbol || source.available_at != event.available_at {
            return Err(SUFFIX_SOURCE);
        }
        Ok(Source {
            event_id: *source_id,
            open_at,
            close_at: source.available_at,
            epoch: row.epoch,
            sequence: row.sequence,
            geometry: BarPath::new(path, open_ticks, high_ticks, low_ticks, close_ticks)
                .ok_or(SUFFIX_SOURCE)?,
        })
    }

    pub(super) fn modeled_suffix_arrival(
        &self,
        id: u64,
    ) -> FinancialResult<(i64, &OrderCommandV1)> {
        let event = self.economic.get(&id).ok_or(SUFFIX_SOURCE)?;
        let CarryActionV1::Order(OrderActionV1::CommandArrival(command)) = &event.action else {
            return Err(SUFFIX_SOURCE);
        };
        if !self
            .clock
            .registered_dispatch_v1(id)
            .is_some_and(|(_, serial)| serial.is_some())
        {
            return Err(SUFFIX_SOURCE);
        }
        Ok((event.economic_at, command))
    }

    pub(super) fn schedule_modeled_path_suffix(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
    ) -> FinancialResult<()> {
        use ModeledBarPathSuffixStepV1::{Admit, Touch};

        let source = self.modeled_suffix_source(event, symbol)?;
        let state = self.order_execution.as_ref().expect("order owner");
        let joint = self.modeled_cross_markets();
        let primary = joint.is_none_or(|markets| symbol == markets.primary_symbol);
        let protection = primary && state.modeled_path_protection_enabled();
        let lifecycle = self.modeled_path_lifecycle_enabled();
        let has_capacity = state
            .liquidity
            .as_ref()
            .expect("liquidity")
            .modeled_bar_path_available(symbol, source.epoch, source.sequence, source.close_at)?
            > 0;
        let mut steps = Vec::new();
        let full = BarPathBoundary {
            start: BarPath::open(),
            include_start: true,
        };
        for (rank, handle) in state
            .indexes
            .active_priority_iter()
            .take_while(|_| has_capacity)
            .enumerate()
        {
            let Some(order) = state.orders.get(handle) else {
                continue;
            };
            // The protection agenda discovers its own exit orders dynamically.
            if order.place.symbol == symbol
                && !(protection
                    && order.place.reduce_only
                    && self
                        .protection_owner_for_order(order.place.order_id)
                        .is_ok())
                && order
                    .lifecycle
                    .current_revision()
                    .is_some_and(|item| item.effective_at.0 <= source.open_at)
                && let Some(touch) = limit_touch_from(&source.geometry, &order.place, full)?
            {
                steps.push((
                    StepOrder {
                        cursor: touch.cursor,
                        arrival_step: false,
                        priority_at: i64::MIN,
                        point_phase: 0,
                        priority: if lifecycle {
                            order.sequence
                        } else {
                            rank as u64
                        },
                    },
                    if lifecycle {
                        revision_touch(&order.place, None, touch)
                    } else {
                        Touch {
                            order_id: order.place.order_id,
                            arrival_event: None,
                            segment: touch.cursor.segment,
                            distance_ticks: touch.cursor.distance_ticks,
                            price_ticks: touch.price_ticks,
                        }
                    },
                ));
            }
        }
        for &arrival_event in &state.liquidity_arrivals {
            let (at, command) = self.modeled_suffix_arrival(arrival_event)?;
            if at >= source.close_at {
                continue;
            }
            if joint.is_some()
                && !matches!(&command.kind, OrderCommandKindV1::Place(place) if place.symbol == symbol)
            {
                continue;
            }
            let bound = source.arrival_boundary(at)?;
            steps.push((
                StepOrder {
                    cursor: bound.start,
                    arrival_step: true,
                    priority_at: at,
                    point_phase: 2,
                    priority: arrival_event,
                },
                Admit { arrival_event },
            ));
            let submitted = state
                .commands
                .get(&command.command_id)
                .ok_or(SUFFIX_SOURCE)?;
            if !lifecycle && !matches!(command.kind, OrderCommandKindV1::Place(_)) {
                return Err(SUFFIX_SOURCE);
            }
            if !has_capacity || submitted.early_rejection.is_some() {
                continue;
            }
            let (place, retained_rank) = if lifecycle {
                let Some(candidate) = self.lifecycle_arrival_place(&source, command)? else {
                    continue;
                };
                candidate
            } else {
                let OrderCommandKindV1::Place(place) = &command.kind else {
                    return Err(SUFFIX_SOURCE);
                };
                (place.clone(), None)
            };
            if place.symbol == symbol
                && let Some(touch) = limit_touch_from(&source.geometry, &place, bound)?
            {
                steps.push((
                    StepOrder {
                        cursor: touch.cursor,
                        arrival_step: false,
                        priority_at: retained_rank.map_or(at, |_| i64::MIN),
                        point_phase: 0,
                        priority: retained_rank.unwrap_or(arrival_event),
                    },
                    if lifecycle {
                        revision_touch(&place, Some(arrival_event), touch)
                    } else {
                        Touch {
                            order_id: place.order_id,
                            arrival_event: Some(arrival_event),
                            segment: touch.cursor.segment,
                            distance_ticks: touch.cursor.distance_ticks,
                            price_ticks: touch.price_ticks,
                        }
                    },
                ));
            }
        }
        if primary && self.modeled_maintenance_enabled() {
            for row in self.economic.values().filter(|row| {
                (source.open_at..source.close_at).contains(&row.available_at)
                    && self.defer_modeled_risk_input(row)
            }) {
                let (point_phase, step) = match row.action {
                    CarryActionV1::MarkObservation { .. } | CarryActionV1::FxObservation { .. } => {
                        (
                            0,
                            ModeledBarPathSuffixStepV1::RiskObservation {
                                source_event: row.event_id,
                            },
                        )
                    }
                    CarryActionV1::Order(
                        OrderActionV1::MaintenanceCheck(_)
                        | OrderActionV1::MaintenanceCheckBySide { .. }
                        | OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. },
                    ) => (
                        3,
                        ModeledBarPathSuffixStepV1::Maintenance {
                            source_event: row.event_id,
                        },
                    ),
                    CarryActionV1::FundingEntitlement { .. }
                    | CarryActionV1::FundingEntitlementBySide { .. }
                    | CarryActionV1::FundingPayment { .. }
                    | CarryActionV1::FundingCorrection { .. } => (
                        if matches!(
                            row.action,
                            CarryActionV1::FundingEntitlement { .. }
                                | CarryActionV1::FundingEntitlementBySide { .. }
                        ) {
                            1
                        } else {
                            2
                        },
                        ModeledBarPathSuffixStepV1::Funding {
                            source_event: row.event_id,
                        },
                    ),
                    _ => continue,
                };
                self.modeled_risk_input(&source, row.event_id)?;
                steps.push((
                    StepOrder {
                        cursor: source.arrival_boundary(row.available_at)?.start,
                        arrival_step: true,
                        priority_at: row.available_at,
                        point_phase,
                        priority: if point_phase == 2 && self.hedge_order_sides().is_some() {
                            row.source_sequence
                        } else if point_phase == 3 && row.microstep != 0 {
                            u64::from(row.microstep)
                        } else {
                            row.event_id
                        },
                    },
                    step,
                ));
            }
        }
        steps.sort_unstable_by(|a, b| a.0.cmp(&b.0));
        if protection {
            let steps = steps
                .into_iter()
                .map(|(key, step)| (key.cursor, step))
                .collect();
            return self.schedule_order_actions(
                ActorV1::Exchange,
                source.event_id,
                vec![(
                    OrderActionV1::ModeledBarProtectionAgendaV1 {
                        symbol,
                        steps,
                        failed: false,
                    },
                    event_times(event),
                )],
            );
        }
        let actions = steps
            .into_iter()
            .map(|(_, step)| {
                (
                    OrderActionV1::ModeledBarPathSuffixStepV1 {
                        symbol,
                        step,
                        failed: false,
                    },
                    event_times(event),
                )
            })
            .collect();
        // Identical clock, phase and actor. Generated source IDs encode the
        // sorted cursor order and give every actual step its native ordinal.
        self.schedule_order_actions(ActorV1::Exchange, source.event_id, actions)
    }

    pub(super) fn execute_modeled_path_suffix_step(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
        step: &ModeledBarPathSuffixStepV1,
    ) -> FinancialResult<()> {
        use ModeledBarPathSuffixStepV1::{Admit, Touch};
        let source = self.modeled_suffix_source(event, symbol)?;
        match *step {
            Admit { arrival_event } => {
                let (at, command) = self.modeled_suffix_arrival(arrival_event)?;
                let command = command.clone();
                source.arrival_boundary(at)?;
                self.guard_modeled_path_commands(std::slice::from_ref(&command))?;
                if !self
                    .order_execution
                    .as_mut()
                    .expect("order owner")
                    .liquidity_arrivals
                    .remove(&arrival_event)
                {
                    return Err(SUFFIX_SOURCE);
                }
                self.order_command_arrival(event, &command)
            }
            Touch {
                order_id,
                price_ticks,
                ..
            } => {
                if self.modeled_path_lifecycle_enabled() {
                    return Err(SUFFIX_SOURCE);
                }
                let (handle, order) = self.order_snapshot(order_id)?;
                if !order.lifecycle.lifecycle().is_working() {
                    return Ok(());
                }
                self.verify_modeled_suffix_touch(event, symbol, &order, step)?;
                self.fill_modeled_suffix_touch(event, &source, handle, order, price_ticks)
            }
            ModeledBarPathSuffixStepV1::RevisionTouch { .. } => {
                self.execute_lifecycle_touch(event, symbol, &source, step)
            }
            ModeledBarPathSuffixStepV1::RiskObservation { .. }
            | ModeledBarPathSuffixStepV1::Funding { .. }
            | ModeledBarPathSuffixStepV1::Maintenance { .. } => Err(SUFFIX_SOURCE),
        }
    }

    pub(super) fn modeled_suffix_capacity(
        &self,
        source: &Source,
        symbol: u32,
    ) -> FinancialResult<i64> {
        self.order_execution
            .as_ref()
            .expect("order owner")
            .liquidity
            .as_ref()
            .expect("liquidity")
            .modeled_bar_path_available(symbol, source.epoch, source.sequence, source.close_at)
    }

    pub(super) fn fill_modeled_suffix_touch(
        &mut self,
        event: &CarryEventV1,
        source: &Source,
        handle: quantbt_domain::ids::OrderHandle,
        order: NativeOrderV1,
        price_ticks: i64,
    ) -> FinancialResult<()> {
        let symbol = order.place.symbol;
        let remaining = self.modeled_suffix_capacity(source, symbol)?;
        if remaining == 0 {
            return Ok(());
        }
        if self.would_self_trade_at(&order, Some((price_ticks, remaining)))? {
            return self.terminate_order(event, order.place.order_id, "STP_CANCEL_TAKER");
        }
        let side = -order.place.side;
        self.fill_depth_order_with_remainder(
            event,
            handle,
            order,
            &[BookLevelV1 {
                side,
                price_ticks,
                lots: remaining,
            }],
            OrderLiquidityRoleV1::Taker,
            DepthFillPolicy {
                debit: DepthDebit::ModeledBarPath {
                    symbol,
                    epoch: source.epoch,
                    sequence: source.sequence,
                },
                cancel_remainder: None,
            },
        )?;
        Ok(())
    }

    pub(super) fn verify_modeled_suffix_touch(
        &self,
        event: &CarryEventV1,
        symbol: u32,
        order: &NativeOrderV1,
        step: &ModeledBarPathSuffixStepV1,
    ) -> FinancialResult<Option<i64>> {
        let ModeledBarPathSuffixStepV1::Touch { arrival_event, .. } = *step else {
            return Err(SUFFIX_SOURCE);
        };
        let source = self.modeled_suffix_source(event, symbol)?;
        let revision = order.lifecycle.current_revision().ok_or(SUFFIX_SOURCE)?;
        let (boundary, arrival_at) = if let Some(id) = arrival_event {
            let (at, command) = self.modeled_suffix_arrival(id)?;
            if !matches!(&command.kind, OrderCommandKindV1::Place(place) if place == &order.place)
                || revision.effective_at.0 != source.close_at
                || command.command_id != revision.command.0
            {
                return Err(SUFFIX_SOURCE);
            }
            (source.arrival_boundary(at)?, Some(at))
        } else {
            if revision.effective_at.0 > source.open_at {
                return Err(SUFFIX_SOURCE);
            }
            (
                BarPathBoundary {
                    start: BarPath::open(),
                    include_start: true,
                },
                None,
            )
        };
        source.check_touch(symbol, &order.place, boundary, step)?;
        Ok(arrival_at)
    }

    pub(in crate::account::carry) fn validate_modeled_suffix_checkpoint(
        &self,
    ) -> FinancialResult<()> {
        let Some((open, end)) = self.modeled_path_suffix_bounds() else {
            return Ok(());
        };
        let mut pending = std::collections::BTreeSet::new();
        let mut revision_touches = BTreeSet::new();
        for row in self.economic.values() {
            if let CarryActionV1::Order(
                OrderActionV1::ModeledBarPathSuffixStepV1 {
                    symbol,
                    step:
                        step @ ModeledBarPathSuffixStepV1::RevisionTouch {
                            order_id,
                            revision_id,
                            arrival_event,
                            ..
                        },
                    ..
                }
                | OrderActionV1::ModeledBarProtectionVisitV1 {
                    symbol,
                    action:
                        ModeledBarProtectionActionV1::Plain(
                            step @ ModeledBarPathSuffixStepV1::RevisionTouch {
                                order_id,
                                revision_id,
                                arrival_event,
                                ..
                            },
                        ),
                    ..
                },
            ) = &row.action
            {
                self.validate_lifecycle_touch_candidate(row, *symbol, step)?;
                let source = self.modeled_suffix_source(row, *symbol)?;
                if !revision_touches.insert((
                    source.event_id,
                    *order_id,
                    *revision_id,
                    *arrival_event,
                )) {
                    return Err(SUFFIX_SOURCE);
                }
            }
            if let CarryActionV1::Order(
                OrderActionV1::ModeledBarPathSuffixStepV1 {
                    symbol,
                    step:
                        step @ ModeledBarPathSuffixStepV1::Touch {
                            order_id,
                            arrival_event,
                            ..
                        },
                    ..
                }
                | OrderActionV1::ModeledBarProtectionVisitV1 {
                    symbol,
                    action:
                        ModeledBarProtectionActionV1::Plain(
                            step @ ModeledBarPathSuffixStepV1::Touch {
                                order_id,
                                arrival_event,
                                ..
                            },
                        ),
                    ..
                },
            ) = &row.action
            {
                if self.modeled_path_lifecycle_enabled() {
                    return Err(SUFFIX_SOURCE);
                }
                if let Some(id) = arrival_event {
                    // A queued touch can outlive a rejected admission. Check
                    // its source geometry using the retained submitted Place.
                    let source = self.modeled_suffix_source(row, *symbol)?;
                    let (at, command) = self.modeled_suffix_arrival(*id)?;
                    let OrderCommandKindV1::Place(place) = &command.kind else {
                        return Err(SUFFIX_SOURCE);
                    };
                    source.check_touch(*symbol, place, source.arrival_boundary(at)?, step)?;
                } else {
                    let (_, order) = self.order_snapshot(*order_id)?;
                    self.verify_modeled_suffix_touch(row, *symbol, &order, step)?;
                }
            }
            if !self
                .clock
                .registered_dispatch_v1(row.event_id)
                .is_some_and(|(_, serial)| serial.is_some())
            {
                continue;
            }
            match &row.action {
                CarryActionV1::Order(OrderActionV1::CommandArrival(_))
                    if (open..end).contains(&row.economic_at) =>
                {
                    pending.insert(row.event_id);
                }
                CarryActionV1::Order(
                    OrderActionV1::ModeledBarPathSuffixStepV1 {
                        symbol,
                        step: ModeledBarPathSuffixStepV1::Admit { arrival_event },
                        ..
                    }
                    | OrderActionV1::ModeledBarProtectionVisitV1 {
                        symbol,
                        action:
                            ModeledBarProtectionActionV1::Plain(ModeledBarPathSuffixStepV1::Admit {
                                arrival_event,
                            }),
                        ..
                    },
                ) => {
                    let source = self.modeled_suffix_source(row, *symbol)?;
                    let (at, _) = self.modeled_suffix_arrival(*arrival_event)?;
                    source.arrival_boundary(at)?;
                    if !pending.remove(arrival_event) {
                        return Err(SUFFIX_SOURCE);
                    }
                }
                _ => {}
            }
        }
        if pending
            != self
                .order_execution
                .as_ref()
                .expect("order owner")
                .liquidity_arrivals
        {
            return Err(SUFFIX_SOURCE);
        }
        self.validate_modeled_protection_history()?;
        self.modeled_bar_path_fills_v1()?;
        Ok(())
    }
}
