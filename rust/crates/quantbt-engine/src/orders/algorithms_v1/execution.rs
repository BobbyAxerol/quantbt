use super::references::ReferenceLevels;
use super::{
    state::{Child, Pending},
    validation::*,
    *,
};
use crate::account::native_currency::{FinancialErrorV1 as Error, FinancialResult};
use crate::orders::execution_v1::*;

struct DecisionContext<'market, 'output> {
    at: i64,
    levels: ReferenceLevels<'market>,
    multiple: i64,
    commands: &'output mut Vec<OrderCommandV1>,
}

impl AlgorithmStateV1 {
    pub(super) fn decide_inner(
        &mut self,
        at: i64,
        levels: ReferenceLevels<'_>,
        multiple: i64,
    ) -> FinancialResult<AlgorithmDecisionV1> {
        if multiple <= 0 {
            return Err(Error::InvalidInput("algorithm tick multiple"));
        }
        self.advance(at)?;
        let mut commands = Vec::new();
        if self.projection.status == AlgorithmStatusV1::Complete {
            return Ok(AlgorithmDecisionV1 {
                commands,
                next_wake_at: None,
                arrival_resolved: false,
            });
        }
        if at < self.spec.starts_at {
            return Ok(AlgorithmDecisionV1 {
                commands,
                next_wake_at: Some(self.spec.starts_at),
                arrival_resolved: false,
            });
        }
        if at >= self.spec.deadline_at {
            self.stop("DEADLINE_INCOMPLETE", AlgorithmCancelCauseV1::Deadline, at);
        }
        if self.stopped.is_none()
            && self.children.is_empty()
            && let Some(reference) = reference(&self.spec.policy)
            && reference.resolve == ReferenceResolveV1::Decision
            && self.decision_price.is_none()
        {
            self.decision_price = self.policy_reference(reference, at, levels, multiple)?;
        }
        let arrival = self.spec.uses_arrival_reference();
        let initial_at = if arrival {
            self.spec
                .submit_at
                .checked_add(self.submit_latency_ns.ok_or(Error::InvalidInput(
                    "initialize algorithm submit latency before arrival wake",
                ))?)
                .ok_or(Error::Overflow)?
        } else {
            self.spec.submit_at
        };
        if self.stopped.is_none() && at >= initial_at {
            match self.spec.policy.clone() {
                AlgorithmPolicyV1::Slicing {
                    reference,
                    child_count,
                    minimum_child_count,
                    cadence_ns,
                    twap,
                    ..
                } => {
                    self.slicing(
                        DecisionContext {
                            at,
                            levels,
                            multiple,
                            commands: &mut commands,
                        },
                        reference,
                        child_count,
                        minimum_child_count,
                        cadence_ns,
                        twap,
                    )?;
                }
                _ if self.children.is_empty() => {
                    let style = self.initial_style(at, levels, multiple)?;
                    if let Some(style) = style
                        && self.place_child(
                            AlgorithmChildRoleV1::Entry,
                            self.spec.template.demand,
                            style,
                            at,
                            &mut commands,
                        )?
                    {
                        self.attempts = 1;
                        self.initial_price = price(style);
                        if let AlgorithmPolicyV1::Chase { cadence_ns, .. } = self.spec.policy {
                            self.next_release =
                                at.checked_add(cadence_ns).ok_or(Error::Overflow)?;
                        }
                    }
                }
                AlgorithmPolicyV1::Chase {
                    reference,
                    cadence_ns,
                    max_attempts,
                    max_distance_ticks,
                } => {
                    self.chase(
                        DecisionContext {
                            at,
                            levels,
                            multiple,
                            commands: &mut commands,
                        },
                        reference,
                        cadence_ns,
                        max_attempts,
                        max_distance_ticks,
                    )?;
                }
                _ => {}
            }
            // A venue refuses every arrival while the market is halted. Keep the
            // triggered exit and its action budget until this actor knows the
            // market has reopened; that event wakes the policy again.
            let symbol = self.spec.template.symbol;
            let halted = levels.source.is_some_and(|book| {
                book.market_halted(symbol) || self.told_of_halt_after(book.last_known_at(symbol))
            });
            if !halted {
                self.emit_protection(at, multiple, levels.rules_at, &mut commands)?;
            }
        }
        self.emit_cancels(at, &mut commands)?;
        let next_wake_at = self.next_wake(at, initial_at);
        Ok(AlgorithmDecisionV1 {
            arrival_resolved: arrival && !commands.is_empty(),
            commands,
            next_wake_at,
        })
    }

