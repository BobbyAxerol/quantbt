use crate::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
    session::causal_clock::*,
};
use quantbt_domain::ids::TimestampNs;

pub(super) struct SubmissionActor {
    pub(super) by: ActorV1,
    pub(super) local: bool,
}

pub(super) fn public_order_latency(
    profile: &OrderExecutionProfileV1,
    command: &OrderCommandV1,
) -> i64 {
    match command.kind {
        OrderCommandKindV1::Place(_) => profile.submit_latency_ns,
        OrderCommandKindV1::Cancel { .. } => profile.cancel_latency_ns,
        OrderCommandKindV1::Amend { .. } => profile.amend_latency_ns,
    }
}

#[derive(Clone, Copy)]
pub(super) struct ModeledProtectionCommandPhase {
    pub(super) symbol: u32,
    pub(super) agenda: u64,
    pub(super) next: u32,
    pub(super) cursor: ModeledBarCursorV1,
    pub(super) times: EventTimesV1,
}

impl ModeledProtectionCommandPhase {
    pub(super) fn visit(self, action: ModeledBarProtectionActionV1) -> OrderActionV1 {
        OrderActionV1::ModeledBarProtectionVisitV1 {
            symbol: self.symbol,
            agenda: self.agenda,
            next: self.next,
            cursor: self.cursor,
            action,
            failed: false,
        }
    }
}

impl CarrySessionV1 {
    /// Stage all event metadata in the existing clock once. Event IDs occupy a
    /// reserved namespace, so future external IDs cannot perturb earlier IDs.
    pub(super) fn schedule_order_actions(
        &mut self,
        by: ActorV1,
        cause: u64,
        actions: Vec<(OrderActionV1, EventTimesV1)>,
    ) -> FinancialResult<()> {
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let start = order.next_event;
        let end = start
            .checked_add(actions.len() as u64)
            .filter(|end| *end < (1 << 58))
            .ok_or(FinancialErrorV1::Capacity)?;
        let frontier = self.clock.frontier().ok_or(FinancialErrorV1::InvalidInput(
            "missing order clock frontier",
        ))?;
        let mut events = Vec::with_capacity(actions.len());
        let mut nodes = Vec::with_capacity(actions.len());
        for (offset, (action, times)) in actions.into_iter().enumerate() {
            let id = start + offset as u64;
            let (actor, phase) = action.actor_phase();
            let at = times.known_at(actor);
            if at < frontier.ts {
                return Err(FinancialErrorV1::InvalidInput(
                    "retrograde generated order event",
                ));
            }
            let microstep = if at == frontier.ts {
                frontier
                    .microstep
                    .checked_add(1)
                    .ok_or(FinancialErrorV1::Overflow)?
            } else {
                0
            };
            let source_id = (1 << 63) | id;
            nodes.push(ClockEventV1 {
                id: EventIdV1(id),
                source: SourceIdV1(source_id),
                source_sequence: 0,
                actor,
                times,
                at: ClockInstantV1 { ts: at, microstep },
                phase,
                causes: vec![EventIdV1(cause)],
            });
            events.push(CarryEventV1 {
                event_id: id,
                source_id,
                source_sequence: 0,
                economic_at: times.economic.0,
                available_at: times.available.0,
                received_at: times.received.0,
                microstep,
                revision: 0,
                causes: vec![cause],
                fees: Vec::new(),
                action: CarryActionV1::Order(action),
            });
        }
        self.clock
            .schedule_generated_batch(by, &nodes)
            .map_err(|_| FinancialErrorV1::InvalidInput("generated order causal batch"))?;
        for event in events {
            self.economic.insert(event.event_id, event);
        }
        self.order_execution
            .as_mut()
            .expect("configured order owner")
            .next_event = end;
        Ok(())
    }

    pub(super) fn stage_order_commands(
        &mut self,
        cause: u64,
        commands: &[OrderCommandV1],
        at: i64,
    ) -> FinancialResult<()> {
        self.guard_client_order_commands(commands)?;
        self.stage_actor_order_commands(cause, commands, at, ActorV1::Client, false)
    }

    pub(super) fn guard_client_order_commands(
        &self,
        commands: &[OrderCommandV1],
    ) -> FinancialResult<()> {
        self.guard_bar_controller_commands(commands)?;
        self.guard_close_all_external_commands(commands)?;
        if let Some(order) = &self.order_execution {
            for command in commands {
                for package in order.packages.values() {
                    for node in &package.spec.nodes {
                        let crate::orders::packages_v1::PackageLegActionV1::Trade(template) =
                            &node.action
                        else {
                            continue;
                        };
                        let OrderCommandKindV1::Place(p) = &template.kind else {
                            continue;
                        };
                        let target = match &command.kind {
                            OrderCommandKindV1::Place(p) => p.order_id,
                            OrderCommandKindV1::Cancel { order_id }
                            | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
                        };
                        if (template.command_id
                            ..=template.command_id
                                + package.spec.maximum_steps as u64
                                + package.spec.maximum_attempts as u64
                                + 32)
                            .contains(&command.command_id)
                            || !matches!(command.kind, OrderCommandKindV1::Cancel { .. })
                                && (p.order_id
                                    ..=p.order_id + package.spec.maximum_attempts as u64 + 2)
                                    .contains(&target)
                        {
                            return Err(FinancialErrorV1::InvalidInput(
                                "external command overlaps package-owned namespace",
                            ));
                        }
                    }
                }
                for state in order.algorithms.values() {
                    let spec = state.spec();
                    let order_ids = spec.template.order_id
                        ..=spec.template.order_id + spec.maximum_actions as u64;
                    if (spec.command_id_base..=spec.command_id_base + spec.maximum_actions as u64)
                        .contains(&command.command_id)
                        || matches!(&command.kind, OrderCommandKindV1::Place(place)
                            if order_ids.contains(&place.order_id))
                        || self.modeled_path_lifecycle_enabled()
                            && matches!(&command.kind, OrderCommandKindV1::Cancel { order_id }
                                if order_ids.contains(order_id))
                    {
                        return Err(FinancialErrorV1::InvalidInput(
                            "external command overlaps algorithm namespace",
                        ));
                    }
                    if matches!(&command.kind, OrderCommandKindV1::Amend { order_id, .. }
                        if order_ids.contains(order_id))
                    {
                        return Err(FinancialErrorV1::InvalidInput(
                            "external algorithm child amendment unsupported; policy owns revisions",
                        ));
                    }
                }
            }
        }
        Ok(())
    }

