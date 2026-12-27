use super::*;
use crate::account::carry::orders::risk::MoneyUnitsV1;
use crate::account::risk::*;

impl CarrySessionV1 {
    pub(super) fn package_node_cancels(
        &self,
        state: &mut PackageStateV1,
        node: &PackageLegV1,
        at: i64,
    ) -> FinancialResult<Vec<OrderCommandV1>> {
        let PackageLegActionV1::Trade(template) = &node.action else {
            return Ok(vec![]);
        };
        let order = self.order_execution.as_ref().expect("orders");
        let mut result = Vec::new();
        let ids = state.nodes[&node.node_id].orders.clone();
        for id in ids {
            let mut one = PackageLegStateV1::default();
            one.orders.push(id);
            if self
                .package_order_counts(&one, state.spec.locus == AlgorithmLocusV1::Native)?
                .2
                == 0
            {
                continue;
            }
            // Until receipt/effectiveness, a cancel does not release commitment.
            if order.commands.values().any(|r| {
                matches!(r.command.kind,OrderCommandKindV1::Cancel{order_id} if order_id==id)
                    && !order.reports.values().any(|p| {
                        (state.spec.locus == AlgorithmLocusV1::Native || p.delivered)
                            && p.report.command_id == r.command.command_id
                            && matches!(
                                p.report.kind,
                                OrderReportKindV1::Rejected | OrderReportKindV1::Canceled
                            )
                    })
            }) {
                continue;
            }
            if state.steps >= state.spec.maximum_steps {
                state.reason = Some("PACKAGE_CANCEL_BUDGET_EXHAUSTED");
                break;
            }
            let command_id = template
                .command_id
                .checked_add(state.spec.maximum_attempts as u64 + state.steps as u64 + 1)
                .ok_or(FinancialErrorV1::Overflow)?;
            result.push(OrderCommandV1 {
                command_id,
                kind: OrderCommandKindV1::Cancel { order_id: id },
            });
            state.steps += 1;
            state.trace(
                at,
                Some(node.node_id),
                Some(id),
                "CANCEL_REQUEST",
                0,
                None,
                self.retention == FinancialRetentionV1::Audit,
            );
        }
        Ok(result)
    }
    pub(super) fn package_cancels(
        &self,
        state: &mut PackageStateV1,
        at: i64,
    ) -> FinancialResult<Vec<OrderCommandV1>> {
        let mut result = Vec::new();
        for node in state.spec.nodes.clone() {
            result.extend(self.package_node_cancels(state, &node, at)?);
        }
        Ok(result)
    }
    pub(super) fn package_risk_breached(
        &self,
        state: &PackageStateV1,
        at: i64,
    ) -> FinancialResult<bool> {
        let order = self.order_execution.as_ref().expect("orders");
        let source = if state.spec.locus == AlgorithmLocusV1::Native {
            order.risk.as_deref()
        } else {
            order.package_client_risk.as_deref()
        };
        let template = source.ok_or(FinancialErrorV1::InvalidInput(
            "package risk recovery requires configured risk",
        ))?;
        let live =
            self.package_live_risk_v2(template, at, state.spec.locus == AlgorithmLocusV1::Native)?;
        let request = if let Some(request) = live {
            request
        } else {
            let mut request = template.clone();
            request.frame.as_of = at;
            request.planner = None;
            request.commitments.clear();
            request.horizons.clear();
            for s in &mut request.scenarios {
                s.frame.as_of = at;
            }
            request
        };
        let snapshot = if state.spec.locus == AlgorithmLocusV1::Native {
            assess_risk_v1(&self.account, &request, &self.liquidity_ladder()?)?.actual
        } else {
            self.package_known_account()?
                .actual_risk(&request, &order.package_client_recalls)?
        };
        let flags = &snapshot.flags;
        if flags.unavailable {
            return invalid("package recovery risk unavailable");
        }
        let breached = flags.margin_breach
            && MoneyUnitsV1::new(&self.account.plan, &request.frame)?.breached(&snapshot)?;
        Ok(breached
            || flags.currency_shortfall
            || flags.borrow_recall_pending
            || flags.negative_nav)
    }
    pub(in crate::account::carry::orders) fn package_risk_update(
        &mut self,
        event: &CarryEventV1,
        request: &RiskRequestV1,
    ) -> FinancialResult<()> {
        if request.frame.as_of != event.available_at
            || !request.commitments.is_empty()
            || request.planner.is_some()
        {
            return invalid("risk update requires current fixed-state contract");
        }
        let policy = request;
        let mut qualified = self.package_live_risk_v2(request, event.available_at, true)?;
        let live_v2 = qualified.is_some();
        if !live_v2 {
            qualified = (self.fx_invalidation_enabled && !self.fx_validity.is_empty())
                .then(|| request.clone());
            if let Some(request) = &mut qualified {
                super::super::super::fx::apply_authoritative_fx(
                    &self.frame,
                    &mut request.frame,
                    event.available_at,
                )?;
            }
        }
        let request = qualified.as_ref().unwrap_or(request);
        assess_risk_v1(&self.account, request, &self.liquidity_ladder()?)?;
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if order.risk.as_deref().is_some_and(|r| {
            r.frame.reporting_currency != request.frame.reporting_currency
                || request.profiles.iter().any(|p| {
                    r.profiles.iter().any(|old| {
                        old.account == p.account
                            && (p.profile_id != old.profile_id || p.revision < old.revision)
                    })
                })
        }) {
            return invalid("risk update identity/revision/numeraire");
        }
        let revision = order
            .package_risk_revision
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        self.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![(
                OrderActionV1::PackageValuationFeedback {
                    source_event_id: event.event_id,
                },
                EventTimesV1 {
                    economic: TimestampNs(event.economic_at),
                    available: TimestampNs(event.available_at),
                    received: TimestampNs(event.received_at),
                },
            )],
        )?;
        let order = self.order_execution.as_mut().expect("orders");
        order.risk = Some(Box::new(if live_v2 {
            policy.clone()
        } else {
            request.clone()
        }));
        order.package_risk_revision = revision;
        order
            .package_risk_revisions
            .insert(event.event_id, revision);
        Ok(())
    }
    pub(in crate::account::carry::orders) fn package_hedge_update(
        &mut self,
        event: &CarryEventV1,
        id: u64,
        revision: u64,
        hedge: &PackageHedgeV1,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let old = order
            .packages
            .get(&id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown package"))?;
        let mut spec = old.spec.clone();
        if revision <= spec.profile_revision {
            return invalid("hedge revision must advance");
        }
        let original = spec
            .hedge
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("missing hedge"))?;
        if original.node_id != hedge.node_id
            || original.factor.factor_id != hedge.factor.factor_id
            || original.factor.unit != hedge.factor.unit
            || original.risk_currency != hedge.risk_currency
        {
            return invalid("hedge revision identity");
        }
        spec.hedge = Some(hedge.clone());
        spec.profile_revision = revision;
        // Validation of an update must not reinterpret the original start as a new admission.
        self.validate_package_spec(&spec, spec.starts_at)?;
        self.schedule_order_actions(
            ActorV1::Exchange,
            event.event_id,
            vec![(
                OrderActionV1::PackageValuationFeedback {
                    source_event_id: event.event_id,
                },
                EventTimesV1 {
                    economic: TimestampNs(event.economic_at),
                    available: TimestampNs(event.available_at),
                    received: TimestampNs(event.received_at),
                },
            )],
        )?;
        if spec.locus == AlgorithmLocusV1::Native {
            self.order_execution
                .as_mut()
                .expect("orders")
                .packages
                .get_mut(&id)
                .expect("package")
                .spec = spec;
        }
        Ok(())
    }
    pub(in crate::account::carry::orders) fn package_valuation_feedback(
        &mut self,
        _event: &CarryEventV1,
        source_id: u64,
    ) -> FinancialResult<()> {
        let source = self
            .economic
            .get(&source_id)
            .ok_or(FinancialErrorV1::InvalidInput("unknown valuation source"))?
            .clone();
        let live_v2 = self.live_order_risk_v2();
        let order = self.order_execution.as_mut().expect("orders");
        let recall = match &source.action {
            CarryActionV1::Recall { account, currency } => Some((*account, *currency)),
            CarryActionV1::Order(OrderActionV1::PackageFinancial { action, .. }) => match &**action
            {
                CarryActionV1::Recall { account, currency } => Some((*account, *currency)),
                _ => None,
            },
            _ => None,
        };
        if let Some(key) = recall {
            order.package_client_recalls.insert(key);
        }
        match source.action {
            CarryActionV1::Order(OrderActionV1::PackageRiskUpdate(r)) => {
                let revision = *order.package_risk_revisions.get(&source_id).ok_or(
                    FinancialErrorV1::InvalidInput("risk packet missing source vintage"),
                )?;
                if revision > order.package_client_risk_revision {
                    let mut r = *r;
                    if live_v2 {
                        let display = order.package_client_display_frame.as_ref().ok_or(
                            FinancialErrorV1::InvalidInput(
                                "live V2 received opening prices unavailable",
                            ),
                        )?;
                        order.package_client_frame = Some(Self::project_live_risk_frame_v2(
                            &r.frame,
                            display,
                            _event.received_at,
                        )?);
                        order.package_client_risk = Some(Box::new(r));
                        order.package_client_risk_revision = revision;
                        return Ok(());
                    }
                    if let Some(known) = &order.package_client_frame {
                        PackageFrameDeltaV1::preserve_newer_known(
                            &mut r.frame,
                            known,
                            source.available_at,
                        )?;
                    }
                    if self.fx_invalidation_enabled && !self.package_client_fx_versions.is_empty() {
                        let display = order.package_client_display_frame.as_ref().ok_or(
                            FinancialErrorV1::InvalidInput("missing received FX authority"),
                        )?;
                        super::super::super::fx::apply_authoritative_fx(
                            display,
                            &mut r.frame,
                            _event.received_at,
                        )?;
                    }
                    order.package_client_frame = Some(r.frame.clone());
                    order.package_client_risk = Some(Box::new(r));
                    order.package_client_risk_revision = revision;
                }
            }
            CarryActionV1::Order(OrderActionV1::PackageHedgeUpdate {
                package_id,
                revision,
                hedge,
            }) => {
                let state = order
                    .packages
                    .get_mut(&package_id)
                    .ok_or(FinancialErrorV1::InvalidInput("unknown package"))?;
                if state.spec.locus == AlgorithmLocusV1::Client
                    && revision > state.spec.profile_revision
                {
                    state.spec.hedge = Some(*hedge);
                    state.spec.profile_revision = revision;
                }
            }
            _ => {
                if let Some(delta) = order.package_frames.get(&source_id) {
                    let mut delta = delta.clone();
                    let mut versions = self.package_client_fx_versions.clone();
                    if self.fx_invalidation_enabled {
                        let version = *self.package_frame_versions.get(&source_id).ok_or(
                            FinancialErrorV1::InvalidInput("missing FX feedback source vintage"),
                        )?;
                        super::super::super::fx::retain_received_fx(
                            &mut delta.fx,
                            &mut versions,
                            version,
                        );
                    }
                    let mut display = order.package_client_display_frame.clone().ok_or(
                        FinancialErrorV1::InvalidInput("missing received display frame"),
                    )?;
                    let mut risk = order.package_client_frame.clone().ok_or(
                        FinancialErrorV1::InvalidInput("missing received risk frame"),
                    )?;
                    delta.apply_display(&mut display, _event.received_at)?;
                    if live_v2 {
                        let policy = &order
                            .package_client_risk
                            .as_ref()
                            .ok_or(FinancialErrorV1::InvalidInput(
                                "live V2 received risk policy unavailable",
                            ))?
                            .frame;
                        risk =
                            Self::project_live_risk_frame_v2(policy, &display, _event.received_at)?;
                    } else {
                        delta.apply_risk(&display, &mut risk, _event.received_at)?;
                    }
                    order.package_client_display_frame = Some(display);
                    order.package_client_frame = Some(risk.clone());
                    if !live_v2 && let Some(request) = &mut order.package_client_risk {
                        request.frame = risk;
                    }
                    self.package_client_fx_versions = versions;
                }
            }
        }
        Ok(())
    }

    pub(in crate::account::carry) fn package_after_carry(
        &mut self,
        event: &CarryEventV1,
        delta: Option<PackageFrameDeltaV1>,
    ) -> FinancialResult<()> {
        let live_v2 = self.live_order_risk_v2();
        let Some(order) = &self.order_execution else {
            return Ok(());
        };
        if order.packages.is_empty() {
            return Ok(());
        }
        let version = self
            .package_frame_version
            .checked_add(1)
            .ok_or(FinancialErrorV1::Overflow)?;
        let at = event.available_at;
        let mut frame = order
            .risk
            .as_deref()
            .map_or_else(|| self.frame.clone(), |r| r.frame.clone());
        frame.as_of = at;
        let delta = delta.ok_or(FinancialErrorV1::InvalidInput(
            "missing package source frame delta",
        ))?;
        delta.apply_risk(&self.frame, &mut frame, at)?;
        let mut actions = Vec::new();
        let ids: Vec<_> = order
            .packages
            .values()
            .filter(|s| {
                s.spec.locus == AlgorithmLocusV1::Native
                    && !s.stopped
                    && at >= s.spec.starts_at
                    && at <= s.spec.deadline_at
                    && !order.package_timers.contains(&(s.spec.package_id, at))
            })
            .map(|s| s.spec.package_id)
            .collect();
        for id in &ids {
            actions.push((
                OrderActionV1::PackageWake {
                    package_id: *id,
                    locus: AlgorithmLocusV1::Native,
                },
                times(at),
            ));
        }
        actions.push((
            OrderActionV1::PackageValuationFeedback {
                source_event_id: event.event_id,
            },
            EventTimesV1 {
                economic: TimestampNs(event.economic_at),
                available: TimestampNs(at),
                received: TimestampNs(event.received_at),
            },
        ));
        self.schedule_order_actions(ActorV1::Exchange, event.event_id, actions)?;
        let order = self.order_execution.as_mut().expect("orders");
        order.package_frames.insert(event.event_id, delta);
        if !live_v2 && let Some(r) = &mut order.risk {
            r.frame = frame;
        }
        order
            .package_timers
            .extend(ids.into_iter().map(|id| (id, at)));
        self.observe_package_physical(at)?;
        if self.fx_invalidation_enabled {
            self.package_frame_version = version;
            self.package_frame_versions.insert(event.event_id, version);
        }
        Ok(())
    }
    pub(in crate::account::carry) fn package_frame_delta(
        &self,
        after: &FinancialValuationFrameV1,
    ) -> FinancialResult<Option<PackageFrameDeltaV1>> {
        if self
            .order_execution
            .as_ref()
            .is_none_or(|o| o.packages.is_empty())
        {
            return Ok(None);
        }
        PackageFrameDeltaV1::between(&self.frame, after).map(Some)
    }
}
