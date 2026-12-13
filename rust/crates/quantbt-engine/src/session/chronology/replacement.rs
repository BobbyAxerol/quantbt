//! Due FOK replacements wait behind orders with earlier matching priority.

use super::*;

pub(in crate::session) struct DeferredFokReplacement {
    pub(in crate::session) frontier: u64,
    pub(in crate::session) target: OrderHandle,
    pub(in crate::session) order: OrderState,
    pub(in crate::session) activation_parent: Option<i64>,
    pub(in crate::session) local_row: usize,
    pub(in crate::session) code: [i64; CODE_WIDTH],
    pub(in crate::session) terminal_slot: Option<usize>,
}

impl FullSession {
    pub(in crate::session) fn chronological_fok_replacement_is_due(
        &self,
        order: &OrderState,
    ) -> bool {
        self.chronology.is_some()
            && order.active
            && i64::from(order.tif) == TIF_FOK
            && (!matches!(
                i64::from(order.order_type),
                ORDER_STOP_MARKET | ORDER_STOP_LIMIT
            ) || self.chronological_fill_decision(order).triggered)
    }

    // Check before mutating the target, including for dormant children.
    pub(in crate::session) fn replacement_expired_at_ingress(&self, order: &OrderState) -> bool {
        let Some(expiry) = order.expires_at_ns else {
            return false;
        };
        let point = self.chronology.as_ref().expect("chronological owner").point;
        let clock = if point.phase == ChronologyPhaseV1::Open {
            point.opening_ns
        } else {
            point.closing_ns
        };
        expiry <= clock
    }

    fn fok_replacement_fill_reject(&self, order: &OrderState) -> Result<i64, String> {
        let decision = self.chronological_fill_decision(order);
        let Some(raw_price) = decision
            .raw_price
            .filter(|_| !self.replacement_expired_at_ingress(order))
        else {
            return Ok(REJECT_FOK_INSUFFICIENT_QUANTITY);
        };
        if !self.owned_ready_to_fill(order) {
            return Ok(12);
        }
        let symbol = order.symbol as usize;
        let requested = self.owned_normalize_quantity(order.qty, symbol)?;
        let mut quantity = order.qty;
        if order.reduce_only() {
            let entitled = self.owned_reduction_position(order, self.positions[symbol]);
            if entitled * f64::from(order.side) >= 0.0 {
                return Ok(REJECT_FOK_INSUFFICIENT_QUANTITY);
            }
            quantity = quantity.min(entitled.abs());
        }
        let quantity = self.owned_executable_quantity(order, quantity)?;
        if quantity <= 0.0 || quantity < requested {
            return Ok(REJECT_FOK_INSUFFICIENT_QUANTITY);
        }
        if self.owned_below_minimum(order, quantity) {
            return Ok(13);
        }
        let fill = self.execution_model.preview_fill(
            FillCostInputV1 {
                symbol,
                side: order.side,
                raw_price,
                requested_qty: quantity,
                bar_volume: self.bar_volumes[symbol],
                contract_multiplier: self.contract_sizes[symbol],
                one_way_fee_rate: self.fee_rates[symbol],
                apply_price_cost: decision.apply_price_cost,
            },
            &self.liquidity_ledger,
        )?;
        let Some(mut fill) = fill.filter(|fill| fill.quantity >= requested) else {
            return Ok(REJECT_FOK_INSUFFICIENT_QUANTITY);
        };
        self.price_grid_fill(symbol, &mut fill);
        self.chronological_fill_reject(
            order,
            fill.quantity * f64::from(order.side),
            fill.price,
            fill.fee,
        )
    }

    pub(in crate::session) fn match_fok_replacement(
        &mut self,
        replacement: DeferredFokReplacement,
        sink: &mut DetailSink<'_>,
    ) -> Result<Option<OrderHandle>, String> {
        let code = &replacement.code;
        let target_id = code[7];
        let old = replacement.target;
        let order = replacement.order;
        let start = counts(sink).0;
        let mut reject = self.owned_command_reject(code);
        if reject == REJECT_NONE {
            reject = if self.liquidated
                || self.find_pending(target_id) != Some(old)
                || self
                    .find_pending(order.order_id)
                    .is_some_and(|handle| handle != old)
            {
                REJECT_UNKNOWN_ORDER
            } else {
                self.fok_replacement_fill_reject(&order)?
            };
        }
        if let Some(terminal) = &mut self.terminal_capture {
            terminal.current_slot = replacement.terminal_slot;
        }
        let handle = if reject == REJECT_NONE {
            let mut aliases = self.order_aliases.aliases_for(old);
            for id in [target_id, order.order_id] {
                if !aliases.contains(&id) {
                    aliases.push(id);
                }
            }
            Some(self.commit_chronological_replacement(
                old,
                order,
                &aliases,
                target_id,
                replacement.activation_parent,
                sink,
            )?)
        } else {
            Self::add_event_with_reject(
                sink,
                EVENT_REJECT,
                STATUS_REJECTED,
                order.order_id,
                target_id,
                i64::from(order.symbol),
                reject,
            );
            None
        };
        if let Some(terminal) = &mut self.terminal_capture {
            terminal.finish_command(ACTION_REPLACE, reject != REJECT_NONE, reject, 0);
        }
        self.finish_chronological_command(
            replacement.local_row,
            code,
            reject == REJECT_NONE,
            reject,
            0,
            start,
            counts(sink).0,
        )?;
        Ok(handle)
    }

    pub(in crate::session) fn commit_chronological_replacement(
        &mut self,
        old: OrderHandle,
        order: OrderState,
        aliases: &[i64],
        target_id: i64,
        activation_parent: Option<i64>,
        sink: &mut DetailSink<'_>,
    ) -> Result<OrderHandle, String> {
        self.check_order_ambiguity_capacity()?;
        self.release_order_observed(old, STATUS_CANCELED, EVENT_REPLACE, 0.0, 0, counts(sink))?;
        // The target just released one slot in the same arena.
        let handle = self
            .insert_order(order, aliases)?
            .ok_or_else(|| "replacement lost the released order slot".to_owned())?;
        self.record_chronological_order_handle(handle, counts(sink), EVENT_REPLACE);
        let symbol = i64::from(order.symbol);
        Self::add_event(
            sink,
            EVENT_REPLACE,
            STATUS_PENDING,
            order.order_id,
            target_id,
            symbol,
        );
        if let Some(parent) = activation_parent {
            self.record_chronological_order_handle(handle, counts(sink), EVENT_ACTIVATE);
            Self::add_event(
                sink,
                EVENT_ACTIVATE,
                STATUS_PENDING,
                order.order_id,
                parent,
                symbol,
            );
        }
        Ok(handle)
    }
}
