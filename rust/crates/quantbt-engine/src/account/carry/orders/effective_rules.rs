//! Effective rule metadata over the existing order/financial mutation owner.
use super::depth_definition::DepthPriceRules;
use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::{effective_rules::*, *},
};
use quantbt_domain::ids::{AccountId, CurrencyId};

impl CarrySessionV1 {
    pub(super) fn configure_order_fees(
        &mut self,
        scope: FeeVolumeScopeV1,
        opening_count: i64,
        schedules: &[EffectiveFeeScheduleV1],
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if !order.commands.is_empty()
            || order
                .fee_rules
                .contains_key(&(scope.account, scope.currency))
            || order.fee_rules.len() >= 16
        {
            return Err(FinancialErrorV1::InvalidInput(
                "fee profile configuration lifetime",
            ));
        }
        if !order.bindings.values().any(|binding| {
            self.order_quote_currency(binding)
                .is_ok_and(|currency| currency == scope.currency)
        }) {
            return Err(FinancialErrorV1::InvalidInput(
                "fee volume scope has no quote/settlement binding",
            ));
        }
        if self.financial.values().any(|op| {
            matches!(
                op.kind,
                FinancialOperationKindV1::SpotFill { .. }
                    | FinancialOperationKindV1::PositionFill { .. }
            )
        }) {
            return Err(FinancialErrorV1::InvalidInput(
                "fee-volume profile requires order-bound executions; direct market facts need explicit volume reconciliation",
            ));
        }
        let rules = EffectiveFeeRulesV1::new(scope, schedules.to_vec(), &self.account.plan)?;
        let volume = CommittedFeeVolumeV1::new(scope, opening_count)?;
        self.order_execution
            .as_mut()
            .expect("order owner")
            .fee_rules
            .insert((scope.account, scope.currency), (rules, volume));
        Ok(())
    }

    pub(super) fn effective_order_binding(
        &self,
        order: &NativeOrderV1,
    ) -> FinancialResult<OrderInstrumentBindingV1> {
        self.order_binding_with_volume(order, None)
    }

    pub(super) fn order_binding_with_volume(
        &self,
        order: &NativeOrderV1,
        staged_volume: Option<&CommittedFeeVolumeV1>,
    ) -> FinancialResult<OrderInstrumentBindingV1> {
        let mut binding = self.order_binding(order)?.clone();
        let currency = self.order_quote_currency(&binding)?;
        let state = self.order_execution.as_ref().expect("order owner");
        if let Some((rules, volume)) = state.fee_rules.get(&(order.place.account, currency)) {
            let volume = staged_volume.unwrap_or(volume);
            let times = self.dispatch_times.ok_or(FinancialErrorV1::InvalidInput(
                "missing fee execution frontier",
            ))?;
            let frontier = RuleFrontierV1 {
                effective_at: times.economic.0,
                available_at: times.available.0,
            };
            let maker = rules
                .select(
                    frontier,
                    volume,
                    OrderLiquidityRoleV1::Maker,
                    &binding,
                    &self.account.plan,
                )?
                .rules
                .to_vec();
            let taker = rules
                .select(
                    frontier,
                    volume,
                    OrderLiquidityRoleV1::Taker,
                    &binding,
                    &self.account.plan,
                )?
                .rules
                .to_vec();
            binding.maker_fees = maker;
            binding.taker_fees = taker;
        }
        Ok(binding)
    }

    pub(super) fn order_quote_currency(
        &self,
        binding: &OrderInstrumentBindingV1,
    ) -> FinancialResult<CurrencyId> {
        Ok(match binding.kind {
            OrderInstrumentKindV1::Spot { quote, .. } => quote,
            OrderInstrumentKindV1::Position { instrument } => {
                self.account
                    .plan
                    .instruments
                    .get(instrument.0 as usize)
                    .ok_or(FinancialErrorV1::UnknownInstrument)?
                    .settlement
            }
        })
    }

