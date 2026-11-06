use super::ordering::compare_economic;
use super::state::{reserve_slot, validate_times};
use super::*;
use std::cmp::Ordering;

impl SingleOrderV1 {
    /// Retains an admitted command identity. Identical retries never restage it.
    /// Only submission changes lifecycle; amend/cancel remain pending actions.
    pub fn request(&mut self, request: CommandRequestV1) -> OrderResultV1<QuantityChangeV1> {
        self.validate_order(request.order)?;
        if let Some(old) = self
            .commands
            .iter()
            .find(|row| row.request.id == request.id)
        {
            if old.request == request {
                return self.unchanged();
            }
            return Err(OrderErrorV1::CommandConflict(request.id));
        }
        if self.pending.is_some() {
            return Err(OrderErrorV1::ActionAlreadyPending);
        }
        match request.kind {
            CommandKindV1::Submit { .. } if self.lifecycle == LifecycleV1::Created => {}
            CommandKindV1::Amend { .. } | CommandKindV1::Cancel if self.lifecycle.is_working() => {}
            _ => return Err(OrderErrorV1::InvalidTransition),
        }
        if request.kind.terms().is_some_and(|terms| terms.total == 0) {
            return Err(OrderErrorV1::InvalidTotal);
        }
        if let Some(revision) = request.kind.revision() {
            if self
                .commands
                .iter()
                .any(|row| row.request.kind.revision() == Some(revision))
            {
                return Err(OrderErrorV1::RevisionReused(revision));
            }
        }
        if self.commands.iter().any(|row| {
            row.resolution
                .is_some_and(|resolved| resolved.resolution.times.economic > request.requested_at)
        }) {
            return Err(OrderErrorV1::BeforeRequest);
        }
        let (lifecycle, after) = match request.kind {
            CommandKindV1::Submit { terms, .. } => (
                LifecycleV1::Submitted,
                QuantityStateV1::derive(terms.total, 0, 0, LifecycleV1::Submitted)?,
            ),
            _ => (self.lifecycle, self.quantities),
        };
        let change = QuantityChangeV1::new(self.quantities, after, true)?;
        reserve_slot(
            &mut self.commands,
            self.limits.commands,
            RetentionKindV1::Commands,
        )?;
        self.pending = Some(self.commands.len());
        self.commands.push(CommandRecordV1 {
            request,
            resolution: None,
        });
        self.lifecycle = lifecycle;
        self.quantities = after;
        Ok(change)
    }

    /// Applies an actual acceptance/rejection, not a gateway submission result.
    /// A below-filled amendment is a retained business rejection, not an error
    /// that erases command identity or modifies the last valid revision.
    pub fn resolve(
        &mut self,
        resolution: CommandResolutionV1,
    ) -> OrderResultV1<ResolutionEffectV1> {
        let index = self
            .commands
            .iter()
            .position(|row| row.request.id == resolution.command)
            .ok_or(OrderErrorV1::UnknownCommand(resolution.command))?;
        if let Some(old) = self.commands[index].resolution {
            if old.resolution == resolution {
                return Ok(ResolutionEffectV1 {
                    quantities: self.unchanged()?,
                    outcome: old.outcome,
                    priority: PriorityEffectV1::Unchanged,
                });
            }
            return Err(OrderErrorV1::ResolutionConflict(resolution.command));
        }
        if self.pending != Some(index) {
            return Err(OrderErrorV1::InvalidTransition);
        }
        validate_times(resolution.times)?;
        let request = self.commands[index].request;
        if resolution.times.economic < request.requested_at {
            return Err(OrderErrorV1::BeforeRequest);
        }
        let (lifecycle, revision, outcome, priority) = self.plan_resolution(request, resolution)?;
        let accepted = revision.map_or(self.quantities.accepted_total, |row| row.terms.total);
        let after = self.with_quantity(lifecycle, accepted, self.quantities.filled)?;
        let quantities = QuantityChangeV1::new(self.quantities, after, true)?;
        if revision.is_some() {
            reserve_slot(
                &mut self.revisions,
                self.limits.accepted_revisions,
                RetentionKindV1::AcceptedRevisions,
            )?;
        }
        if let Some(revision) = revision {
            self.revisions.push(revision);
        }
        self.commands[index].resolution = Some(ResolutionRecordV1 {
            resolution,
            outcome,
        });
        self.pending = None;
        self.lifecycle = lifecycle;
        self.quantities = after;
        Ok(ResolutionEffectV1 {
            quantities,
            outcome,
            priority,
        })
    }

