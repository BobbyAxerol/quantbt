use super::fill_bracket::FillBracketStateV1;
use super::references::{KnownRules, ReferenceLevels};
use super::{types::*, validation::*};
use crate::account::native_currency::{FinancialErrorV1 as Error, FinancialResult};
use crate::orders::{
    execution_v1::*,
    liquidity_v1::{LiquidityLevelViewV1, LiquidityStateV1},
};
use std::collections::BTreeMap;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct Pending {
    pub kind: AlgorithmPendingV1,
    pub command_id: u64,
    pub price: Option<i64>,
    pub revision: u64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct Child {
    pub place: OrderPlaceV1,
    pub role: AlgorithmChildRoleV1,
    pub accepted: i64,
    pub filled: i64,
    pub lots: i64,
    pub working: i64,
    pub terminal: bool,
    pub pending: Option<Pending>,
    pub cancel: Option<AlgorithmCancelCauseV1>,
    pub cancel_sent: bool,
    pub last_report_key: Option<(i64, u64)>,
}

impl Child {
    pub fn commitment(&self) -> i64 {
        if self.terminal {
            0
        } else if self
            .pending
            .as_ref()
            .is_some_and(|row| row.kind == AlgorithmPendingV1::Submit)
        {
            (count(self.place.demand) - self.filled).max(0)
        } else {
            self.working
        }
    }

    pub fn view(&self) -> AlgorithmChildViewV1 {
        AlgorithmChildViewV1 {
            order_id: self.place.order_id,
            role: self.role,
            original_demand: self.place.demand,
            accepted_count: self.accepted,
            filled_count: self.filled,
            actual_fill_lots: self.lots,
            working_count: self.working,
            committed_count: self.commitment(),
            pending: self.pending.as_ref().map(|row| row.kind),
            terminal: self.terminal,
            accepted_price_ticks: if self.accepted > 0 {
                price(self.place.style)
            } else {
                None
            },
            revision_id: self.place.revision_id,
            cancel_cause: self.cancel,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct Observation {
    pub price: i64,
    pub at: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) enum ExitFamily {
    Stop,
    Profit,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct Protection {
    pub activated: bool,
    pub stop_triggered: bool,
    pub profit_triggered: Vec<bool>,
    pub extreme: Option<i64>,
    pub trailing_stop: Option<i64>,
    pub winner: Option<ExitFamily>,
    pub revision: u64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct AlgorithmStateV1 {
    pub(super) external_cancels: BTreeMap<u64, u64>,
    pub(super) spec: AlgorithmSpecV1,
    pub(super) children: Vec<Child>,
    pub(super) commands: Vec<OrderCommandV1>,
    pub(super) reports: BTreeMap<u64, OrderReportV1>,
    pub(super) actions: usize,
    pub(super) trace: Vec<AlgorithmTraceV1>,
    pub(super) trace_dropped: usize,
    pub(super) audit_enabled: bool,
    pub(super) frontier: Option<i64>,
    pub(super) next_release: i64,
    pub(super) decision_price: Option<i64>,
    pub(super) initial_price: Option<i64>,
    pub(super) submit_latency_ns: Option<i64>,
    pub(super) attempts: usize,
    pub(super) rng: Option<u64>,
    #[serde(with = "crate::checkpoint_codec::labels::optional")]
    pub(super) stopped: Option<crate::checkpoint_codec::labels::Label>,
    pub(super) observations: [Option<Observation>; 3],
    pub(super) protection: Protection,
    pub(super) fill_bracket: Option<FillBracketStateV1>,
    pub(super) projection: AlgorithmOutputV1,
    /// Entry lots another order, an expiry or a liquidation already closed.
    /// Exchange truth, so only a Native policy reads it for its own decisions.
    /// A checkpoint carries it in a separate section, and only when nonzero.
    #[serde(skip)]
    pub(super) released: i64,
}

impl AlgorithmStateV1 {
    pub(crate) fn modeled_path_activation_report_id(&self) -> Option<u64> {
        self.fill_bracket.as_ref()?.activation_first_report_id()
    }

    pub fn new(spec: AlgorithmSpecV1) -> FinancialResult<Self> {
        validate(&spec)?;
        let target = count(spec.template.demand);
        let unit = match spec.template.demand {
            OrderDemandV1::Lots(_) => AlgorithmQuantityUnitV1::Lots,
            OrderDemandV1::Quote { mode, .. } => AlgorithmQuantityUnitV1::QuoteCount { mode },
        };
        let profit_count = match &spec.policy {
            AlgorithmPolicyV1::Bracket { take_profits, .. }
            | AlgorithmPolicyV1::BracketHandoffV2 { take_profits, .. } => take_profits.len(),
            AlgorithmPolicyV1::FillBracket { spec } => spec.take_profits.len(),
            _ => 0,
        };
        let rng = match spec.policy {
            AlgorithmPolicyV1::Slicing { random_seed, .. } => random_seed,
            _ => None,
        };
        let fill_bracket = match &spec.policy {
            AlgorithmPolicyV1::FillBracket { spec: plan } => Some(FillBracketStateV1::new(
                plan.clone(),
                spec.template.side,
                target,
            )?),
            _ => None,
        };
        let projection = AlgorithmOutputV1 {
            spec: spec.clone(),
            knowledge: AlgorithmKnowledgeV1::ActorKnown,
            known_at: None,
            unit,
            original_target: spec.template.demand,
            original_target_count: target,
            filled_count: 0,
            actual_fill_lots: 0,
            working_count: 0,
            pending_count: 0,
            unreleased_count: target,
            terminal_unfilled_count: 0,
            exit_fill_lots: 0,
            open_protection_lots: 0,
            virtual_protection_lots: 0,
            exit_committed_lots: 0,
            pending_protection_lots: 0,
            protection_activated: false,
            protection_revision: 0,
            stop_triggered: false,
            profit_triggered: vec![false; profit_count],
            trailing_extreme_ticks: None,
            trailing_stop_ticks: None,
            fill_bracket: fill_bracket.as_ref().map(FillBracketStateV1::output),
            status: AlgorithmStatusV1::Waiting,
            reason: None,
            actions: 0,
            children: Vec::new(),
            trace: Vec::new(),
            trace_dropped: 0,
            audit_enabled: true,
        };
        Ok(Self {
            external_cancels: BTreeMap::new(),
            next_release: spec.submit_at,
            spec,
            children: Vec::new(),
            commands: Vec::new(),
            reports: BTreeMap::new(),
            actions: 0,
            trace: Vec::new(),
            trace_dropped: 0,
            audit_enabled: true,
            frontier: None,
            decision_price: None,
            initial_price: None,
            submit_latency_ns: None,
            attempts: 0,
            rng,
            stopped: None,
            observations: [None; 3],
            protection: Protection {
                activated: false,
                stop_triggered: false,
                profit_triggered: vec![false; profit_count],
                extreme: None,
                trailing_stop: None,
                winner: None,
                revision: 0,
            },
            fill_bracket,
            projection,
            released: 0,
        })
    }

    pub fn spec(&self) -> &AlgorithmSpecV1 {
        &self.spec
    }

    pub fn owns_order(&self, id: u64) -> bool {
        self.children.iter().any(|child| child.place.order_id == id)
    }

    pub fn has_report(&self, id: u64) -> bool {
        self.reports.contains_key(&id)
    }
    pub fn report_capacity(&self) -> usize {
        (self.spec.maximum_actions * 16).min(MAXIMUM_ALGORITHM_REPORTS_V1)
    }

    /// A previously delivered quantity-unknown notice can become usable only
    /// at this current actor frontier, never its old transport timestamp.
    pub fn establish_frontier(&mut self, at: i64) -> FinancialResult<()> {
        self.advance(at)?;
        self.refresh_projection()
    }

    /// MAIN supplies only a cancel identity already present in an actor-eligible
    /// canonical report. This never imports undelivered command/account state.
    pub fn observe_external_cancel(&mut self, command: &OrderCommandV1) -> FinancialResult<()> {
        let OrderCommandKindV1::Cancel { order_id } = command.kind else {
            return Err(Error::InvalidInput(
                "algorithm external control must be cancel",
            ));
        };
        if !self.owns_order(order_id) {
            return Err(Error::InvalidInput("algorithm external cancel child"));
        }
        if self.commands.iter().any(|row| row == command) {
            return Ok(());
        }
        // The exact internally issued cancel above is a legitimate echo.
        // Reserve future command IDs as well, just like MAIN at ingress.
        let base = self.spec.command_id_base;
        if (base..=base + self.spec.maximum_actions as u64).contains(&command.command_id) {
            return Err(Error::DuplicateConflict);
        }
        if let Some(old) = self.external_cancels.get(&command.command_id) {
            return if *old == order_id {
                Ok(())
            } else {
                Err(Error::DuplicateConflict)
            };
        }
        if self.external_cancels.len() >= MAXIMUM_ALGORITHM_REPORTS_V1 {
            return Err(Error::Capacity);
        }
        self.external_cancels.insert(command.command_id, order_id);
        Ok(())
    }

    pub fn output(&self) -> AlgorithmOutputV1 {
        self.projection.clone()
    }

    pub fn set_audit(&mut self, enabled: bool) {
        self.audit_enabled = enabled;
        if !enabled {
            self.trace_dropped = self.trace_dropped.saturating_add(self.trace.len());
            self.trace.clear();
            self.projection.trace.clear();
        }
        self.projection.audit_enabled = enabled;
        self.projection.trace_dropped = self.trace_dropped;
    }

    /// Bind once, before any wake/report/observation. Only the first Arrival
    /// uses this delay; MAIN's native local cancel/amend path adds no latency.
    pub fn initialize_submit_latency(&mut self, ns: i64) -> FinancialResult<()> {
        if ns < 0 || self.frontier.is_some() {
            return Err(Error::InvalidInput("algorithm latency initialization"));
        }
        self.spec.submit_at.checked_add(ns).ok_or(Error::Overflow)?;
        if self.submit_latency_ns.is_some_and(|old| old != ns) {
            return Err(Error::DuplicateConflict);
        }
        self.submit_latency_ns = Some(ns);
        Ok(())
    }

    pub fn on_report(&mut self, report: &OrderReportV1) -> FinancialResult<()> {
        self.on_report_with_cached_price(report, true)
    }

    /// Reconcile native state without reusing a price from before eligibility.
    /// The modeled path owner delivers the next eligible price separately.
    pub(crate) fn on_modeled_path_report(&mut self, report: &OrderReportV1) -> FinancialResult<()> {
        self.require_modeled_path_protection()?;
        self.on_report_with_cached_price(report, false)
    }

    fn on_report_with_cached_price(
        &mut self,
        report: &OrderReportV1,
        evaluate_cached_price: bool,
    ) -> FinancialResult<()> {
        if let Some(old) = self.reports.get(&report.report_id) {
            return if old == report {
                Ok(())
            } else {
                Err(Error::DuplicateConflict)
            };
        }
        let mut staged = self.clone();
        staged.apply_report(report, evaluate_cached_price)?;
        staged.refresh_projection()?;
        *self = staged;
        Ok(())
    }

    pub fn on_observation(
        &mut self,
        source: TriggerSourceV1,
        price: i64,
        at: i64,
    ) -> FinancialResult<()> {
        let mut staged = self.clone();
        staged.apply_observation(source, price, at)?;
        staged.refresh_projection()?;
        *self = staged;
        Ok(())
    }

    /// Policy-local transaction only. MAIN stages this candidate's commands and
    /// timer together, then installs the candidate. No financial owner is cloned.
    pub fn decide(
        &mut self,
        at: i64,
        levels: &[LiquidityLevelViewV1],
        price_tick_multiple: i64,
    ) -> FinancialResult<AlgorithmDecisionV1> {
        // Standalone callers supply a single clock for each price.
        self.decide_with_levels(
            at,
            ReferenceLevels {
                rows: levels,
                source: None,
                rules: None,
            },
            price_tick_multiple,
        )
    }

    pub(crate) fn decide_on_book(
        &mut self,
        at: i64,
        source: Option<&LiquidityStateV1>,
        price_tick_multiple: i64,
        rules: Option<KnownRules<'_>>,
    ) -> FinancialResult<AlgorithmDecisionV1> {
        let rows = source.map_or_else(Vec::new, |book| book.snapshots_at(at));
        self.decide_with_levels(
            at,
            ReferenceLevels {
                rows: &rows,
                source,
                rules,
            },
            price_tick_multiple,
        )
    }

    fn decide_with_levels(
        &mut self,
        at: i64,
        levels: ReferenceLevels<'_>,
        price_tick_multiple: i64,
    ) -> FinancialResult<AlgorithmDecisionV1> {
        let mut staged = self.clone();
        staged.initialize_contingent_grid(price_tick_multiple)?;
        let decision = staged.decide_inner(at, levels, price_tick_multiple)?;
        staged.refresh_projection()?;
        *self = staged;
        Ok(decision)
    }

    pub(super) fn actor_at(&self, report: &OrderReportV1) -> i64 {
        match self.spec.locus {
            AlgorithmLocusV1::Client => report.received_at,
            AlgorithmLocusV1::Native => report.available_at,
        }
    }

    pub(super) fn advance(&mut self, at: i64) -> FinancialResult<()> {
        if self.frontier.is_some_and(|previous| at < previous) {
            return Err(Error::InvalidInput("algorithm retrograde actor frontier"));
        }
        self.frontier = Some(at);
        Ok(())
    }

    pub(super) fn push_trace(
        &mut self,
        at: i64,
        order_id: Option<u64>,
        kind: AlgorithmTraceKindV1,
    ) {
        if !self.audit_enabled {
            self.trace_dropped = self.trace_dropped.saturating_add(1);
            return;
        }
        let bound = self.spec.maximum_actions * 8 + 32;
        if self.trace.len() == bound {
            self.trace.remove(0);
            self.trace_dropped = self.trace_dropped.saturating_add(1);
        }
        self.trace.push(AlgorithmTraceV1 { at, order_id, kind });
    }

    pub(super) fn entry_totals(&self) -> FinancialResult<(i64, i64, i64)> {
        self.children
            .iter()
            .filter(|child| child.role == AlgorithmChildRoleV1::Entry)
            .try_fold((0_i64, 0_i64, 0_i64), |(filled, lots, committed), child| {
                Ok((
                    filled.checked_add(child.filled).ok_or(Error::Overflow)?,
                    lots.checked_add(child.lots).ok_or(Error::Overflow)?,
                    committed
                        .checked_add(child.commitment())
                        .ok_or(Error::Overflow)?,
                ))
            })
    }

    pub(super) fn exit_totals(&self) -> FinancialResult<(i64, i64)> {
        self.children
            .iter()
            .filter(|child| child.role != AlgorithmChildRoleV1::Entry)
            .try_fold((0_i64, 0_i64), |(lots, committed), child| {
                Ok((
                    lots.checked_add(child.lots).ok_or(Error::Overflow)?,
                    committed
                        .checked_add(child.commitment())
                        .ok_or(Error::Overflow)?,
                ))
            })
    }

    pub(super) fn request_cancel(&mut self, index: usize, cause: AlgorithmCancelCauseV1, at: i64) {
        let child = &mut self.children[index];
        if !child.terminal && child.cancel.is_none() {
            child.cancel = Some(cause);
            let order_id = child.place.order_id;
            self.push_trace(
                at,
                Some(order_id),
                AlgorithmTraceKindV1::CancelRequested { cause },
            );
        }
    }

    pub(super) fn stop(&mut self, reason: &'static str, cause: AlgorithmCancelCauseV1, at: i64) {
        if self.stopped.is_none() {
            self.stopped = Some(reason);
            self.push_trace(at, None, AlgorithmTraceKindV1::Stopped { reason });
        }
        for index in 0..self.children.len() {
            self.request_cancel(index, cause, at);
        }
    }

    pub(crate) fn stop_for_modeled_maintenance(&mut self, at: i64) -> FinancialResult<()> {
        self.advance(at)?;
        self.stop(
            "MODELED_BAR_MAINTENANCE",
            AlgorithmCancelCauseV1::ProtectionCorrection,
            at,
        );
        self.refresh_projection()
    }

    pub(super) fn refresh_projection(&mut self) -> FinancialResult<()> {
        let (filled, lots, committed) = self.entry_totals()?;
        let (exit_lots, exit_committed) = self.exit_totals()?;
        let target = count(self.spec.template.demand);
        let remainder = (i128::from(target) - i128::from(filled) - i128::from(committed)).max(0);
        let remainder = i64::try_from(remainder).map_err(|_| Error::Overflow)?;
        let mut working = 0_i64;
        let mut pending = 0_i64;
        for child in self
            .children
            .iter()
            .filter(|child| child.role == AlgorithmChildRoleV1::Entry)
        {
            let bucket = if child.pending.as_ref().is_some_and(|row| {
                matches!(
                    row.kind,
                    AlgorithmPendingV1::Submit | AlgorithmPendingV1::Cancel
                )
            }) {
                &mut pending
            } else {
                &mut working
            };
            *bucket = bucket
                .checked_add(child.commitment())
                .ok_or(Error::Overflow)?;
        }
        let protected = protective(&self.spec.policy);
        let open = if protected {
            self.known_right(lots, exit_lots)
        } else {
            0
        };
        let entries_terminal = !self.children.is_empty()
            && self
                .children
                .iter()
                .filter(|child| child.role == AlgorithmChildRoleV1::Entry)
                .all(|child| child.terminal);
        let single_exhausted =
            !matches!(self.spec.policy, AlgorithmPolicyV1::Slicing { .. }) && entries_terminal;
        let complete = filled == target && committed == 0 && (!protected || open == 0);
        let terminal = self.stopped.is_some() || (single_exhausted && (!protected || open == 0));
        let (status, reason) = if self.stopped.is_some() {
            (AlgorithmStatusV1::Incomplete, self.stopped)
        } else if complete {
            (AlgorithmStatusV1::Complete, Some("KNOWN_TARGET_FILLED"))
        } else if terminal {
            (
                AlgorithmStatusV1::Incomplete,
                Some("KNOWN_CHILD_TERMINAL_REMAINDER"),
            )
        } else if self.children.is_empty() {
            (AlgorithmStatusV1::Waiting, None)
        } else {
            (AlgorithmStatusV1::Running, None)
        };
        let virtual_lots =
            if self.protection.activated && self.stopped != Some("MODELED_BAR_MAINTENANCE") {
                open
            } else {
                0
            };
        let stop_committed = self
            .children
            .iter()
            .filter(|child| child.role == AlgorithmChildRoleV1::Stop)
            .try_fold(0_i64, |sum, child| {
                sum.checked_add(child.commitment()).ok_or(Error::Overflow)
            })?;
        self.projection = AlgorithmOutputV1 {
            spec: self.spec.clone(),
            knowledge: AlgorithmKnowledgeV1::ActorKnown,
            known_at: self.frontier,
            unit: self.projection.unit,
            original_target: self.spec.template.demand,
            original_target_count: target,
            filled_count: filled,
            actual_fill_lots: lots,
            working_count: working,
            pending_count: pending,
            unreleased_count: if terminal { 0 } else { remainder },
            terminal_unfilled_count: if terminal { remainder } else { 0 },
            exit_fill_lots: exit_lots,
            open_protection_lots: open,
            virtual_protection_lots: virtual_lots,
            exit_committed_lots: exit_committed,
            pending_protection_lots: if self.protection.stop_triggered {
                (virtual_lots - stop_committed).max(0)
            } else {
                0
            },
            protection_activated: self.protection.activated,
            protection_revision: self.protection.revision,
            stop_triggered: self.protection.stop_triggered,
            profit_triggered: self.protection.profit_triggered.clone(),
            trailing_extreme_ticks: self.protection.extreme,
            trailing_stop_ticks: self.protection.trailing_stop,
            fill_bracket: self.fill_bracket.as_ref().map(FillBracketStateV1::output),
            status,
            reason,
            actions: self.actions,
            children: self.children.iter().map(Child::view).collect(),
            trace: self.trace.clone(),
            trace_dropped: self.trace_dropped,
            audit_enabled: self.audit_enabled,
        };
        Ok(())
    }
}
