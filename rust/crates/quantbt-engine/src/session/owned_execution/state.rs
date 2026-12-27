//! Bounded policy/lifecycle state alongside the one native account.
use super::observed_sources::ObservedSourcesV1;
use super::*;
use std::collections::HashSet;
use std::sync::Arc;

#[derive(Clone, Debug, serde::Serialize, serde::Deserialize)]
pub struct OwnedCycleV1 {
    pub owner: i64,
    pub symbol: usize,
    pub policy: OwnedProtectionPolicyV1,
    pub sign: i8,
    pub groups: Vec<i64>,
    pub entered: bool,
    pub closing: bool,
    pub exclusive_symbol: bool,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct OwnedTargetResolutionV1 {
    pub source_index: i64,
    pub bar: usize,
    pub owner: i64,
    pub symbol: usize,
    pub desired_units: f64,
    pub valuation_price: f64,
    pub account_equity: f64,
    pub actual_owner_units: f64,
}

// Full clones belong only to explicit committed snapshots, never bar undo.
#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub struct NativeOwnedExecutionV1 {
    pub book: NativeOwnerBookV1,
    pub(super) owner_count: usize,
    pub(super) steps: Arc<[f64]>,
    pub(super) minimum_quantities: Arc<[f64]>,
    pub(super) commands: HashMap<i64, OwnedCommandPolicyV1>,
    pub(super) observed_sources: ObservedSourcesV1,
    pub(super) command_sources: Vec<i64>,
    pub(super) alias_owners: HashMap<i64, i64>,
    pub(super) alias_order: Vec<i64>,
    pub(super) cycles: Vec<OwnedCycleV1>,
    #[serde(serialize_with = "crate::checkpoint_codec::sorted_set")]
    pub(super) closed_groups: HashSet<(usize, i64, i64)>,
    pub(super) closed_order: Vec<(usize, i64, i64)>,
    pub targets: Vec<OwnedTargetResolutionV1>,
    #[serde(serialize_with = "crate::checkpoint_codec::sorted_set")]
    pub(super) target_sources: HashSet<i64>,
    pub(super) capacity: Option<Arc<[f64]>>,
    pub(super) capacity_bar: Option<usize>,
    pub(super) capacity_used: Vec<f64>,
    pub(super) capacity_total: Vec<f64>,
    pub(super) bars: usize,
    pub(super) symbols: usize,
    pub(super) limit: usize,
}

/// Immutable inputs stay shared. Only current policy/account state is copied;
/// append-only command/alias/closed/target history uses rollback cursors.
#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub struct OwnedExecutionCheckpointV1 {
    book: OwnerBookCheckpointV1,
    owner_count: usize,
    command_len: usize,
    observed_sources: ObservedSourcesV1,
    alias_len: usize,
    cycles: Vec<OwnedCycleV1>,
    closed_len: usize,
    target_len: usize,
    capacity_bar: Option<usize>,
    capacity_used: Vec<f64>,
    capacity_total: Vec<f64>,
}