    fn plan_resolution(
        &self,
        request: CommandRequestV1,
        resolution: CommandResolutionV1,
    ) -> OrderResultV1<ResolutionPlanV1> {
        let unchanged = |outcome| (self.lifecycle, None, outcome, PriorityEffectV1::Unchanged);
        if let CommandDecisionV1::Reject(reason) = resolution.decision {
            let lifecycle = if matches!(request.kind, CommandKindV1::Submit { .. }) {
                LifecycleV1::Terminal(TerminalStateV1 {
                    reason: TerminalReasonV1::Rejected,
                    times: resolution.times,
                    economic_ordinal: resolution.economic_ordinal,
                })
            } else {
                self.lifecycle
            };
            return Ok((
                lifecycle,
                None,
                CommandOutcomeV1::Rejected(reason),
                PriorityEffectV1::Unchanged,
            ));
        }
        if let LifecycleV1::Terminal(terminal) = self.lifecycle {
            if compare_economic(
                resolution.times.economic,
                resolution.economic_ordinal,
                terminal.times.economic,
                terminal.economic_ordinal,
            ) == Some(Ordering::Less)
            {
                return Err(OrderErrorV1::RetrogradeResolution);
            }
            return match request.kind {
                CommandKindV1::Cancel => {
                    self.validate_boundary(resolution.times, resolution.economic_ordinal)?;
                    Ok(unchanged(CommandOutcomeV1::AlreadyTerminal))
                }
                CommandKindV1::Amend { .. } => Ok(unchanged(CommandOutcomeV1::Rejected(
                    RejectionReasonV1::AlreadyTerminal,
                ))),
                CommandKindV1::Submit { .. } => Err(OrderErrorV1::InvalidTransition),
            };
        }
        match request.kind {
            CommandKindV1::Submit { revision, terms } => {
                if self.lifecycle != LifecycleV1::Submitted {
                    return Err(OrderErrorV1::InvalidTransition);
                }
                let priority = PriorityV1 {
                    since: resolution.times.economic,
                    economic_ordinal: resolution.economic_ordinal,
                    revision,
                };
                Ok((
                    LifecycleV1::Working,
                    Some(AcceptedRevisionV1 {
                        id: revision,
                        command: request.id,
                        terms,
                        effective_at: resolution.times.economic,
                        economic_ordinal: resolution.economic_ordinal,
                        priority,
                    }),
                    CommandOutcomeV1::Accepted,
                    PriorityEffectV1::Acquired(priority),
                ))
            }
            CommandKindV1::Amend { revision, terms } => {
                if terms.total < self.quantities.filled {
                    return Ok(unchanged(CommandOutcomeV1::Rejected(
                        RejectionReasonV1::TotalBelowFilled {
                            proposed: terms.total,
                            filled: self.quantities.filled,
                        },
                    )));
                }
                self.validate_boundary(resolution.times, resolution.economic_ordinal)?;
                let old = self
                    .current_revision()
                    .ok_or(OrderErrorV1::InvalidTransition)?;
                let retain =
                    terms.price_count == old.terms.price_count && terms.total <= old.terms.total;
                let priority = if retain {
                    old.priority
                } else {
                    PriorityV1 {
                        since: resolution.times.economic,
                        economic_ordinal: resolution.economic_ordinal,
                        revision,
                    }
                };
                let lifecycle = if terms.total == self.quantities.filled {
                    LifecycleV1::Terminal(TerminalStateV1 {
                        reason: TerminalReasonV1::Filled,
                        times: resolution.times,
                        economic_ordinal: resolution.economic_ordinal,
                    })
                } else if self.quantities.filled == 0 {
                    LifecycleV1::Working
                } else {
                    LifecycleV1::PartiallyFilled
                };
                Ok((
                    lifecycle,
                    Some(AcceptedRevisionV1 {
                        id: revision,
                        command: request.id,
                        terms,
                        effective_at: resolution.times.economic,
                        economic_ordinal: resolution.economic_ordinal,
                        priority,
                    }),
                    CommandOutcomeV1::Accepted,
                    if retain {
                        PriorityEffectV1::Retained(priority)
                    } else {
                        PriorityEffectV1::Lost {
                            previous: old.priority,
                            current: priority,
                        }
                    },
                ))
            }
            CommandKindV1::Cancel => {
                self.validate_boundary(resolution.times, resolution.economic_ordinal)?;
                Ok((
                    LifecycleV1::Terminal(TerminalStateV1 {
                        reason: TerminalReasonV1::Canceled,
                        times: resolution.times,
                        economic_ordinal: resolution.economic_ordinal,
                    }),
                    None,
                    CommandOutcomeV1::Accepted,
                    PriorityEffectV1::Unchanged,
                ))
            }
        }
    }
}

type ResolutionPlanV1 = (
    LifecycleV1,
    Option<AcceptedRevisionV1>,
    CommandOutcomeV1,
    PriorityEffectV1,
);
