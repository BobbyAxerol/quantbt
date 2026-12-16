use crate::{
    account::{carry::*, native_currency::*},
    orders::{IndexOrderState, execution_v1::*},
    session::causal_clock::*,
};
use quantbt_domain::ids::{ExternalOrderId, OrderHandle, SymbolId, TimestampNs};

impl CarrySessionV1 {
    pub(super) fn preflight_order_install(
        &self,
        reports: usize,
        operations: usize,
    ) -> FinancialResult<()> {
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        state
            .generation
            .checked_add(reports as u64)
            .and_then(|value| value.checked_add(1))
            .ok_or(FinancialErrorV1::Overflow)?;
        state
            .next_operation
            .checked_add(operations as u64)
            .filter(|end| *end < (1 << 62))
            .ok_or(FinancialErrorV1::Capacity)?;
        Ok(())
    }
    pub(super) fn order_snapshot(&self, id: u64) -> FinancialResult<(OrderHandle, NativeOrderV1)> {
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let handle = state
            .aliases
            .resolve(i64::try_from(id).map_err(|_| FinancialErrorV1::InvalidInput("order ID"))?)
            .ok_or(FinancialErrorV1::InvalidInput("unknown order"))?;
        Ok((
            handle,
            state
                .orders
                .get(handle)
                .ok_or(FinancialErrorV1::InvalidInput("stale order handle"))?
                .clone(),
        ))
    }

    pub(super) fn install_order(
        &mut self,
        handle: OrderHandle,
        order: NativeOrderV1,
    ) -> FinancialResult<()> {
        let at = self.dispatch_times.map(|times| times.available.0);
        let state = self
            .order_execution
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if !state.orders.contains(handle) {
            return Err(FinancialErrorV1::StalePreview);
        }
        let generation = state
            .generation
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        if !order.lifecycle.lifecycle().is_working()
            && let Some(at) = at
        {
            state.liquidity_queue.cancel(order.place.order_id, at)?;
        }
        state.indexes.remove(handle);
        state.indexes.insert(
            handle,
            IndexOrderState {
                symbol: SymbolId(order.place.symbol),
                active: order.lifecycle.lifecycle().is_working(),
                waiting_parent: false,
                sequence: order.sequence,
                parent_id: ExternalOrderId(-1),
                oco_id: -1,
                expire_bar: None,
            },
        );
        *state
            .orders
            .get_mut(handle)
            .expect("validated order handle") = order;
        state.generation = generation;
        Ok(())
    }

    pub(super) fn order_ordinal(
        &self,
    ) -> FinancialResult<crate::orders::lifecycle_v1::EconomicOrdinalV1> {
        self.order_ordinal_at_dispatch(self.clock.dispatched_count())
    }

    pub(super) fn order_ordinal_at_dispatch(
        &self,
        dispatched_count: usize,
    ) -> FinancialResult<crate::orders::lifecycle_v1::EconomicOrdinalV1> {
        u64::try_from(dispatched_count)
            .ok()
            .and_then(|n| {
                n.checked_add(
                    self.imported_working_orders()
                        .map_or(0, |value| value.ordinal_offset),
                )
            })
            .and_then(|n| {
                n.checked_mul(
                    if self
                        .order_execution
                        .as_ref()
                        .is_some_and(|order| order.liquidity.is_some())
                    {
                        4096
                    } else {
                        4
                    },
                )
            })
            .map(crate::orders::lifecycle_v1::EconomicOrdinalV1)
            .ok_or(FinancialErrorV1::Overflow)
    }

    pub(super) fn order_operation(
        &self,
        offset: u64,
        event: &CarryEventV1,
        kind: FinancialOperationKindV1,
    ) -> FinancialResult<FinancialOperationV1> {
        self.order_operation_at(
            offset,
            event.event_id,
            event.economic_at,
            event.available_at,
            kind,
        )
    }

    pub(super) fn order_operation_at(
        &self,
        offset: u64,
        cause: u64,
        economic_at: i64,
        available_at: i64,
        kind: FinancialOperationKindV1,
    ) -> FinancialResult<FinancialOperationV1> {
        let start = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?
            .next_operation;
        let id = start
            .checked_add(offset)
            .filter(|id| *id < (1 << 62))
            .ok_or(FinancialErrorV1::Capacity)?;
        Ok(FinancialOperationV1 {
            operation_id: id,
            source_event_id: id,
            causation_id: Some(cause),
            correlation_id: cause,
            economic_at,
            available_at,
            definition_revision: 0,
            revision: 0,
            kind,
            fees: vec![],
            reservation: None,
        })
    }

    pub(super) fn consume_order_operations(&mut self, count: usize) -> FinancialResult<()> {
        let state = self
            .order_execution
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        state.next_operation = state
            .next_operation
            .checked_add(count as u64)
            .filter(|id| *id < (1 << 62))
            .ok_or(FinancialErrorV1::Capacity)?;
        Ok(())
    }
}

pub(super) fn event_times(event: &CarryEventV1) -> EventTimesV1 {
    EventTimesV1 {
        economic: TimestampNs(event.economic_at),
        available: TimestampNs(event.available_at),
        received: TimestampNs(event.received_at),
    }
}

pub(super) fn order_error(_: crate::orders::lifecycle_v1::OrderErrorV1) -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("invalid order lifecycle transition")
}