    /// Stage only tiny rule metadata. No intended volume or failed preview can
    /// alter the committed tier. Install this token only AFTER financial commit.
    pub(super) fn prepare_fee_volume(
        &self,
        order: &NativeOrderV1,
        actual_notional: i64,
    ) -> FinancialResult<Option<((AccountId, CurrencyId), CommittedFeeVolumeV1)>> {
        let currency = self.order_quote_currency(self.order_binding(order)?)?;
        let key = (order.place.account, currency);
        let Some((_, current)) = self
            .order_execution
            .as_ref()
            .expect("order owner")
            .fee_rules
            .get(&key)
        else {
            return Ok(None);
        };
        let mut next = current.clone();
        next.commit_execution(next.next_execution_ordinal(), actual_notional, || Ok(()))?;
        Ok(Some((key, next)))
    }

    pub(super) fn replace_order_definition(
        &mut self,
        event: &CarryEventV1,
        definition: &EffectiveOrderDefinitionV1,
        price_tick_multiple: i64,
    ) -> FinancialResult<()> {
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let symbol = definition.binding.symbol;
        let old = state
            .definitions
            .get(&symbol)
            .ok_or(FinancialErrorV1::InvalidInput("unknown definition symbol"))?;
        if old.binding.quantity_quantum != definition.binding.quantity_quantum
            || old.binding.price_quantum != definition.binding.price_quantum
            || price_tick_multiple <= 0
        {
            return Err(FinancialErrorV1::InvalidInput(
                "definition must retain canonical price/quantity encoding; declare a positive tradable tick multiple",
            ));
        }
        if (definition.stamp.effective_at, definition.stamp.available_at)
            != (event.economic_at, event.available_at)
        {
            return Err(FinancialErrorV1::InvalidInput(
                "definition source/effective clock mismatch",
            ));
        }
        if state.definition_history.len() >= 4096 {
            return Err(FinancialErrorV1::Capacity);
        }
        let depth_rule_changed =
            DepthPriceRules::new(&old.binding, state.price_tick_multiples[&symbol])
                != DepthPriceRules::new(&definition.binding, price_tick_multiple);
        let working: Vec<_> = state
            .indexes
            .active_priority_iter()
            .filter_map(|h| state.orders.get(h))
            .filter(|order| order.place.symbol == symbol)
            .map(|order| WorkingDefinitionOrderV1 {
                order_id: order.place.order_id,
                validated_definition_revision: old.stamp.revision,
                style: order.place.style,
                demand: order.place.demand,
                filled_lots: order.actual_fill_lots,
            })
            .collect();
        let plan = plan_definition_transition(
            old,
            definition,
            &self.account.plan,
            &self.account.plan,
            RuleFrontierV1 {
                effective_at: event.economic_at,
                available_at: event.available_at,
            },
            WorkingDefinitionPolicyV1::CancelAll,
            &working,
            state.profile.maximum_orders,
        )?;
        // The declared profile is cancel-all, not an inferred venue migration.
        // Each cancellation is a real commit. A later structural failure stops
        // the session with those facts retained, never a fake atomic rollback.
        let mut activation = event.clone();
        // The definition retains its historical effective/available clocks;
        // cancellation is a NEW action at the actual exchange-known frontier.
        activation.economic_at = event.available_at;
        for (id, _) in plan.orders {
            self.terminate_order(&activation, id, "DEFINITION_CHANGED_CANCEL_ALL")?;
        }
        let state = self.order_execution.as_mut().expect("order owner");
        if depth_rule_changed && let Some(book) = &mut state.liquidity {
            book.invalidate_symbol_at(symbol, event.available_at)?;
            state
                .liquidity_queue
                .invalidate(symbol, event.available_at)?;
        }
        state.bindings.insert(symbol, definition.binding.clone());
        state
            .price_tick_multiples
            .insert(symbol, price_tick_multiple);
        state.definitions.insert(symbol, definition.clone());
        state
            .definition_history
            .push((definition.clone(), price_tick_multiple));
        // Quotes encoded in old ticks cannot be reinterpreted on the new grid.
        state.current_liquidity.retain(|(s, _), _| *s != symbol);
        Ok(())
    }
}