    fn policy_reference(
        &mut self,
        reference: BboReferenceV1,
        at: i64,
        levels: ReferenceLevels<'_>,
        multiple: i64,
    ) -> FinancialResult<Option<i64>> {
        match self.resolve_reference(reference, at, levels, multiple) {
            Ok(price) => Ok(Some(price)),
            Err(Error::InvalidInput("algorithm reference depth unavailable")) => {
                self.stop(
                    "REFERENCE_DEPTH_UNAVAILABLE",
                    AlgorithmCancelCauseV1::ProtectionCorrection,
                    at,
                );
                Ok(None)
            }
            Err(Error::InvalidInput("algorithm reference invalid/stale/unavailable")) => {
                self.stop(
                    "REFERENCE_STALE_OR_UNAVAILABLE",
                    AlgorithmCancelCauseV1::ProtectionCorrection,
                    at,
                );
                Ok(None)
            }
            Err(error) => Err(error),
        }
    }

    fn initial_style(
        &mut self,
        at: i64,
        levels: ReferenceLevels<'_>,
        multiple: i64,
    ) -> FinancialResult<Option<OrderStyleV1>> {
        if let Some(reference) = reference(&self.spec.policy) {
            let value = if reference.resolve == ReferenceResolveV1::Decision {
                self.decision_price
            } else {
                self.policy_reference(reference, at, levels, multiple)?
            };
            match value {
                Some(price_ticks) if price_ticks % multiple == 0 => {
                    Ok(Some(OrderStyleV1::Limit { price_ticks }))
                }
                Some(_) => {
                    self.stop(
                        "DECISION_PRICE_OFF_EFFECTIVE_GRID",
                        AlgorithmCancelCauseV1::ProtectionCorrection,
                        at,
                    );
                    Ok(None)
                }
                None => Ok(None),
            }
        } else {
            if price(self.spec.template.style).is_some_and(|value| value % multiple != 0) {
                return Err(Error::InvalidInput("algorithm template off effective grid"));
            }
            Ok(Some(self.spec.template.style))
        }
    }

    fn chase(
        &mut self,
        context: DecisionContext<'_, '_>,
        reference: BboReferenceV1,
        cadence: i64,
        max_attempts: usize,
        max_distance: i64,
    ) -> FinancialResult<()> {
        let DecisionContext {
            at,
            levels,
            multiple,
            commands,
        } = context;
        if at < self.next_release
            || self.children[0].terminal
            || self.children[0].pending.is_some()
            || self.children[0].cancel.is_some()
        {
            return Ok(());
        }
        if self.attempts >= max_attempts {
            self.stop(
                "MAXIMUM_ATTEMPTS",
                AlgorithmCancelCauseV1::MaximumAttempts,
                at,
            );
            return Ok(());
        }
        let Some(price_ticks) = self.policy_reference(reference, at, levels, multiple)? else {
            return Ok(());
        };
        let initial = self
            .initial_price
            .ok_or(Error::InvalidInput("algorithm chase initial reference"))?;
        if (i128::from(price_ticks) - i128::from(initial)).abs() > i128::from(max_distance) {
            self.stop(
                "MAXIMUM_DISTANCE",
                AlgorithmCancelCauseV1::MaximumDistance,
                at,
            );
            return Ok(());
        }
        self.next_release = at.checked_add(cadence).ok_or(Error::Overflow)?;
        if price(self.children[0].place.style) == Some(price_ticks) {
            return Ok(());
        }
        if !self.can_discretionary_action(false) {
            self.stop(
                "MAXIMUM_ACTIONS",
                AlgorithmCancelCauseV1::MaximumActions,
                at,
            );
            return Ok(());
        }
        let command_id = self.next_command_id()?;
        let revision = self
            .spec
            .template
            .revision_id
            .checked_add(self.actions as u64 + 1)
            .ok_or(Error::Overflow)?;
        let child = &mut self.children[0];
        let command = OrderCommandV1 {
            command_id,
            kind: OrderCommandKindV1::Amend {
                order_id: child.place.order_id,
                revision_id: revision,
                total: child.place.demand,
                price_ticks: Some(price_ticks),
            },
        };
        child.pending = Some(Pending {
            kind: AlgorithmPendingV1::Amend,
            command_id,
            price: Some(price_ticks),
            revision,
        });
        self.attempts += 1;
        self.record_command(command, at, commands)?;
        Ok(())
    }