    pub(super) fn stage_actor_order_commands(
        &mut self,
        cause: u64,
        commands: &[OrderCommandV1],
        at: i64,
        by: ActorV1,
        local: bool,
    ) -> FinancialResult<()> {
        self.stage_actor_order_step(
            cause,
            commands,
            at,
            SubmissionActor { by, local },
            Vec::new(),
            CommandWorkOriginV1::AlreadyCountedClient,
        )
    }

    pub(super) fn stage_actor_order_step(
        &mut self,
        cause: u64,
        commands: &[OrderCommandV1],
        at: i64,
        actor: SubmissionActor,
        extra: Vec<(OrderActionV1, EventTimesV1)>,
        work_origin: CommandWorkOriginV1,
    ) -> FinancialResult<()> {
        self.stage_order_step(cause, commands, at, actor, extra, work_origin, None)
    }

    pub(super) fn stage_modeled_protection_commands(
        &mut self,
        cause: u64,
        commands: &[OrderCommandV1],
        phase: ModeledProtectionCommandPhase,
    ) -> FinancialResult<()> {
        self.stage_order_step(
            cause,
            commands,
            phase.times.available.0,
            // The source-close dispatcher is the exchange actor. The
            // co-located native policy has been reconciled within its visit.
            SubmissionActor {
                by: ActorV1::Exchange,
                local: true,
            },
            vec![(
                phase.visit(ModeledBarProtectionActionV1::Continue),
                phase.times,
            )],
            CommandWorkOriginV1::Algorithm,
            Some(phase),
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn stage_order_step(
        &mut self,
        cause: u64,
        commands: &[OrderCommandV1],
        at: i64,
        actor: SubmissionActor,
        extra: Vec<(OrderActionV1, EventTimesV1)>,
        work_origin: CommandWorkOriginV1,
        modeled: Option<ModeledProtectionCommandPhase>,
    ) -> FinancialResult<()> {
        let SubmissionActor { by, local } = actor;
        if modeled.is_none()
            && !(by == ActorV1::Native && self.permits_modeled_deadline_cancels(cause, commands))
        {
            self.guard_modeled_path_commands(commands)?;
        }
        if !self.imported_working_orders().is_some_and(|book| {
            book.pending_submissions()
                .any(|event| event.event_id == cause)
        }) {
            self.guard_imported_terminal_order_ids(commands)?;
        }
        self.guard_hedge_order_commands(commands)?;
        self.observe_submitted_commands(work_origin, commands.len());
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let campaign_slots = self
            .economic
            .get(&CAMPAIGN_ENTRY_SETUP_EVENT_ID)
            .and_then(|event| match event.action {
                CarryActionV1::Order(OrderActionV1::ConfigureCampaignEntrySlots(policy)) => {
                    Some(policy)
                }
                _ => None,
            });
        let prepared =
            order.prepare_submissions_with_campaign_slots(commands, at, campaign_slots)?;
        let mut actions = Vec::with_capacity(prepared.commands().len());
        for row in prepared.commands() {
            if let Some(phase) = modeled {
                actions.push((
                    phase.visit(ModeledBarProtectionActionV1::Command(row.command.clone())),
                    phase.times,
                ));
                continue;
            }
            // Declared responses own the venue answer clock for named commands.
            // Local validation happens now; acceptance is still deferred.
            let declared = order.business_plan.as_ref().is_some_and(|plan| {
                plan.responses
                    .iter()
                    .any(|response| response.command_id == row.command.command_id)
            });
            let latency = if local || declared {
                0
            } else {
                public_order_latency(&order.profile, &row.command)
            };
            let effective = at.checked_add(latency).ok_or(FinancialErrorV1::Overflow)?;
            actions.push((
                OrderActionV1::CommandArrival(row.command.clone()),
                EventTimesV1 {
                    economic: TimestampNs(effective),
                    available: TimestampNs(effective),
                    received: TimestampNs(effective),
                },
            ));
        }
        actions.extend(extra);
        self.schedule_order_actions(by, cause, actions)?;
        self.order_execution
            .as_mut()
            .expect("configured order owner")
            .commit_submissions(prepared)?;
        Ok(())
    }
}
