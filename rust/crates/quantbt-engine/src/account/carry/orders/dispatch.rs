use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};

impl CarrySessionV1 {
    pub(in crate::account::carry) fn order_event(
        &mut self,
        event: &CarryEventV1,
        action: &OrderActionV1,
        delivery: OrderFeedbackDeliveryV1,
    ) -> FinancialResult<()> {
        self.guard_hedge_order_action(action)?;
        self.preflight_order_frontier(action)?;
        self.guard_bar_controller_action(action)?;
        self.guard_close_all_action(action)?;
        self.guard_order_quota_action(action)?;
        match action {
            OrderActionV1::ConfigureBarController(config) => {
                self.configure_bar_controller(event, config)?
            }
            OrderActionV1::ConfigureBarControllerV2 {
                config,
                audit_budget,
            } => self.configure_bar_controller_v2(event, config, audit_budget)?,
            OrderActionV1::BarControllerOpen(open) => self.bar_controller_open(event, open)?,
            OrderActionV1::BarControllerRange(range) => self.bar_controller_range(event, range)?,
            OrderActionV1::ConfigureBusinessResponses(plan) => {
                self.configure_business_responses(plan, event.available_at)?;
            }
            OrderActionV1::BusinessResponse { response_event_id } => {
                self.order_business_response(event, *response_event_id)?;
            }
            OrderActionV1::Configure {
                profile,
                instruments,
                risk,
            } => {
                if self.order_execution.is_some() {
                    return Err(FinancialErrorV1::InvalidInput(
                        "order owner already configured",
                    ));
                }
                let order = OrderExecutionStateV1::new(
                    profile.clone(),
                    instruments.clone(),
                    risk.clone(),
                    &self.account,
                    event.available_at,
                )?;
                self.order_execution = Some(order);
            }
            OrderActionV1::ConfigureHedgeOrderSidesV1(binding) => {
                self.validate_hedge_order_setup(event, binding)?;
            }
            OrderActionV1::ConfigureRiskObservations(source) => {
                self.configure_order_risk_observations(*source, event.available_at)?;
            }
            OrderActionV1::ImportProductReceiptsV1(receipts) => {
                self.import_cash_receipts(
                    event,
                    &super::imported_product_receipts::legacy_product_receipts(receipts),
                )?;
            }
            OrderActionV1::ImportCashReceiptsV1(receipts) => {
                self.import_cash_receipts(event, receipts)?;
            }
            OrderActionV1::ImportTerminalOrderReceiptsV1 {
                order_reports,
                cash,
            } => {
                self.import_terminal_order_receipts(event, order_reports, cash)?;
            }
            OrderActionV1::ImportWorkingOrdersV1 { handoff, cash } => {
                self.import_working_orders(event, handoff, cash)?;
            }
            OrderActionV1::ImportModeledWorkingOrdersV1 { handoff, cash } => {
                self.import_modeled_working_orders(event, handoff, cash)?;
            }
            OrderActionV1::ImportAccountReceiptsV2 {
                cash,
                positions,
                terminal,
                working,
            } => {
                let cash_only_correction = cash.iter().any(|row| {
                    matches!(
                        row.kind,
                        ImportedCashReceiptKindV1::PositionCorrection
                            | ImportedCashReceiptKindV1::PositionClaimCorrection
                    )
                });
                if (positions.is_empty() && !cash_only_correction)
                    || terminal.is_some() && working.is_some()
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "invalid imported position receipt seed",
                    ));
                }
                let feedback = terminal
                    .as_ref()
                    .or_else(|| working.as_ref().map(|handoff| &handoff.feedback));
                self.import_received_receipts(
                    event,
                    cash,
                    positions,
                    feedback,
                    working
                        .as_deref()
                        .map(super::imported_product_receipts::WorkingReceiptHandoff::Recorded),
                )?;
            }
            OrderActionV1::ImportCorrectionHistoryV1(handoff) => {
                handoff.validate(&self.account)?;
                handoff.journal.carry_bases(&mut self.account)?;
            }
            OrderActionV1::ConfigureRiskObservationsV2(opening) => {
                self.configure_order_risk_observations_v2(opening, event.available_at)?;
            }
            OrderActionV1::OkxLiquidationCheckV1(_) | OrderActionV1::OkxLiquidationSearchV1(_) => {
                self.schedule_okx_liquidation(event)?
            }
            OrderActionV1::OkxLiquidationExecutionV1 { source_event } => {
                self.execute_okx_liquidation(event, *source_event)?
            }
            OrderActionV1::MaintenanceCheck(authority) => {
                self.check_maintenance_ioc(event, authority)?;
            }
            OrderActionV1::BinanceTakeoverScopeV1(_) => {}
            OrderActionV1::BinanceTakeoverV1(mandate) => {
                self.execute_binance_takeover(event, mandate, None)?
            }
            OrderActionV1::BinanceTakeoverNativeIocV1 {
                mandate,
                receipt_sha256,
            } => {
                self.execute_binance_takeover(event, mandate, Some(receipt_sha256))?;
            }
            OrderActionV1::VenueMaintenanceCancelWorking { source_event } => {
                self.venue_maintenance_cancel_working(event, *source_event)?;
            }
            OrderActionV1::MaintenanceCheckBySide {
                authority,
                position_side,
            } => {
                self.check_maintenance_ioc_by_side(event, authority, *position_side)?;
            }
            OrderActionV1::ModeledBarMaintenanceDetectionV1 { .. } => {
                return Err(FinancialErrorV1::InvalidInput(
                    "BAR1M maintenance detection must be dispatched by the modeled agenda",
                ));
            }
            OrderActionV1::Submit(command) => {
                let at = event.available_at.max(event.received_at);
                self.stage_order_commands(event.event_id, std::slice::from_ref(command), at)?;
            }
            OrderActionV1::ConfigureFees {
                scope,
                opening_volume_count,
                schedules,
            } => {
                self.check_algorithm_fee_update(*scope, schedules)?;
                self.configure_order_fees(*scope, *opening_volume_count, schedules)?;
            }
            OrderActionV1::Definition {
                definition,
                price_tick_multiple,
            } => {
                self.check_algorithm_definition(&definition.binding)?;
                self.replace_order_definition(event, definition, *price_tick_multiple)?;
            }
            OrderActionV1::Decision { .. } => self.project_order_feedback(event, delivery)?,
            OrderActionV1::CommandArrival(command) => {
                if !self.defer_modeled_path_arrival(event) {
                    self.order_command_arrival(event, command)?;
                }
            }
            OrderActionV1::ConfigureLiquidity(spec) => self.configure_liquidity(spec)?,
            OrderActionV1::ConfigureCampaignEntrySlots(policy) => {
                let order = self
                    .order_execution
                    .as_ref()
                    .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
                if event.event_id != CAMPAIGN_ENTRY_SETUP_EVENT_ID
                    || !matches!(policy.entry_side, -1 | 1)
                    || !(1..=order.profile.maximum_orders).contains(&policy.maximum)
                    || self.account.plan.accounts.len() != 1
                    || !self.account.plan.accounts.contains(&policy.account)
                    || order.bindings.len() != 1
                    || !order.bindings.get(&policy.symbol).is_some_and(|binding| {
                        matches!(binding.kind, OrderInstrumentKindV1::Position { .. })
                    })
                    || !order.orders.is_empty()
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "campaign entry slots binding",
                    ));
                }
            }
            OrderActionV1::ConfigureSyntheticDepthStp {
                liquidity,
                accounts,
            } => {
                self.validate_synthetic_depth_stp(event.event_id, liquidity, accounts)?;
                self.configure_liquidity(liquidity)?;
            }
            OrderActionV1::ConfigureAlgorithms(specs) => self.configure_algorithms(event, specs)?,
            OrderActionV1::ConfigureCloseAll(specs) => self.configure_close_all(event, specs)?,
            OrderActionV1::CloseAllWake { policy_id } => self.close_all_wake(event, *policy_id)?,
            OrderActionV1::ConfigurePackages(specs) => self.configure_packages(event, specs)?,
            OrderActionV1::ConfigurePackagesBudgeted { specs, budgets } => {
                use crate::orders::packages_v1::{
                    PACKAGE_SETUP_EVENT_ID, validate_package_cash_budgets,
                };
                if event.event_id != PACKAGE_SETUP_EVENT_ID {
                    return Err(FinancialErrorV1::InvalidInput(
                        "package cash budget setup identity",
                    ));
                }
                validate_package_cash_budgets(specs, budgets, self.account.plan.currencies.len())?;
                self.configure_packages(event, specs)?;
            }
            OrderActionV1::ConfigurePackageParentControls(commands) => {
                self.configure_package_parent_controls(commands)?
            }
            OrderActionV1::ConfigurePackagesControlled { specs, commands } => {
                let mut workspace = self.checkpoint()?;
                workspace.configure_packages(event, specs)?;
                workspace.configure_package_parent_controls(commands)?;
                *self = workspace;
            }
            OrderActionV1::PackageParentRequest(command) => {
                self.package_parent_request(event, command)?
            }
            OrderActionV1::PackageParentEffective {
                package_id,
                command_id,
                cancel,
            } => self.package_parent_effective(event, *package_id, *command_id, *cancel)?,
            OrderActionV1::PackageParentFeedback {
                package_id,
                command_id,
            } => self.package_parent_feedback(event, *package_id, *command_id)?,
            OrderActionV1::PackageAtomicControlled {
                package_id,
                quote_id,
                units,
                ..
            } => self.package_atomic(event, *package_id, *quote_id, *units)?,
            OrderActionV1::PackageAtomicControlledFeedback {
                package_id,
                units,
                success,
                token,
            } => self.package_controlled_atomic_feedback(
                event,
                *package_id,
                *units,
                *success,
                *token,
            )?,
            OrderActionV1::PackageWake { package_id, locus } => {
                self.package_wake(event, *package_id, *locus)?
            }
            OrderActionV1::PackageFinancial {
                package_id,
                node_id,
                action,
                fees,
            } => self.package_financial(event, *package_id, *node_id, action, fees)?,
            OrderActionV1::PackageFinancialFeedback {
                package_id,
                node_id,
            } => self.package_financial_feedback(event, *package_id, *node_id)?,
            OrderActionV1::PackageAtomic {
                package_id,
                quote_id,
                units,
            } => self.package_atomic(event, *package_id, *quote_id, *units)?,
            OrderActionV1::PackageAtomicFeedback {
                package_id,
                units,
                success,
            } => self.package_atomic_feedback(event, *package_id, *units, *success)?,
            OrderActionV1::PackageQuote(quote) => self.package_quote(event, quote)?,
            OrderActionV1::PackageRiskUpdate(request) => {
                self.package_risk_update(event, request)?
            }
            OrderActionV1::PackageHedgeUpdate {
                package_id,
                revision,
                hedge,
            } => self.package_hedge_update(event, *package_id, *revision, hedge)?,
            OrderActionV1::PackageValuationFeedback { source_event_id } => {
                self.package_valuation_feedback(event, *source_event_id)?
            }
            OrderActionV1::AlgorithmWake { policy_id, locus } => {
                self.algorithm_wake(event, *policy_id, *locus)?
            }
            OrderActionV1::AlgorithmObservation {
                symbol,
                source,
                price_ticks,
            } => self.algorithm_observation(event, *symbol, *source, *price_ticks)?,
            OrderActionV1::AlgorithmObservationFeedback { source_event_id } => {
                self.receive_algorithm_observation(event, *source_event_id)?
            }
            OrderActionV1::Liquidity(book) => self.process_liquidity(event, book)?,
            OrderActionV1::LiquidityMatch { symbol } => self.match_liquidity(event, *symbol)?,
            OrderActionV1::ModeledBarPathSuffixStepV1 {
                symbol,
                step,
                failed: false,
            } => self.execute_modeled_path_suffix_step(event, *symbol, step)?,
            OrderActionV1::ModeledBarProtectionAgendaV1 {
                symbol,
                failed: false,
                ..
            } => {
                self.advance_modeled_protection(event, *symbol, event.event_id, 0, None)?;
            }
            OrderActionV1::ModeledBarProtectionVisitV1 {
                symbol,
                agenda,
                next,
                cursor,
                action,
                failed: false,
            } => {
                self.execute_modeled_protection(event, *symbol, *agenda, *next, *cursor, action)?
            }
            OrderActionV1::ModeledBarPathSuffixStepV1 { failed: true, .. }
            | OrderActionV1::ModeledBarProtectionAgendaV1 { failed: true, .. }
            | OrderActionV1::ModeledBarProtectionVisitV1 { failed: true, .. } => {
                return Err(FinancialErrorV1::InvalidInput(
                    "modeled BAR terminal witness cannot dispatch",
                ));
            }
            OrderActionV1::ModeledBarPathFailedV1 { .. } => {
                return Err(FinancialErrorV1::InvalidInput(
                    "modeled BAR terminal witness cannot dispatch",
                ));
            }
            OrderActionV1::LiquidityPrint { source_event_id } => {
                self.execute_liquidity_print(event, *source_event_id)?
            }
            OrderActionV1::LiquidityFeedback { .. }
            | OrderActionV1::BarLiquidityFeedback { .. }
            | OrderActionV1::BarLiquidityFeedbackV2 { .. } => {
                self.project_order_feedback(event, delivery)?
            }
            OrderActionV1::Opportunity(opportunity) => {
                self.order_opportunity(event, opportunity)?
            }
            OrderActionV1::Match { liquidity_id } => self.order_match(event, *liquidity_id)?,
            OrderActionV1::Expire { order_id } => {
                self.terminate_order(event, *order_id, "GTD_EXPIRED")?
            }
            OrderActionV1::Feedback { .. } | OrderActionV1::AccountFeedback { .. } => {
                self.project_order_feedback(event, delivery)?
            }
            OrderActionV1::ObservedReport {
                report,
                admission,
                operation,
            } => self.order_observed_report(event, report, *admission, operation.as_ref())?,
            OrderActionV1::ObservedCorrectionGroup(group) => {
                self.order_observed_correction_group(event, group)?
            }
            OrderActionV1::ObservedCorrectionBatch(legs) => {
                self.order_observed_correction_batch(event, legs)?
            }
        }
        self.refresh_algorithms(event, action)?;
        self.refresh_close_all(event)?;
        self.refresh_packages(event, action)?;
        self.refresh_bar_controller(event, action)?;
        self.capture_report_frontier(event, action)?;
        self.report.visited += 1;
        self.report.last_event = Some(event.event_id);
        Ok(())
    }

    pub(super) fn project_order_feedback(
        &mut self,
        event: &CarryEventV1,
        delivery: OrderFeedbackDeliveryV1,
    ) -> FinancialResult<()> {
        match &event.action {
            CarryActionV1::Order(action) => match action {
                OrderActionV1::Decision { decision_id } => {
                    self.record_order_decision(event, *decision_id)
                }
                OrderActionV1::LiquidityFeedback { source_event_id }
                | OrderActionV1::BarLiquidityFeedback {
                    source_event_id, ..
                }
                | OrderActionV1::BarLiquidityFeedbackV2 {
                    source_event_id, ..
                } => self.receive_liquidity(event, *source_event_id),
                OrderActionV1::Feedback { report_id } => {
                    self.receive_order_report(*report_id, event)?;
                    self.wake_for_order_receipt(event, delivery)
                }
                OrderActionV1::AccountFeedback { report_id } => {
                    self.receive_account_report(*report_id, event)?;
                    self.wake_for_order_receipt(event, delivery)
                }
                _ => Err(FinancialErrorV1::InvalidInput(
                    "order feedback projection action",
                )),
            },
            _ => Err(FinancialErrorV1::InvalidInput(
                "order feedback projection action",
            )),
        }
    }

    fn wake_for_order_receipt(
        &mut self,
        event: &CarryEventV1,
        delivery: OrderFeedbackDeliveryV1,
    ) -> FinancialResult<()> {
        if !self.order_callbacks {
            return Ok(());
        }
        if delivery != OrderFeedbackDeliveryV1::Legacy {
            return self.record_order_decision(event, event.event_id);
        }
        self.schedule_order_actions(
            crate::session::causal_clock::ActorV1::Client,
            event.event_id,
            vec![(
                OrderActionV1::Decision {
                    decision_id: event.event_id,
                },
                super::metadata::event_times(event),
            )],
        )
    }

    fn record_order_decision(
        &mut self,
        event: &CarryEventV1,
        decision_id: u64,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_mut()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if order.callback_failed {
            return Err(FinancialErrorV1::Poisoned);
        }
        order.last_decision = Some((decision_id, event.available_at.max(event.received_at)));
        order.last_decision_event = Some(event.event_id);
        order.paused_for_callback = self.order_callbacks;
        Ok(())
    }
}
