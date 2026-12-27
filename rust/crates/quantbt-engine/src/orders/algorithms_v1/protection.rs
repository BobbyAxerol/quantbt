use super::{
    references::{KnownRules, quantize},
    state::{ExitFamily, Observation},
    validation::*,
    *,
};
use crate::account::native_currency::{FinancialErrorV1 as Error, FinancialResult};
use crate::orders::execution_v1::*;

/// Refusals that the same order meets again: its size, price or style against
/// the instrument rules, or lots that are no longer its own to close. Returns the
/// reason reported when no other child is left to close them.
pub(super) fn refused_remainder(reason: Option<&str>) -> Option<&'static str> {
    match reason? {
        "QUANTITY_MINIMUM" | "NOTIONAL_MINIMUM" => Some("MINIMUM_CHILD_REMAINDER"),
        "QUANTITY_MAXIMUM"
        | "PRICE_BAND"
        | "UNBOUNDED_ORDER_PRICE"
        | "NO_TRADABLE_PRICE_IN_BAND"
        | "INVERSE_REQUIRES_VENUE_FIXED_LOT_IMMEDIATE" => Some("REFUSED_CHILD_REMAINDER"),
        "PROTECTED_LOTS_CLOSED" => Some("PROTECTED_LOTS_CLOSED"),
        _ => None,
    }
}

impl AlgorithmStateV1 {
    /// Lots this policy may still close, as its own actor knows them. A Client
    /// policy cannot see an unreceived outside close; the exchange still caps
    /// its orders.
    pub(super) fn known_right(&self, entry: i64, exited: i64) -> i64 {
        let released = match self.spec.locus {
            AlgorithmLocusV1::Native => self.released,
            AlgorithmLocusV1::Client => 0,
        };
        entry.saturating_sub(exited).saturating_sub(released).max(0)
    }

    pub(crate) fn protects_entries(&self) -> bool {
        protective(&self.spec.policy)
    }