impl NativeOwnedExecutionV1 {
    pub(in crate::session) fn validate_checkpoint_shape(&self) -> Result<(), String> {
        if self.symbols != self.steps.len()
            || self.minimum_quantities.len() != self.symbols
            || self.symbols == 0
            || self.capacity_used.len() != self.symbols
            || self.capacity_total.len() != self.symbols
            || self.owner_count == 0
            || self.owner_count > self.limit
            || self.bars == 0
            || self.commands.len() > self.limit
            || self.commands.len() != self.command_sources.len()
            || self.command_sources.iter().collect::<HashSet<_>>().len()
                != self.command_sources.len()
            || self
                .command_sources
                .iter()
                .any(|id| !self.commands.contains_key(id))
            || self.commands.iter().any(|(id, row)| {
                *id != row.source_index
                    || row.owner as usize >= self.owner_count
                    || row.validate().is_err()
            })
            || self.alias_owners.len() != self.alias_order.len()
            || self.alias_order.iter().collect::<HashSet<_>>().len() != self.alias_order.len()
            || self
                .alias_order
                .iter()
                .any(|id| !self.alias_owners.contains_key(id))
            || self
                .alias_owners
                .iter()
                .any(|(id, owner)| *id < 0 || *owner < 0 || *owner as usize >= self.owner_count)
            || self.closed_groups.len() != self.closed_order.len()
            || self.closed_order.iter().copied().collect::<HashSet<_>>() != self.closed_groups
            || self.targets.len() != self.target_sources.len()
            || self
                .targets
                .iter()
                .map(|r| r.source_index)
                .collect::<HashSet<_>>()
                != self.target_sources
            || self.capacity_bar.is_some_and(|bar| bar >= self.bars)
            || self
                .capacity_used
                .iter()
                .chain(&self.capacity_total)
                .any(|v| !v.is_finite() || *v < 0.0)
            || self.capacity.as_ref().is_some_and(|values| {
                values.len() != self.bars * self.symbols
                    || values.iter().enumerate().any(|(i, q)| {
                        capacity_quantity_floor_v2(*q, self.steps[i % self.symbols]).is_err()
                    })
            })
            || self.targets.iter().any(|r| {
                r.bar >= self.bars
                    || r.symbol >= self.symbols
                    || r.owner < 0
                    || r.owner as usize >= self.owner_count
            })
            || self.cycles.iter().any(|r| {
                r.symbol >= self.symbols
                    || r.owner < 0
                    || r.owner as usize >= self.owner_count
                    || r.policy.validate().is_err()
            })
        {
            return Err("invalid committed owner policy history".to_owned());
        }
        self.book
            .validate_checkpoint_shape(self.symbols, self.owner_count)
    }

    pub(in crate::session) fn checkpoint_configuration_matches(&self, other: &Self) -> bool {
        self.steps == other.steps
            && self.minimum_quantities == other.minimum_quantities
            && self.capacity == other.capacity
            && self.bars == other.bars
            && self.symbols == other.symbols
            && self.limit == other.limit
            && self.book.checkpoint_configuration_matches(&other.book)
    }

    pub fn limit_value(&self) -> usize {
        self.limit
    }
    pub fn capacity_values(&self) -> Option<&[f64]> {
        self.capacity.as_deref()
    }
    pub fn active_policies(&self) -> &[OwnedCycleV1] {
        &self.cycles
    }
    pub fn new(
        steps: Vec<f64>,
        minimum_quantities: Vec<f64>,
        multipliers: Vec<f64>,
        bars: usize,
        capacity: Option<Vec<f64>>,
        retain_details: bool,
        limit: usize,
    ) -> Result<Self, String> {
        let symbols = steps.len();
        if bars == 0
            || minimum_quantities.len() != symbols
            || minimum_quantities
                .iter()
                .any(|q| !q.is_finite() || *q < 0.0)
            || capacity.as_ref().is_some_and(|rows| {
                rows.len() != bars.checked_mul(symbols).unwrap_or(0)
                    || rows.iter().any(|q| !q.is_finite() || *q < 0.0)
            })
        {
            return Err(
                "aligned finite nonnegative native lot minima/capacity required".to_owned(),
            );
        }
        if let Some(values) = &capacity {
            if symbols == 0 {
                return Err("positive capacity symbol dimension required".to_owned());
            }
            for (i, q) in values.iter().enumerate() {
                capacity_quantity_floor_v2(*q, steps[i % symbols])?;
            }
        }
        let book = NativeOwnerBookV1::new(steps.clone(), multipliers, retain_details, limit)?;
        Ok(Self {
            book,
            owner_count: 1,
            steps: steps.into(),
            minimum_quantities: minimum_quantities.into(),
            commands: HashMap::new(),
            observed_sources: ObservedSourcesV1::default(),
            command_sources: Vec::new(),
            alias_owners: HashMap::new(),
            alias_order: Vec::new(),
            cycles: Vec::new(),
            closed_groups: HashSet::new(),
            closed_order: Vec::new(),
            targets: Vec::new(),
            target_sources: HashSet::new(),
            capacity: capacity.map(Arc::from),
            capacity_bar: None,
            capacity_used: vec![0.0; symbols],
            capacity_total: vec![0.0; symbols],
            bars,
            symbols,
            limit,
        })
    }

