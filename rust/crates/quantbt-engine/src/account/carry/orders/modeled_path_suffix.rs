//! Order execution over an explicitly modeled intraminute suffix.

use super::{
    bar_path::{BarPath, BarPathBoundary, BarPathCursor},
    depth_fills::{DepthDebit, DepthFillPolicy},
    metadata::event_times,
    modeled_path_execution::limit_touch_from,
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::*},
    session::causal_clock::ActorV1,
};

const SUFFIX_SOURCE: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("MODELED_BAR_PATH_SUFFIX_SOURCE");

struct Source {
    event_id: u64,
    open_at: i64,
    close_at: i64,
    epoch: u64,
    sequence: u64,
    geometry: BarPath,
}

impl Source {
    fn arrival_boundary(&self, at: i64) -> FinancialResult<BarPathBoundary> {
        self.geometry
            .arrival_boundary(self.open_at, self.close_at, at)
            .ok_or(SUFFIX_SOURCE)
    }
}

#[derive(PartialEq, Eq, PartialOrd, Ord)]
struct StepOrder {
    cursor: BarPathCursor,
    arrival_step: bool,
    priority_at: i64,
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

    fn modeled_suffix_source(&self, event: &CarryEventV1, symbol: u32) -> FinancialResult<Source> {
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

    fn modeled_suffix_arrival(&self, id: u64) -> FinancialResult<(i64, &OrderCommandV1)> {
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
        let mut steps = Vec::new();
        let full = BarPathBoundary {
            start: BarPath::open(),
            include_start: true,
        };
        for (rank, handle) in state.indexes.active_priority_iter().enumerate() {
            let Some(order) = state.orders.get(handle) else {
                continue;
            };
            if order.place.symbol == symbol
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
                        priority: rank as u64,
                    },
                    Touch {
                        order_id: order.place.order_id,
                        arrival_event: None,
                        segment: touch.cursor.segment,
                        distance_ticks: touch.cursor.distance_ticks,
                        price_ticks: touch.price_ticks,
                    },
                ));
            }
        }
        for &arrival_event in &state.liquidity_arrivals {
            let (at, command) = self.modeled_suffix_arrival(arrival_event)?;
            if at >= source.close_at {
                continue;
            }
            let bound = source.arrival_boundary(at)?;
            steps.push((
                StepOrder {
                    cursor: bound.start,
                    arrival_step: true,
                    priority_at: at,
                    priority: arrival_event,
                },
                Admit { arrival_event },
            ));
            let submitted = state
                .commands
                .get(&command.command_id)
                .ok_or(SUFFIX_SOURCE)?;
            let OrderCommandKindV1::Place(place) = &command.kind else {
                return Err(SUFFIX_SOURCE);
            };
            if submitted.early_rejection.is_none()
                && place.symbol == symbol
                && let Some(touch) = limit_touch_from(&source.geometry, place, bound)?
            {
                steps.push((
                    StepOrder {
                        cursor: touch.cursor,
                        arrival_step: false,
                        priority_at: at,
                        priority: arrival_event,
                    },
                    Touch {
                        order_id: place.order_id,
                        arrival_event: Some(arrival_event),
                        segment: touch.cursor.segment,
                        distance_ticks: touch.cursor.distance_ticks,
                        price_ticks: touch.price_ticks,
                    },
                ));
            }
        }
        steps.sort_unstable_by(|a, b| a.0.cmp(&b.0));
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
                let (handle, order) = self.order_snapshot(order_id)?;
                if !order.lifecycle.lifecycle().is_working() {
                    return Ok(());
                }
                self.verify_modeled_suffix_touch(event, symbol, &order, step)?;
                let state = self.order_execution.as_ref().expect("order owner");
                let remaining = state
                    .liquidity
                    .as_ref()
                    .expect("liquidity")
                    .modeled_bar_path_available(
                        symbol,
                        source.epoch,
                        source.sequence,
                        source.close_at,
                    )?;
                if remaining == 0 {
                    return Ok(());
                }
                if self.would_self_trade(&order)? {
                    return self.terminate_order(event, order_id, "STP_CANCEL_TAKER");
                }
                let level = BookLevelV1 {
                    side: -order.place.side,
                    price_ticks,
                    lots: remaining,
                };
                self.fill_depth_order_with_remainder(
                    event,
                    handle,
                    order,
                    &[level],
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
        }
    }

    pub(super) fn verify_modeled_suffix_touch(
        &self,
        event: &CarryEventV1,
        symbol: u32,
        order: &NativeOrderV1,
        step: &ModeledBarPathSuffixStepV1,
    ) -> FinancialResult<Option<i64>> {
        let ModeledBarPathSuffixStepV1::Touch {
            order_id,
            arrival_event,
            segment,
            distance_ticks,
            price_ticks,
        } = *step
        else {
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
        let touch =
            limit_touch_from(&source.geometry, &order.place, boundary)?.ok_or(SUFFIX_SOURCE)?;
        if order.place.symbol != symbol
            || order.place.order_id != order_id
            || (
                touch.cursor.segment,
                touch.cursor.distance_ticks,
                touch.price_ticks,
            ) != (segment, distance_ticks, price_ticks)
        {
            return Err(SUFFIX_SOURCE);
        }
        Ok(arrival_at)
    }

    pub(in crate::account::carry) fn validate_modeled_suffix_checkpoint(
        &self,
    ) -> FinancialResult<()> {
        let Some((open, end)) = self.modeled_path_suffix_bounds() else {
            return Ok(());
        };
        let mut pending = std::collections::BTreeSet::new();
        for row in self.economic.values() {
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
                CarryActionV1::Order(OrderActionV1::ModeledBarPathSuffixStepV1 {
                    symbol,
                    step: ModeledBarPathSuffixStepV1::Admit { arrival_event },
                    ..
                }) => {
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
        Ok(())
    }
}