    /// Child order identity and whether it is an entry.
    pub(crate) fn child_orders(&self) -> impl Iterator<Item = (u64, bool)> + '_ {
        self.children.iter().map(|child| {
            (
                child.place.order_id,
                child.role == AlgorithmChildRoleV1::Entry,
            )
        })
    }

    pub(crate) fn released_protection(&self) -> i64 {
        self.released
    }

    pub(crate) fn release_protection(&mut self, lots: i64) -> FinancialResult<()> {
        self.released = self.released.checked_add(lots).ok_or(Error::Overflow)?;
        self.refresh_projection()
    }

    /// Restore the exchange fact beside an already validated projection.
    pub(crate) fn restore_released_protection(&mut self, lots: i64) {
        self.released = lots;
    }

    pub(super) fn require_modeled_path_protection(&self) -> FinancialResult<()> {
        if self.spec.locus != AlgorithmLocusV1::Native
            || !matches!(self.spec.template.side, -1 | 1)
            || !matches!(&self.spec.policy, AlgorithmPolicyV1::FillBracket { spec }
                if spec.source == TriggerSourceV1::Last)
        {
            return Err(Error::InvalidInput("algorithm modeled path protection"));
        }
        Ok(())
    }

    /// Evaluate one distinct visit supplied in causal cursor order by the
    /// modeled path owner. A repeated price at the same close can be a new
    /// visit. It must neither be collapsed nor cached for report reconciliation.
    pub(crate) fn on_modeled_path_price(&mut self, price: i64, at: i64) -> FinancialResult<()> {
        self.require_modeled_path_protection()?;
        let mut staged = self.clone();
        staged.record_price(TriggerSourceV1::Last, price, at, false)?;
        staged.refresh_projection()?;
        *self = staged;
        Ok(())
    }

    /// Native suffix thresholds that can still latch for the open protection.
    /// The path owner selects the first crossing from the eligible cursor.
    pub(crate) fn modeled_path_trigger_levels(
        &self,
        at: i64,
    ) -> FinancialResult<Vec<(AlgorithmChildRoleV1, i64)>> {
        self.require_modeled_path_protection()?;
        if !self.protection.activated || self.stopped.is_some() || at >= self.spec.deadline_at {
            return Ok(Vec::new());
        }
        let (_, entry_lots, _) = self.entry_totals()?;
        let (exit_lots, _) = self.exit_totals()?;
        if self.known_right(entry_lots, exit_lots) == 0 {
            return Ok(Vec::new());
        }
        let Some(rules) = self.bracket_rules() else {
            return Ok(Vec::new());
        };
        let mut levels = Vec::new();
        if !self.protection.stop_triggered && self.protection.winner != Some(ExitFamily::Profit) {
            levels.push((AlgorithmChildRoleV1::Stop, rules.stop_ticks));
        }
        if self.protection.winner != Some(ExitFamily::Stop) {
            let mut allocated = 0_i64;
            for (target, spec) in rules.take_profits.iter().enumerate() {
                if entry_lots > allocated
                    && spec.lots > 0
                    && !self.protection.profit_triggered[target]
                {
                    levels.push((
                        AlgorithmChildRoleV1::TakeProfit { target },
                        spec.trigger_ticks,
                    ));
                }
                allocated = allocated.checked_add(spec.lots).ok_or(Error::Overflow)?;
            }
        }
        Ok(levels)
    }

    pub(super) fn reconcile_protection_activation(&mut self, at: i64) -> FinancialResult<()> {
        let (filled, lots, _) = self.entry_totals()?;
        let eligible = match self.spec.policy {
            AlgorithmPolicyV1::Bracket { activation, .. }
            | AlgorithmPolicyV1::BracketHandoffV2 { activation, .. } => match activation {
                ProtectionActivationV1::PartialFill => lots > 0,
                ProtectionActivationV1::FullFill => filled == count(self.spec.template.demand),
                ProtectionActivationV1::ParentTerminalWithFill => {
                    lots > 0
                        && self
                            .children
                            .iter()
                            .filter(|child| child.role == AlgorithmChildRoleV1::Entry)
                            .all(|child| child.terminal)
                }
            },
            AlgorithmPolicyV1::FillBracket { .. } => self
                .fill_bracket
                .as_ref()
                .is_some_and(|state| state.resolved().is_some()),
            _ => false,
        };
        if eligible && !self.protection.activated {
            self.protection.activated = true;
            self.push_trace(at, None, AlgorithmTraceKindV1::ProtectionActivated);
        }
        Ok(())
    }

    pub(super) fn apply_observation(
        &mut self,
        source: TriggerSourceV1,
        price: i64,
        at: i64,
    ) -> FinancialResult<()> {
        self.record_price(source, price, at, true)
    }

    /// Keep the latest known price of a task that has not started. Nothing is
    /// evaluated or traced until an entry report activates protection.
    pub(crate) fn remember_price(&mut self, source: TriggerSourceV1, price: i64, at: i64) {
        self.observations[source.index()] = Some(Observation { price, at });
    }

    fn record_price(
        &mut self,
        source: TriggerSourceV1,
        price: i64,
        at: i64,
        cache: bool,
    ) -> FinancialResult<()> {
        if price <= 0 {
            return Err(Error::InvalidInput("algorithm observation price"));
        }
        self.advance(at)?;
        if cache {
            let observation = Observation { price, at };
            if self.observations[source.index()] == Some(observation) {
                return Ok(());
            }
            self.observations[source.index()] = Some(observation);
        }
        self.push_trace(
            at,
            None,
            AlgorithmTraceKindV1::Observation {
                source,
                price_ticks: price,
            },
        );
        self.evaluate_price(source, price, at)
    }

    pub(super) fn evaluate_known_protection(&mut self, at: i64) -> FinancialResult<()> {
        let Some(source) = self.bracket_source() else {
            return Ok(());
        };
        if let Some(observation) = self.observations[source.index()] {
            self.push_trace(
                at,
                None,
                AlgorithmTraceKindV1::ProtectionEvaluation {
                    source,
                    price_ticks: observation.price,
                    observed_at: observation.at,
                },
            );
            self.evaluate_price(source, observation.price, at)?;
        }
        Ok(())
    }

    fn evaluate_price(
        &mut self,
        source: TriggerSourceV1,
        price: i64,
        at: i64,
    ) -> FinancialResult<()> {
        if self.stopped.is_some() || at >= self.spec.deadline_at {
            return Ok(());
        }
        if let Some(rules) = self.bracket_rules() {
            if source == rules.source && self.protection.activated {
                let stop_ticks = rules.stop_ticks;
                let take_profits = rules.take_profits.to_vec();
                if self.adverse_cross(price, stop_ticks) {
                    self.trigger_stop(stop_ticks, at);
                } else if self.protection.winner != Some(ExitFamily::Stop) {
                    let (_, eligible_lots, _) = self.entry_totals()?;
                    let mut allocated = 0_i64;
                    for (target, spec) in take_profits.iter().enumerate() {
                        let eligible = (eligible_lots - allocated).max(0).min(spec.lots);
                        allocated = allocated.checked_add(spec.lots).ok_or(Error::Overflow)?;
                        if eligible > 0
                            && self.favorable_cross(price, spec.trigger_ticks)
                            && !self.protection.profit_triggered[target]
                        {
                            self.protection.profit_triggered[target] = true;
                            self.push_trace(
                                at,
                                None,
                                AlgorithmTraceKindV1::Trigger {
                                    role: AlgorithmChildRoleV1::TakeProfit { target },
                                    price_ticks: spec.trigger_ticks,
                                },
                            );
                            self.trigger_oco(ExitFamily::Profit, at);
                        }
                    }
                }
            }
            return Ok(());
        }
        match self.spec.policy.clone() {
            AlgorithmPolicyV1::Trailing {
                source: selected,
                activation_ticks,
                distance,
                ..
            } if source == selected && !self.protection.stop_triggered => {
                let (_, lots, _) = self.entry_totals()?;
                if lots == 0 {
                    return Ok(());
                }
                if !self.protection.activated {
                    if activation_ticks
                        .is_some_and(|threshold| !self.favorable_cross(price, threshold))
                    {
                        return Ok(());
                    }
                    self.protection.activated = true;
                    self.push_trace(at, None, AlgorithmTraceKindV1::ProtectionActivated);
                }
                // Test against the previous stop BEFORE updating the extreme.
                if self
                    .protection
                    .trailing_stop
                    .is_some_and(|stop| self.adverse_cross(price, stop))
                {
                    self.trigger_stop(self.protection.trailing_stop.unwrap_or(price), at);
                } else if self
                    .protection
                    .extreme
                    .is_none_or(|old| old != price && self.favorable_cross(price, old))
                {
                    let distance = match distance {
                        TrailingDistanceV1::Ticks(value) => value,
                        TrailingDistanceV1::Ppm(value) => i64::try_from(
                            (i128::from(price) * i128::from(value) + 999_999) / 1_000_000,
                        )
                        .map_err(|_| Error::Overflow)?,
                    };
                    let stop = i128::from(price)
                        - i128::from(self.spec.template.side) * i128::from(distance);
                    let stop = i64::try_from(stop).map_err(|_| Error::Overflow)?;
                    if stop <= 0 {
                        return Err(Error::InvalidInput("algorithm trailing nonpositive stop"));
                    }
                    self.protection.extreme = Some(price);
                    self.protection.trailing_stop = Some(stop);
                    self.push_trace(
                        at,
                        None,
                        AlgorithmTraceKindV1::TrailingExtreme {
                            price_ticks: price,
                            stop_ticks: stop,
                        },
                    );
                }
            }
            _ => {}
        }
        Ok(())
    }

    fn favorable_cross(&self, price: i64, threshold: i64) -> bool {
        if self.spec.template.side == 1 {
            price >= threshold
        } else {
            price <= threshold
        }
    }

    fn adverse_cross(&self, price: i64, threshold: i64) -> bool {
        if self.spec.template.side == 1 {
            price <= threshold
        } else {
            price >= threshold
        }
    }

    fn trigger_stop(&mut self, stop: i64, at: i64) {
        if self.protection.stop_triggered || self.protection.winner == Some(ExitFamily::Profit) {
            return;
        }
        self.protection.stop_triggered = true;
        self.push_trace(
            at,
            None,
            AlgorithmTraceKindV1::Trigger {
                role: AlgorithmChildRoleV1::Stop,
                price_ticks: stop,
            },
        );
        self.trigger_oco(ExitFamily::Stop, at);
        // Fill-OCO cannot borrow TP commitments or cancel them on trigger.
        // Until an actual fill releases/cancels siblings, the stop can wait.
        for index in 0..self.children.len() {
            let cause = match self.children[index].role {
                AlgorithmChildRoleV1::Entry => AlgorithmCancelCauseV1::EntryAfterProtectionTrigger,
                _ => continue,
            };
            self.request_cancel(index, cause, at);
        }
    }

    pub(super) fn reconcile_protection_rearm(&mut self, at: i64) -> FinancialResult<()> {
        if self.protection.winner != Some(ExitFamily::Profit) {
            return Ok(());
        }
        let (_, entry, _) = self.entry_totals()?;
        let (exited, _) = self.exit_totals()?;
        let stop_terminal = self
            .children
            .iter()
            .filter(|child| child.role == AlgorithmChildRoleV1::Stop)
            .all(|child| child.terminal);
        let profit_filled = self.children.iter().any(|child| {
            matches!(child.role, AlgorithmChildRoleV1::TakeProfit { .. }) && child.lots > 0
        });
        let profit_terminal = self
            .children
            .iter()
            .filter(|child| matches!(child.role, AlgorithmChildRoleV1::TakeProfit { .. }))
            .all(|child| child.terminal);
        if self.known_right(entry, exited) > 0
            && stop_terminal
            && (profit_filled || profit_terminal)
        {
            self.protection.winner = None;
            self.protection.revision = self
                .protection
                .revision
                .checked_add(1)
                .ok_or(Error::Overflow)?;
            self.push_trace(
                at,
                None,
                AlgorithmTraceKindV1::ProtectionRearmed {
                    revision: self.protection.revision,
                },
            );
        }
        Ok(())
    }

    fn trigger_oco(&mut self, family: ExitFamily, at: i64) {
        let trigger_cancel = self.bracket_oco() == Some(OcoCancelV1::Trigger);
        if !trigger_cancel || self.protection.winner.is_some() {
            return;
        }
        self.protection.winner = Some(family);
        for index in 0..self.children.len() {
            let sibling = match self.children[index].role {
                AlgorithmChildRoleV1::Entry => family == ExitFamily::Stop,
                AlgorithmChildRoleV1::Stop => family == ExitFamily::Profit,
                AlgorithmChildRoleV1::TakeProfit { .. } => family == ExitFamily::Stop,
            };
            if sibling {
                self.request_cancel(index, AlgorithmCancelCauseV1::OcoTrigger, at);
            }
        }
    }

    // The original stop remains eligible. Once STP has canceled it,
    // resubmitting on its own receipt can consume the entire action budget
    // before the entry cancel takes effect. Wait for authoritative terminal
    // entry knowledge, including any additional fills during the cancel.
    fn stop_waits_for_entry_cancel(&self) -> bool {
        self.children.iter().any(|child| {
            child.role == AlgorithmChildRoleV1::Entry && !child.terminal && child.cancel.is_some()
        }) && self.children.iter().any(|child| {
            child.role == AlgorithmChildRoleV1::Stop
                && child.terminal
                && child
                    .last_report_key
                    .and_then(|(_, id)| self.reports.get(&id))
                    .is_some_and(|row| row.reason == Some("STP_CANCEL_TAKER"))
        })
    }

    // Reject receipts are wakes too. Re-emitting the same refused leg on its
    // own receipt drains the action budget before the stop can fire, and at
    // zero latency it exhausts the clock and fails the whole run.
    // A re-quantized limit or a new definition is a distinct proposal, and so
    // is a quantity on the other side of a refused size limit. Any other rule
    // refuses every quantity. Closed lots come back only with a later entry
    // fill.
    fn refused_unchanged(
        &self,
        role: AlgorithmChildRoleV1,
        lots: i64,
        style: OrderStyleV1,
        rules: Option<KnownRules<'_>>,
    ) -> Option<&'static str> {
        // Two exits can be in flight at once. The receipt of one must not send
        // the other again, so look at every refused child and not only the last.
        self.children
            .iter()
            .filter(|child| child.role == role && child.terminal && child.place.style == style)
            .find_map(|child| {
                let row = self.reports.get(&child.last_report_key?.1)?;
                let OrderDemandV1::Lots(refused) = child.place.demand else {
                    return None;
                };
                let same_rules = rules.is_none_or(|known| known.already_judged(row.report_id));
                let holds = row.kind == OrderReportKindV1::Rejected
                    && match row.reason? {
                        "PROTECTED_LOTS_CLOSED" => !self.entry_filled_after(row.report_id),
                        "QUANTITY_MAXIMUM" => same_rules && lots >= refused,
                        "QUANTITY_MINIMUM" | "NOTIONAL_MINIMUM" => same_rules && lots <= refused,
                        _ => same_rules,
                    };
                holds.then(|| refused_remainder(row.reason))?
            })
    }

    /// Lots bought after a refusal are a new right. Report numbers follow the
    /// order of events, also inside one nanosecond.
    fn entry_filled_after(&self, refusal: u64) -> bool {
        self.children.iter().any(|child| {
            child.role == AlgorithmChildRoleV1::Entry
                && self.reports.values().any(|row| {
                    row.order_id == child.place.order_id
                        && row.fill_delta_lots > 0
                        && row.report_id > refusal
                })
        })
    }

    /// Whether any exit of this policy was refused on arrival.
    pub(crate) fn has_refused_exit(&self) -> bool {
        self.children.iter().any(|child| {
            child.role != AlgorithmChildRoleV1::Entry
                && child
                    .last_report_key
                    .and_then(|(_, id)| self.reports.get(&id))
                    .is_some_and(|row| row.kind == OrderReportKindV1::Rejected)
        })
    }

    /// A Client can learn of a halt from its own refused exit before the feed
    /// shows it. Only a later book fact can say that the market has reopened.
    pub(super) fn told_of_halt_after(&self, book_known_at: Option<i64>) -> bool {
        self.spec.locus == AlgorithmLocusV1::Client
            && self.children.iter().any(|child| {
                child.role != AlgorithmChildRoleV1::Entry
                    && child
                        .last_report_key
                        .and_then(|(_, id)| self.reports.get(&id))
                        .is_some_and(|row| {
                            row.reason == Some("ORDER_MARKET_HALTED")
                                && book_known_at.is_none_or(|known| known <= row.economic_at)
                        })
            })
    }

    pub(super) fn emit_protection(
        &mut self,
        at: i64,
        multiple: i64,
        rules: Option<KnownRules<'_>>,
        commands: &mut Vec<OrderCommandV1>,
    ) -> FinancialResult<()> {
        if !self.protection.activated || self.stopped.is_some() {
            return Ok(());
        }
        let (_, entry, _) = self.entry_totals()?;
        let (exited, committed) = self.exit_totals()?;
        if exited
            .checked_add(committed)
            .is_none_or(|used| used > entry)
        {
            return Err(Error::InvalidInput("algorithm protection overcommitment"));
        }
        // A working exit can briefly exceed a right that shrank after it was
        // sent. The exchange caps its fills; no new exit is sent meanwhile.
        let mut free = (self.known_right(entry, exited) - committed).max(0);
        if free == 0 {
            return Ok(());
        }
        if self.protection.stop_triggered && self.protection.winner != Some(ExitFamily::Profit) {
            if self.stop_waits_for_entry_cancel() {
                return Ok(());
            }
            let limit =
                if let Some(bracket) = self.bracket_rules() {
                    bracket.stop_limit_ticks
                } else {
                    match self.spec.policy {
                        AlgorithmPolicyV1::Trailing {
                            stop_limit_offset_ticks,
                            ..
                        } => match stop_limit_offset_ticks {
                            Some(offset) => Some(
                                i64::try_from(
                                    i128::from(self.protection.trailing_stop.ok_or(
                                        Error::InvalidInput("algorithm trailing trigger"),
                                    )?) - i128::from(self.spec.template.side) * i128::from(offset),
                                )
                                .map_err(|_| Error::Overflow)?,
                            ),
                            None => None,
                        },
                        _ => return Ok(()),
                    }
                };
            let style = match limit {
                Some(value) => OrderStyleV1::Limit {
                    price_ticks: quantize(value, -self.spec.template.side, multiple)?,
                },
                None => OrderStyleV1::Market,
            };
            if let Some(reason) =
                self.refused_unchanged(AlgorithmChildRoleV1::Stop, free, style, rules)
            {
                // Do not cancel siblings or an entry that can still increase the lot count.
                if self.children.iter().all(|child| child.terminal) {
                    self.stop(reason, AlgorithmCancelCauseV1::ProtectionCorrection, at);
                }
                return Ok(());
            }
            self.place_child(
                AlgorithmChildRoleV1::Stop,
                OrderDemandV1::Lots(free),
                style,
                at,
                commands,
            )?;
            return Ok(());
        }
        let Some(bracket) = self.bracket_rules() else {
            return Ok(());
        };
        let targets = bracket.take_profits.to_vec();
        if self.protection.winner == Some(ExitFamily::Stop) {
            return Ok(());
        }
        let mut prior_allocation = 0_i64;
        for (target, spec) in targets.iter().enumerate() {
            let allocation = (entry - prior_allocation).max(0).min(spec.lots);
            prior_allocation = prior_allocation
                .checked_add(spec.lots)
                .ok_or(Error::Overflow)?;
            if !self.protection.profit_triggered[target] || free == 0 {
                continue;
            }
            let used = self
                .children
                .iter()
                .filter(|child| child.role == AlgorithmChildRoleV1::TakeProfit { target })
                .try_fold(0_i64, |sum, child| {
                    sum.checked_add(child.lots)
                        .and_then(|value| value.checked_add(child.commitment()))
                        .ok_or(Error::Overflow)
                })?;
            let size = (allocation - used).max(0).min(free);
            if size > 0 {
                let role = AlgorithmChildRoleV1::TakeProfit { target };
                let style = OrderStyleV1::Limit {
                    price_ticks: quantize(spec.limit_ticks, -self.spec.template.side, multiple)?,
                };
                if self.refused_unchanged(role, size, style, rules).is_some() {
                    continue;
                }
                let placed =
                    self.place_child(role, OrderDemandV1::Lots(size), style, at, commands)?;
                if !placed {
                    break;
                }
                free -= size;
            }
        }
        Ok(())
    }
}