    pub fn register(
        &mut self,
        owner_count: usize,
        rows: Vec<OwnedCommandPolicyV1>,
    ) -> Result<(), String> {
        if owner_count < self.owner_count || owner_count > self.limit {
            return Err("append-only bounded owner namespace required".to_owned());
        }
        let mut seen = HashSet::new();
        let mut additional = 0;
        for row in &rows {
            row.validate()?;
            if row.owner as usize >= owner_count || !seen.insert(row.source_index) {
                return Err("source/owner metadata outside its unique typed namespace".to_owned());
            }
            if let Some(old) = self.commands.get(&row.source_index) {
                if old != row {
                    return Err("immutable source-command policy cannot be rebound".to_owned());
                }
            } else {
                if self.observed_sources.contains(row.source_index) {
                    return Err("a previously executed default-account source cannot acquire a later owner/policy".to_owned());
                }
                additional += 1;
            }
        }
        if self.commands.len() + additional > self.limit {
            return Err("native source-policy capacity exceeded".to_owned());
        }
        self.owner_count = owner_count;
        for row in rows {
            if !self.commands.contains_key(&row.source_index) {
                self.command_sources.push(row.source_index);
                self.commands.insert(row.source_index, row);
            }
        }
        Ok(())
    }

    #[must_use]
    pub fn metadata(&self, source: i64) -> Option<&OwnedCommandPolicyV1> {
        self.commands.get(&source)
    }

    #[must_use]
    pub fn owner_of(&self, source: i64) -> i64 {
        self.metadata(source).map_or(ACCOUNT_OWNER_V1, |m| m.owner)
    }

    #[must_use]
    pub const fn owner_count(&self) -> usize {
        self.owner_count
    }

    #[must_use]
    pub fn quantity_steps(&self) -> &[f64] {
        &self.steps
    }

    #[must_use]
    pub fn minimum_quantities(&self) -> &[f64] {
        &self.minimum_quantities
    }

    #[must_use]
    pub fn closed_groups(&self) -> Vec<(usize, i64, i64)> {
        let mut result = self.closed_order.clone();
        result.sort_unstable();
        result
    }

    #[must_use]
    pub fn capacity_totals(&self) -> &[f64] {
        &self.capacity_total
    }

    pub fn begin_bar(&mut self, bar: usize) -> Result<(), String> {
        if bar >= self.bars {
            return Err("native capacity bar outside declared tape".to_owned());
        }
        if self.capacity_bar != Some(bar) {
            self.capacity_used.fill(0.0);
            self.capacity_bar = Some(bar);
        }
        Ok(())
    }

    pub fn normalize(&self, value: f64, symbol: usize) -> Result<f64, String> {
        let step = self
            .steps
            .get(symbol)
            .ok_or_else(|| "native quantity symbol outside rules".to_owned())?;
        normalize_quantity_v1(value, *step)
    }

    #[must_use]
    pub fn available(&self, symbol: usize) -> f64 {
        let Some(capacity) = &self.capacity else {
            return f64::INFINITY;
        };
        let Some(bar) = self.capacity_bar else {
            return 0.0;
        };
        let cap = capacity[bar * self.symbols + symbol];
        let used = self.capacity_used[symbol];
        let step = self.steps[symbol];
        if step == 0.0 {
            return (cap - used).max(0.0);
        }
        // Floor the original budget once. Subtracting floats before flooring
        // would lose an entire remaining lot for 10.1 - 10.0 at step 0.1.
        let budget = capacity_quantity_floor_v2(cap, step)
            .expect("pristine and restored capacity lattice must be validated before trading");
        ((budget / step).round_ties_even() - (used / step).round_ties_even()).max(0.0) * step
    }

    fn prospective_capacity_v2(
        &self,
        symbol: usize,
        quantity: f64,
    ) -> Result<Option<(f64, f64)>, String> {
        if !quantity.is_finite() || quantity <= 0.0 || symbol >= self.symbols {
            return Err("actual finite positive capacity consumption required".to_owned());
        }
        if let Some(capacity) = &self.capacity {
            let bar = self
                .capacity_bar
                .ok_or_else(|| "capacity consumption before actual bar".to_owned())?;
            let used = self.normalize(self.capacity_used[symbol] + quantity, symbol)?;
            let cap = capacity[bar * self.symbols + symbol];
            if used > cap + capacity_tolerance_v2(used.max(cap), self.steps[symbol]) {
                return Err("actual native fills exceeded declared candle capacity".to_owned());
            }
            let total = self.normalize(self.capacity_total[symbol] + quantity, symbol)?;
            return Ok(Some((used, total)));
        }
        Ok(None)
    }

