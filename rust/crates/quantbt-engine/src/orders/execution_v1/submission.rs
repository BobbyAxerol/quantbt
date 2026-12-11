//! Callback staging touches order metadata only. Scheduling/admission/finance
//! remain with the native owner; a prepared batch has no external effects.

use super::{campaign_slots::CampaignSlotPreview, state::NativeOrderV1, *};
use crate::{
    account::native_currency::{FinancialErrorV1, FinancialResult},
    orders::{
        IndexOrderState,
        budget_v1::OrderQuoteBudgetV1,
        lifecycle_v1::{
            CommandIdV1, CommandKindV1, CommandRequestV1, HistoryLimitsV1, OrderErrorV1, OrderIdV1,
            OrderRevisionIdV1, OrderTermsV1, SingleOrderV1, TaskIdV1,
        },
    },
};
use quantbt_domain::ids::{ExternalOrderId, OrderHandle, SymbolId, TimestampNs};
use std::collections::BTreeMap;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(crate) struct SubmittedCommandV1 {
    pub command: OrderCommandV1,
    pub requested_at: i64,
    #[serde(with = "crate::checkpoint_codec::labels::optional")]
    pub early_rejection: Option<crate::checkpoint_codec::labels::Label>,
}

pub(crate) struct PreparedOrderSubmissionsV1 {
    owner: u64,
    generation: u64,
    commands: Vec<SubmittedCommandV1>,
    updates: BTreeMap<u64, (Option<OrderHandle>, NativeOrderV1)>,
    next_priority: u64,
}

impl PreparedOrderSubmissionsV1 {
    pub(crate) fn commands(&self) -> &[SubmittedCommandV1] {
        &self.commands
    }
}

impl OrderExecutionStateV1 {
    /// Validate the entire unsubmitted structural batch and stage only touched
    /// order records. No financial-account or whole-run order-state clone.
    pub(crate) fn prepare_submissions(
        &self,
        commands: &[OrderCommandV1],
        at: i64,
    ) -> FinancialResult<PreparedOrderSubmissionsV1> {
        self.prepare_submissions_with_campaign_slots(commands, at, None)
    }

