use super::*;
use crate::orders::lifecycle_v1::LifecycleV1;

impl CarrySessionV1 {
    pub(in crate::account::carry::orders) fn guard_close_all_action(
        &self,
        action: &OrderActionV1,
    ) -> FinancialResult<()> {
        let Some(order) = &self.order_execution else {
            return Ok(());
        };
        if order.close_all.is_empty() {
            return Ok(());
        }
        match action {
            OrderActionV1::ConfigureAlgorithms(_)
            | OrderActionV1::ConfigurePackages(_)
            | OrderActionV1::ConfigurePackagesControlled { .. }
            | OrderActionV1::ConfigurePackagesBudgeted { .. }
            | OrderActionV1::ConfigurePackageParentControls(_)
            | OrderActionV1::ConfigureBarController(_)
            | OrderActionV1::ConfigureBarControllerV2 { .. }
            | OrderActionV1::ConfigureBusinessResponses(_)
            | OrderActionV1::ObservedReport { .. }
            | OrderActionV1::ObservedCorrectionGroup(_)
            | OrderActionV1::ObservedCorrectionBatch(_) => {
                invalid("close-all exclusive modeled execution authority")
            }
            OrderActionV1::Definition { definition, .. }
                if order.close_all.values().any(|s| {
                    s.spec().symbol == definition.binding.symbol
                        || definition.binding.kind
                            == (OrderInstrumentKindV1::Position {
                                instrument: s.spec().instrument,
                            })
                }) =>
            {
                invalid("close-all bound definition change unsupported")
            }
            _ => Ok(()),
        }
    }

    pub(in crate::account::carry::orders) fn guard_close_all_external_commands(
        &self,
        commands: &[OrderCommandV1],
    ) -> FinancialResult<()> {
        let Some(order) = &self.order_execution else {
            return Ok(());
        };
        for command in commands {
            let id = match &command.kind {
                OrderCommandKindV1::Place(p) => p.order_id,
                OrderCommandKindV1::Cancel { order_id }
                | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
            };
            for state in order.close_all.values() {
                let s = state.spec();
                if id == s.order_id
                    || (s.command_id_base..=s.command_id_base + 1).contains(&command.command_id)
                    || matches!(&command.kind, OrderCommandKindV1::Place(p) if p.task_id == s.task_id)
                {
                    return invalid("external command overlaps close-all namespace");
                }
            }
        }
        Ok(())
    }
}

impl OrderExecutionStateV1 {
    pub(crate) fn close_all_command_guard(
        &self,
        command: &OrderCommandV1,
    ) -> FinancialResult<Option<&'static str>> {
        let place = match &command.kind {
            OrderCommandKindV1::Place(p) => Some(p),
            OrderCommandKindV1::Amend { order_id, .. } => self
                .aliases
                .resolve(*order_id as i64)
                .and_then(|h| self.orders.get(h))
                .map(|o| &o.place),
            OrderCommandKindV1::Cancel { .. } => None,
        };
        let target = match &command.kind {
            OrderCommandKindV1::Place(p) => p.order_id,
            OrderCommandKindV1::Cancel { order_id }
            | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
        };
        for state in self.close_all.values() {
            let s = state.spec();
            let reserved = target == s.order_id
                || (s.command_id_base..=s.command_id_base + 1).contains(&command.command_id)
                || place.is_some_and(|p| p.task_id == s.task_id);
            if reserved {
                if state.place_command().as_ref() != Some(command)
                    && state.cancel_command() != *command
                {
                    return invalid("close-all reserved child/command mutation");
                }
            } else if state.owns_active_commitment()
                && place.is_some_and(|p| {
                    p.account == s.account
                        && p.side == s.side
                        && self.bindings.get(&p.symbol).is_some_and(|b| {
                            b.kind
                                == (OrderInstrumentKindV1::Position {
                                    instrument: s.instrument,
                                })
                        })
                })
            {
                return Ok(Some("CLOSE_ALL_COMPETING_REDUCING_COMMITMENT"));
            }
        }
        Ok(None)
    }

    pub(super) fn competing_close_all_exit(&self, state: &CloseAllStateV1) -> bool {
        let s = state.spec();
        self.close_all.values().any(|other| {
            other.spec().policy_id != s.policy_id
                && other.spec().account == s.account
                && other.spec().instrument == s.instrument
                && other.owns_active_commitment()
        }) || self.orders.iter().any(|(_, order)| {
            order.place.order_id != s.order_id
                && order.place.account == s.account
                && self.bindings.get(&order.place.symbol).is_some_and(|b| {
                    b.kind
                        == (OrderInstrumentKindV1::Position {
                            instrument: s.instrument,
                        })
                })
                && order.place.side == s.side
                && !matches!(order.lifecycle.lifecycle(), LifecycleV1::Terminal(_))
                && (order.lifecycle.lifecycle().is_working()
                    || order.lifecycle.pending_action().is_some())
        })
    }
}