    fn slicing(
        &mut self,
        context: DecisionContext<'_, '_>,
        reference: Option<BboReferenceV1>,
        maximum: i64,
        minimum: i64,
        cadence: i64,
        twap: bool,
    ) -> FinancialResult<()> {
        let DecisionContext {
            at,
            levels,
            multiple,
            commands,
        } = context;
        if at < self.next_release {
            return Ok(());
        }
        if let Some(index) = self.children.iter().position(|child| !child.terminal) {
            // One visible child. A pending submit/cancel still consumes its full
            // unfilled demand; cadence cannot restore it optimistically.
            if self.children[index].pending.is_none() && !self.children[index].cancel_sent {
                self.request_cancel(index, AlgorithmCancelCauseV1::SliceCadence, at);
            }
            return Ok(());
        }
        let (filled, _, committed) = self.entry_totals()?;
        let remaining = count(self.spec.template.demand)
            .checked_sub(filled)
            .and_then(|value| value.checked_sub(committed))
            .ok_or(Error::Overflow)?;
        if remaining == 0 {
            return Ok(());
        }
        if remaining < minimum {
            self.stop(
                "MINIMUM_CHILD_REMAINDER",
                AlgorithmCancelCauseV1::MaximumActions,
                at,
            );
            return Ok(());
        }
        if !self.can_discretionary_action(true) {
            self.stop(
                "MAXIMUM_ACTIONS",
                AlgorithmCancelCauseV1::MaximumActions,
                at,
            );
            return Ok(());
        }
        let style = if let Some(reference) = reference {
            let value = if reference.resolve == ReferenceResolveV1::Decision {
                self.decision_price
            } else {
                self.policy_reference(reference, at, levels, multiple)?
            };
            let Some(price_ticks) = value else {
                return Ok(());
            };
            if price_ticks % multiple != 0 {
                self.stop(
                    "DECISION_PRICE_OFF_EFFECTIVE_GRID",
                    AlgorithmCancelCauseV1::ProtectionCorrection,
                    at,
                );
                return Ok(());
            }
            OrderStyleV1::Limit { price_ticks }
        } else {
            if price(self.spec.template.style).is_some_and(|value| value % multiple != 0) {
                return Err(Error::InvalidInput("algorithm template off effective grid"));
            }
            self.spec.template.style
        };
        let size = if let Some(seed) = &mut self.rng {
            // Versioned LCG with modulo mapping; deterministic bounded sizing,
            // not a claim of a continuous/unbiased random size distribution.
            *seed = seed
                .wrapping_mul(6_364_136_223_846_793_005)
                .wrapping_add(1_442_695_040_888_963_407);
            let span = u64::try_from(maximum - minimum + 1).map_err(|_| Error::Overflow)?;
            minimum + i64::try_from(*seed % span).map_err(|_| Error::Overflow)?
        } else {
            maximum
        };
        let demand = demand_with_count(self.spec.template.demand, size.min(remaining));
        if self.place_child(AlgorithmChildRoleV1::Entry, demand, style, at, commands)? {
            self.next_release = if twap {
                // Skip missed slots rather than bursting an overdue schedule.
                let elapsed = i128::from(at) - i128::from(self.spec.submit_at);
                i64::try_from(
                    i128::from(self.spec.submit_at)
                        + (elapsed / i128::from(cadence) + 1) * i128::from(cadence),
                )
                .map_err(|_| Error::Overflow)?
            } else {
                at.checked_add(cadence).ok_or(Error::Overflow)?
            };
        }
        Ok(())
    }