    pub(crate) fn prepare_submissions_with_campaign_slots(
        &self,
        commands: &[OrderCommandV1],
        at: i64,
        policy: Option<CampaignEntrySlotsV1>,
    ) -> FinancialResult<PreparedOrderSubmissionsV1> {
        if commands.len() > self.profile.maximum_commands_per_callback || self.callback_failed {
            return Err(FinancialErrorV1::InvalidInput(
                "order callback command bound/state",
            ));
        }
        let mut seen = BTreeMap::new();
        let mut batch = PreparedOrderSubmissionsV1 {
            owner: self.owner,
            generation: self.generation,
            commands: Vec::new(),
            updates: BTreeMap::new(),
            next_priority: self.next_priority,
        };
        let mut slots = policy
            .map(|policy| CampaignSlotPreview::from_orders(policy, self))
            .transpose()?;
        for command in commands {
            validate_command_shape(command)?;
            if let Some(old) = seen.insert(command.command_id, command) {
                if old != command {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                continue;
            }
            if let Some(old) = self.commands.get(&command.command_id) {
                if &old.command != command {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
                continue;
            }
            if let Some(reason) = self.close_all_command_guard(command)? {
                batch.commands.push(SubmittedCommandV1 {
                    command: command.clone(),
                    requested_at: at,
                    early_rejection: Some(reason),
                });
                continue;
            }
            let (order_id, request_kind) = command_request(command)?;
            let handle = self.aliases.resolve(order_id as i64);
            let rejection = match &command.kind {
                OrderCommandKindV1::Place(place) => {
                    if handle.is_some() || batch.updates.contains_key(&order_id) {
                        Some("ORDER_ID_ALREADY_USED")
                    } else if let Some(reason) =
                        slots.as_mut().and_then(|preview| preview.try_place(place))
                    {
                        Some(reason)
                    } else {
                        let limits = HistoryLimitsV1 {
                            commands: self.profile.maximum_reports_per_order,
                            accepted_revisions: self.profile.maximum_reports_per_order,
                            reports: self.profile.maximum_reports_per_order,
                        };
                        let mut lifecycle = SingleOrderV1::new(
                            OrderIdV1(order_id),
                            TaskIdV1(place.task_id),
                            self.profile.report_mode,
                            limits,
                        )
                        .map_err(|_| FinancialErrorV1::InvalidInput("order history limits"))?;
                        lifecycle
                            .request(CommandRequestV1 {
                                order: OrderIdV1(order_id),
                                id: CommandIdV1(command.command_id),
                                requested_at: TimestampNs(at),
                                kind: request_kind,
                            })
                            .map_err(|_| {
                                FinancialErrorV1::InvalidInput("order submit transition")
                            })?;
                        let quote_budget = match place.demand {
                            OrderDemandV1::Lots(_) => None,
                            OrderDemandV1::Quote { count, mode } => Some(OrderQuoteBudgetV1 {
                                target_count: count,
                                spent_notional_count: 0,
                                spent_quote_fee_debit_count: 0,
                                mode,
                            }),
                        };
                        let sequence = batch.next_priority;
                        batch.next_priority =
                            sequence.checked_add(1).ok_or(FinancialErrorV1::Overflow)?;
                        batch.updates.insert(
                            order_id,
                            (
                                None,
                                NativeOrderV1 {
                                    place: place.clone(),
                                    lifecycle,
                                    quote_budget,
                                    actual_fill_lots: 0,
                                    reservation_id: None,
                                    sequence,
                                    reserve_price_ticks: 0,
                                    last_command_id: command.command_id,
                                },
                            ),
                        );
                        None
                    }
                }
                _ => {
                    if !batch.updates.contains_key(&order_id)
                        && let Some(handle) = handle
                    {
                        let old = self
                            .orders
                            .get(handle)
                            .ok_or(FinancialErrorV1::InvalidInput("stale order alias"))?;
                        batch.updates.insert(order_id, (Some(handle), old.clone()));
                    }
                    match batch.updates.get_mut(&order_id) {
                        None => Some("UNKNOWN_ORDER"),
                        Some((_, order)) => {
                            let request_kind = if let OrderCommandKindV1::Amend {
                                revision_id,
                                total,
                                price_ticks,
                                ..
                            } = command.kind
                            {
                                if policy.is_some()
                                    && order.place.reduce_only
                                    && total != order.place.demand
                                {
                                    batch.commands.push(SubmittedCommandV1 {
                                        command: command.clone(),
                                        requested_at: at,
                                        early_rejection: Some("CAMPAIGN_CLOSE_QUANTITY_AMEND"),
                                    });
                                    continue;
                                }
                                if std::mem::discriminant(&total)
                                    != std::mem::discriminant(&order.place.demand)
                                    || matches!((total, order.place.demand), (OrderDemandV1::Quote {mode: left, ..}, OrderDemandV1::Quote {mode: right, ..}) if left != right)
                                {
                                    batch.commands.push(SubmittedCommandV1 {
                                        command: command.clone(),
                                        requested_at: at,
                                        early_rejection: Some(
                                            "ORDER_DEMAND_UNIT_CHANGE_UNSUPPORTED",
                                        ),
                                    });
                                    continue;
                                }
                                let old_price = match order.place.style {
                                    OrderStyleV1::Market => None,
                                    OrderStyleV1::Limit { price_ticks } => Some(price_ticks),
                                };
                                if old_price.is_none() && price_ticks.is_some() {
                                    batch.commands.push(SubmittedCommandV1 {
                                        command: command.clone(),
                                        requested_at: at,
                                        early_rejection: Some("PRICE_AMEND_REQUIRES_LIMIT"),
                                    });
                                    continue;
                                }
                                let total = match total {
                                    OrderDemandV1::Lots(count)
                                    | OrderDemandV1::Quote { count, .. } => count as u64,
                                };
                                CommandKindV1::Amend {
                                    revision: OrderRevisionIdV1(revision_id),
                                    terms: OrderTermsV1 {
                                        total,
                                        price_count: price_ticks.or(old_price),
                                    },
                                }
                            } else {
                                request_kind
                            };
                            match order.lifecycle.request(CommandRequestV1 {
                                order: OrderIdV1(order_id),
                                id: CommandIdV1(command.command_id),
                                requested_at: TimestampNs(at),
                                kind: request_kind,
                            }) {
                                Ok(_) => {
                                    order.last_command_id = command.command_id;
                                    None
                                }
                                Err(OrderErrorV1::ActionAlreadyPending) => {
                                    Some("ORDER_ACTION_ALREADY_PENDING")
                                }
                                Err(OrderErrorV1::InvalidTransition) => Some("ORDER_NOT_WORKING"),
                                Err(OrderErrorV1::RevisionReused(_)) => {
                                    Some("ORDER_REVISION_ALREADY_USED")
                                }
                                Err(OrderErrorV1::CapacityExceeded(_)) => {
                                    Some("ORDER_HISTORY_CAPACITY")
                                }
                                Err(_) => {
                                    return Err(FinancialErrorV1::InvalidInput(
                                        "order command transition",
                                    ));
                                }
                            }
                        }
                    }
                }
            };
            batch.commands.push(SubmittedCommandV1 {
                command: command.clone(),
                requested_at: at,
                early_rejection: rejection,
            });
        }
        let new_orders = batch
            .updates
            .values()
            .filter(|(handle, _)| handle.is_none())
            .count();
        self.check_submission_capacity(new_orders, batch.commands.len())?;
        Ok(batch)
    }

    pub(crate) fn check_submission_capacity(
        &self,
        new_orders: usize,
        new_commands: usize,
    ) -> FinancialResult<()> {
        if self
            .orders
            .len()
            .checked_add(new_orders)
            .is_none_or(|n| n > self.profile.maximum_orders)
            || self
                .commands
                .len()
                .checked_add(new_commands)
                .is_none_or(|n| {
                    n > self.profile.maximum_orders * self.profile.maximum_reports_per_order
                })
        {
            return Err(FinancialErrorV1::Capacity);
        }
        Ok(())
    }

    /// The owner first preflights the corresponding clock batch, then commits
    /// this bounded metadata transaction. No exchange acceptance is inferred.
    pub(crate) fn commit_submissions(
        &mut self,
        batch: PreparedOrderSubmissionsV1,
    ) -> FinancialResult<Vec<SubmittedCommandV1>> {
        if batch.owner != self.owner || batch.generation != self.generation {
            return Err(FinancialErrorV1::StalePreview);
        }
        if batch.commands.is_empty() && batch.updates.is_empty() {
            return Ok(Vec::new());
        }
        let next_generation = self
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        if batch.updates.iter().any(|(&id, (handle, _))| match handle {
            Some(handle) => !self.orders.contains(*handle),
            None => self.aliases.resolve(id as i64).is_some(),
        }) {
            return Err(FinancialErrorV1::StalePreview);
        }
        for (order_id, (handle, order)) in batch.updates {
            if let Some(handle) = handle {
                *self
                    .orders
                    .get_mut(handle)
                    .ok_or(FinancialErrorV1::InvalidInput("stale prepared order"))? = order;
            } else {
                let index = IndexOrderState {
                    symbol: SymbolId(order.place.symbol),
                    active: false,
                    waiting_parent: false,
                    sequence: order.sequence,
                    parent_id: ExternalOrderId(-1),
                    oco_id: -1,
                    expire_bar: None,
                };
                let handle = self
                    .orders
                    .insert(order)
                    .map_err(|_| FinancialErrorV1::Capacity)?;
                self.aliases.bind_all(handle, &[order_id as i64]);
                self.indexes.insert(handle, index);
            }
        }
        self.next_priority = batch.next_priority;
        self.generation = next_generation;
        for row in &batch.commands {
            self.commands.insert(row.command.command_id, row.clone());
        }
        Ok(batch.commands)
    }
}

#[cfg(test)]
#[path = "submission_tests.rs"]
mod tests;

fn validate_command_shape(command: &OrderCommandV1) -> FinancialResult<()> {
    let positive_demand = |demand: OrderDemandV1| match demand {
        OrderDemandV1::Lots(count) | OrderDemandV1::Quote { count, .. } => count > 0,
    };
    let order_id = match &command.kind {
        OrderCommandKindV1::Place(place) => {
            if ![-1, 1].contains(&place.side)
                || !positive_demand(place.demand)
                || matches!(place.style, OrderStyleV1::Limit {price_ticks} if price_ticks <= 0)
            {
                return Err(FinancialErrorV1::InvalidInput("order place shape"));
            }
            place.order_id
        }
        OrderCommandKindV1::Cancel { order_id } => *order_id,
        OrderCommandKindV1::Amend {
            order_id,
            total,
            price_ticks,
            ..
        } => {
            if !positive_demand(*total) || price_ticks.is_some_and(|price| price <= 0) {
                return Err(FinancialErrorV1::InvalidInput("order amend shape"));
            }
            *order_id
        }
    };
    if order_id > i64::MAX as u64 {
        return Err(FinancialErrorV1::InvalidInput("order alias range"));
    }
    Ok(())
}

fn command_request(command: &OrderCommandV1) -> FinancialResult<(u64, CommandKindV1)> {
    let terms = |demand: OrderDemandV1, price_count: Option<i64>| -> OrderTermsV1 {
        let total = match demand {
            OrderDemandV1::Lots(count) | OrderDemandV1::Quote { count, .. } => count as u64,
        };
        OrderTermsV1 { total, price_count }
    };
    Ok(match &command.kind {
        OrderCommandKindV1::Place(place) => (
            place.order_id,
            CommandKindV1::Submit {
                revision: OrderRevisionIdV1(place.revision_id),
                terms: terms(
                    place.demand,
                    match place.style {
                        OrderStyleV1::Market => None,
                        OrderStyleV1::Limit { price_ticks } => Some(price_ticks),
                    },
                ),
            },
        ),
        OrderCommandKindV1::Cancel { order_id } => (*order_id, CommandKindV1::Cancel),
        OrderCommandKindV1::Amend {
            order_id,
            revision_id,
            total,
            price_ticks,
        } => (
            *order_id,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(*revision_id),
                terms: terms(*total, *price_ticks),
            },
        ),
    })
}