    pub(in crate::session) fn validate_capacity_commit_v2(
        &self,
        symbol: usize,
        quantity: f64,
    ) -> Result<(), String> {
        self.prospective_capacity_v2(symbol, quantity).map(|_| ())
    }

    pub fn commit_capacity(&mut self, symbol: usize, quantity: f64) -> Result<(), String> {
        if let Some((used, total)) = self.prospective_capacity_v2(symbol, quantity)? {
            self.capacity_total[symbol] = total;
            self.capacity_used[symbol] = used;
        }
        Ok(())
    }

    pub fn bind_alias(&mut self, alias: i64, owner: i64) -> Result<(), String> {
        if alias < 0 {
            return Ok(());
        }
        if let Some(old) = self.alias_owners.get(&alias) {
            if *old != owner {
                return Err("native order alias belongs to another strategy".to_owned());
            }
        } else {
            if self.alias_order.len() >= self.limit {
                return Err("native owner alias capacity exceeded".to_owned());
            }
            self.alias_owners.insert(alias, owner);
            self.alias_order.push(alias);
        }
        Ok(())
    }

    pub(super) fn close_group(
        &mut self,
        symbol: usize,
        owner: i64,
        group: i64,
    ) -> Result<(), String> {
        if group < 0 {
            return Ok(());
        }
        let key = (symbol, owner, group);
        if !self.closed_groups.contains(&key) {
            if self.closed_order.len() >= self.limit {
                return Err("native closed-cycle capacity exceeded".to_owned());
            }
            self.closed_order.push(key);
            self.closed_groups.insert(key);
        }
        Ok(())
    }

    pub(super) fn record_target(&mut self, row: OwnedTargetResolutionV1) -> Result<(), String> {
        if self.target_sources.contains(&row.source_index) {
            return Ok(());
        }
        if self.targets.len() >= self.limit {
            return Err("native target fact capacity exceeded".to_owned());
        }
        self.target_sources.insert(row.source_index);
        self.targets.push(row);
        Ok(())
    }

    pub fn reset(&mut self) {
        self.book.reset();
        self.owner_count = 1;
        self.commands.clear();
        self.command_sources.clear();
        self.observed_sources = ObservedSourcesV1::default();
        self.alias_owners.clear();
        self.alias_order.clear();
        self.cycles.clear();
        self.closed_groups.clear();
        self.closed_order.clear();
        self.targets.clear();
        self.target_sources.clear();
        self.capacity_bar = None;
        self.capacity_used.fill(0.0);
        self.capacity_total.fill(0.0);
    }

    #[must_use]
    pub fn checkpoint(&self) -> OwnedExecutionCheckpointV1 {
        OwnedExecutionCheckpointV1 {
            book: self.book.checkpoint(),
            owner_count: self.owner_count,
            observed_sources: self.observed_sources.clone(),
            command_len: self.command_sources.len(),
            alias_len: self.alias_order.len(),
            cycles: self.cycles.clone(),
            closed_len: self.closed_order.len(),
            target_len: self.targets.len(),
            capacity_bar: self.capacity_bar,
            capacity_used: self.capacity_used.clone(),
            capacity_total: self.capacity_total.clone(),
        }
    }

    pub fn restore(&mut self, checkpoint: &OwnedExecutionCheckpointV1) {
        self.book.restore(&checkpoint.book);
        self.owner_count = checkpoint.owner_count;
        self.observed_sources = checkpoint.observed_sources.clone();
        for source in self.command_sources.drain(checkpoint.command_len..) {
            self.commands.remove(&source);
        }
        for alias in self.alias_order.drain(checkpoint.alias_len..) {
            self.alias_owners.remove(&alias);
        }
        self.cycles.clone_from(&checkpoint.cycles);
        for key in self.closed_order.drain(checkpoint.closed_len..) {
            self.closed_groups.remove(&key);
        }
        for row in self.targets.drain(checkpoint.target_len..) {
            self.target_sources.remove(&row.source_index);
        }
        self.capacity_bar = checkpoint.capacity_bar;
        self.capacity_used.clone_from(&checkpoint.capacity_used);
        self.capacity_total.clone_from(&checkpoint.capacity_total);
    }
}