    pub(super) fn place_child(
        &mut self,
        role: AlgorithmChildRoleV1,
        demand: OrderDemandV1,
        style: OrderStyleV1,
        at: i64,
        commands: &mut Vec<OrderCommandV1>,
    ) -> FinancialResult<bool> {
        if role != AlgorithmChildRoleV1::Entry && self.await_crossing_entry_handoff(style, at) {
            return Ok(false);
        }
        if !self.can_discretionary_action(true) {
            self.stop(
                "MAXIMUM_ACTIONS",
                AlgorithmCancelCauseV1::MaximumActions,
                at,
            );
            return Ok(false);
        }
        let ordinal = u64::try_from(self.children.len()).map_err(|_| Error::Overflow)?;
        let command_id = self.next_command_id()?;
        let mut place = self.spec.template.clone();
        place.order_id = place.order_id.checked_add(ordinal).ok_or(Error::Overflow)?;
        place.demand = demand;
        place.style = style;
        if role != AlgorithmChildRoleV1::Entry {
            place.side = -place.side;
            place.reduce_only = true;
            place.post_only = false;
            // Only an explicit bracket stop overrides the parent horizon.
            // Keep absolute expiry on retries: native admission rejects an
            // expired arrival, and the existing action budget bounds retries.
            let expires_at = match (&self.spec.policy, role) {
                (
                    AlgorithmPolicyV1::Bracket {
                        stop_expires_at: Some(expiry),
                        ..
                    },
                    AlgorithmChildRoleV1::Stop,
                )
                | (
                    AlgorithmPolicyV1::BracketHandoffV2 {
                        stop_expires_at: Some(expiry),
                        ..
                    },
                    AlgorithmChildRoleV1::Stop,
                ) => *expiry,
                (AlgorithmPolicyV1::FillBracket { spec }, AlgorithmChildRoleV1::Stop) => {
                    spec.stop_expires_at.unwrap_or(self.spec.deadline_at)
                }
                _ => self.spec.deadline_at,
            };
            place.tif = OrderTimeInForceV1::Gtd { expires_at };
        }
        self.children.push(Child {
            accepted: 0,
            filled: 0,
            lots: 0,
            working: 0,
            terminal: false,
            pending: Some(Pending {
                kind: AlgorithmPendingV1::Submit,
                command_id,
                price: price(style),
                revision: place.revision_id,
            }),
            cancel: None,
            cancel_sent: false,
            last_report_key: None,
            place: place.clone(),
            role,
        });
        self.record_command(
            OrderCommandV1 {
                command_id,
                kind: OrderCommandKindV1::Place(place),
            },
            at,
            commands,
        )?;
        Ok(true)
    }

    fn cancel_reserve(&self) -> usize {
        self.children
            .iter()
            .filter(|child| !child.terminal && !child.cancel_sent)
            .count()
    }

    fn can_discretionary_action(&self, new_child: bool) -> bool {
        self.actions + 1 + self.cancel_reserve() + usize::from(new_child)
            <= self.spec.maximum_actions
    }

    fn next_command_id(&self) -> FinancialResult<u64> {
        if self.actions >= self.spec.maximum_actions {
            return Err(Error::Capacity);
        }
        self.spec
            .command_id_base
            .checked_add(self.actions as u64)
            .ok_or(Error::Overflow)
    }

    fn record_command(
        &mut self,
        command: OrderCommandV1,
        at: i64,
        commands: &mut Vec<OrderCommandV1>,
    ) -> FinancialResult<()> {
        if command.command_id != self.next_command_id()? {
            return Err(Error::DuplicateConflict);
        }
        if self.audit_enabled {
            self.push_trace(at, None, AlgorithmTraceKindV1::Command(command.clone()));
        } else {
            self.trace_dropped = self.trace_dropped.saturating_add(1);
        }
        self.actions += 1;
        self.commands.push(command.clone());
        commands.push(command);
        Ok(())
    }

    fn emit_cancels(&mut self, at: i64, commands: &mut Vec<OrderCommandV1>) -> FinancialResult<()> {
        for index in 0..self.children.len() {
            let child = &self.children[index];
            if child.terminal
                || child.cancel.is_none()
                || child.pending.is_some()
                || child.cancel_sent
            {
                continue;
            }
            let command_id = self.next_command_id()?;
            let child = &mut self.children[index];
            let command = OrderCommandV1 {
                command_id,
                kind: OrderCommandKindV1::Cancel {
                    order_id: child.place.order_id,
                },
            };
            child.pending = Some(Pending {
                kind: AlgorithmPendingV1::Cancel,
                command_id,
                price: None,
                revision: child.place.revision_id,
            });
            child.cancel_sent = true;
            self.record_command(command, at, commands)?;
        }
        Ok(())
    }

    fn next_wake(&self, at: i64, initial_at: i64) -> Option<i64> {
        if self.stopped.is_some() || self.projection.status == AlgorithmStatusV1::Complete {
            return None;
        }
        let mut next = self.spec.deadline_at;
        if self.children.is_empty() && initial_at > at {
            next = next.min(initial_at);
        }
        if matches!(
            self.spec.policy,
            AlgorithmPolicyV1::Chase { .. } | AlgorithmPolicyV1::Slicing { .. }
        ) && self.next_release > at
            && self.children.iter().all(|child| child.pending.is_none())
        {
            next = next.min(self.next_release);
        }
        if next > at { Some(next) } else { None }
    }
}
