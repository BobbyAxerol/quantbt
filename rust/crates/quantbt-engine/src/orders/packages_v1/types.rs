use crate::account::products::risk::ProductFactorV1;
use crate::{
    account::{carry::CarryActionV1, native_currency::*},
    orders::{algorithms_v1::AlgorithmLocusV1, execution_v1::*},
};
use quantbt_domain::ids::{AccountId, CurrencyId};
use std::collections::{BTreeMap, BTreeSet};

pub const PACKAGE_EXECUTION_SCHEMA_V1: u32 = 1;

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum PackagePolicyV1 {
    Sequential,
    Concurrent,
    HedgeAfterPrimary,
    SimAccountAtomic,
    ModeledNativeSpread,
    ModeledRfq,
    SimAccountAtomicMultiCurrency,
    SimAccountAtomicNetOutput,
}

impl PackagePolicyV1 {
    pub fn uses_atomic_execution(self) -> bool {
        matches!(
            self,
            Self::SimAccountAtomic
                | Self::ModeledNativeSpread
                | Self::ModeledRfq
                | Self::SimAccountAtomicMultiCurrency
                | Self::SimAccountAtomicNetOutput
        )
    }

    pub fn uses_public_atomic_liquidity(self) -> bool {
        matches!(
            self,
            Self::SimAccountAtomic
                | Self::SimAccountAtomicMultiCurrency
                | Self::SimAccountAtomicNetOutput
        )
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum PackageRecoveryV1 {
    Abandon,
    Retry,
    Hedge,
    Unwind,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageResourceV1 {
    pub from_node: u64,
    pub account: AccountId,
    pub currency: CurrencyId,
    pub maximum_count: i64,
    pub numerator: u32,
    pub denominator: u32,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum PackageLegActionV1 {
    Trade(OrderCommandV1),
    Financial {
        action: Box<CarryActionV1>,
        fees: Vec<FinancialFeeV1>,
        reference_node: Option<u64>,
    },
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageLegV1 {
    pub node_id: u64,
    pub after: Vec<u64>,
    pub not_before: i64,
    pub resource: Option<PackageResourceV1>,
    pub recovery: bool,
    pub action: PackageLegActionV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageHedgeV1 {
    pub node_id: u64,
    pub factor: ProductFactorV1,
    pub risk_currency: CurrencyId,
    pub target: f64,
    pub tolerance: f64,
    pub exposure_per_lot: f64,
    pub maximum_lots: i64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageSpecV1 {
    pub package_id: u64,
    pub profile_revision: u64,
    pub account: AccountId,
    pub starts_at: i64,
    pub deadline_at: i64,
    pub policy: PackagePolicyV1,
    pub nodes: Vec<PackageLegV1>,
    pub locus: AlgorithmLocusV1,
    pub maximum_steps: usize,
    pub maximum_attempts: usize,
    pub retry_delay_ns: i64,
    pub recovery_policy: PackageRecoveryV1,
    pub hedge: Option<PackageHedgeV1>,
    pub target_units: i64,
    pub net_limit_count: Option<i64>,
    pub net_currency: Option<CurrencyId>,
    pub fees_included: bool,
    pub sweep_currency: Option<CurrencyId>,
    pub risk_recovery: bool,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageQuoteV1 {
    pub quote_id: u64,
    pub profile_revision: u64,
    pub account: AccountId,
    pub package_id: u64,
    pub firm: bool,
    pub revoked: bool,
    pub valid_until: i64,
    pub minimum_units: i64,
    pub maximum_units: i64,
    pub net_currency: CurrencyId,
    pub net_price_count: i64,
    pub fees_included: bool,
    pub ratios: Vec<i64>,
    pub prices: Vec<i64>,
    pub parent_fok: bool,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageQuoteStateV1 {
    pub history: Vec<(PackageQuoteV1, i64, i64)>,
    pub remaining_units: i64,
}
impl PackageQuoteStateV1 {
    pub fn known(&self, locus: AlgorithmLocusV1, at: i64) -> Option<&PackageQuoteV1> {
        self.history
            .iter()
            .rev()
            .find(|(_, available, received)| match locus {
                AlgorithmLocusV1::Native => *available <= at,
                AlgorithmLocusV1::Client => *received <= at,
            })
            .map(|(q, _, _)| q)
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageLegStateV1 {
    pub attempts: usize,
    pub requested_count: i64,
    pub orders: Vec<u64>,
    pub event_ids: Vec<u64>,
    pub net_outputs: BTreeMap<(AccountId, CurrencyId), i128>,
    pub received_reports: BTreeSet<u64>,
    pub received_account_reports: BTreeSet<u64>,
    pub allocated_count: i64,
    #[serde(with = "crate::checkpoint_codec::labels::required")]
    pub disposition: crate::checkpoint_codec::labels::Label,
    #[serde(with = "crate::checkpoint_codec::labels::optional")]
    pub reason: Option<crate::checkpoint_codec::labels::Label>,
    pub last_at: Option<i64>,
    #[serde(with = "crate::checkpoint_codec::labels::required")]
    pub physical_disposition: crate::checkpoint_codec::labels::Label,
    pub physical_at: Option<i64>,
}
impl Default for PackageLegStateV1 {
    fn default() -> Self {
        Self {
            attempts: 0,
            requested_count: 0,
            orders: vec![],
            event_ids: vec![],
            net_outputs: BTreeMap::new(),
            received_reports: BTreeSet::new(),
            received_account_reports: BTreeSet::new(),
            allocated_count: 0,
            disposition: "WAITING",
            reason: None,
            last_at: None,
            physical_disposition: "WAITING",
            physical_at: None,
        }
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageTraceV1 {
    pub at: i64,
    pub node_id: Option<u64>,
    pub order_id: Option<u64>,
    #[serde(with = "crate::checkpoint_codec::labels::required")]
    pub kind: crate::checkpoint_codec::labels::Label,
    pub count: i64,
    #[serde(with = "crate::checkpoint_codec::labels::optional")]
    pub reason: Option<crate::checkpoint_codec::labels::Label>,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageStateV1 {
    pub spec: PackageSpecV1,
    pub nodes: BTreeMap<u64, PackageLegStateV1>,
    pub steps: usize,
    pub trace: Vec<PackageTraceV1>,
    pub trace_dropped: u64,
    pub stopped: bool,
    pub failed: bool,
    pub matched_units: i64,
    pub pending_atomic: bool,
    #[serde(with = "crate::checkpoint_codec::labels::optional")]
    pub reason: Option<crate::checkpoint_codec::labels::Label>,
    pub known_matched_units: i64,
    pub next_review: Option<i64>,
    pub actor_at: Option<i64>,
    pub actual_residual: Option<f64>,
    pub projected_residual: Option<f64>,
    pub physical_actual_residual: Option<f64>,
    pub physical_observed_at: Option<i64>,
    pub physical_valid_until: Option<i64>,
    pub residual: Option<crate::account::products::residual::ResidualAccumulatorV1>,
    pub fault_stage: Option<u8>,
    pub parent_control: Option<super::PackageParentStateV1>,
}

impl PackageStateV1 {
    pub fn new(mut spec: PackageSpecV1) -> FinancialResult<Self> {
        if spec.nodes.is_empty()
            || spec.nodes.len() > 64
            || spec.maximum_steps == 0
            || spec.maximum_steps > 4096
            || spec.maximum_attempts == 0
            || spec.maximum_attempts > 32
            || spec.retry_delay_ns <= 0
            || spec.starts_at >= spec.deadline_at
            || spec.target_units <= 0
        {
            return Err(FinancialErrorV1::InvalidInput("package bounds/clock"));
        }
        let nodes: BTreeMap<_, _> = spec
            .nodes
            .iter()
            .map(|n| (n.node_id, PackageLegStateV1::default()))
            .collect();
        if nodes.len() != spec.nodes.len() {
            return Err(FinancialErrorV1::DuplicateConflict);
        }
        let mut done = BTreeSet::new();
        for _ in 0..=spec.nodes.len() {
            for n in &spec.nodes {
                if n.after.iter().all(|id| done.contains(id)) {
                    done.insert(n.node_id);
                }
            }
        }
        if done.len() != nodes.len() {
            return Err(FinancialErrorV1::InvalidInput(
                "package dependency cycle/missing node",
            ));
        }
        let mut sorted = Vec::with_capacity(spec.nodes.len());
        let mut remaining = spec.nodes.clone();
        let mut ready = BTreeSet::new();
        while !remaining.is_empty() {
            let index = remaining
                .iter()
                .position(|n| n.after.iter().all(|id| ready.contains(id)))
                .ok_or(FinancialErrorV1::InvalidInput("package graph cycle"))?;
            let node = remaining.remove(index);
            ready.insert(node.node_id);
            sorted.push(node);
        }
        spec.nodes = sorted;
        if spec.policy == PackagePolicyV1::SimAccountAtomicNetOutput {
            Self::validate_atomic_net_output(&spec)?;
        }
        Ok(Self {
            spec,
            nodes,
            steps: 0,
            trace: vec![],
            trace_dropped: 0,
            stopped: false,
            failed: false,
            matched_units: 0,
            pending_atomic: false,
            reason: None,
            known_matched_units: 0,
            next_review: None,
            actor_at: None,
            actual_residual: None,
            projected_residual: None,
            physical_actual_residual: None,
            physical_observed_at: None,
            physical_valid_until: None,
            residual: None,
            fault_stage: None,
            parent_control: None,
        })
    }

    fn validate_atomic_net_output(spec: &PackageSpecV1) -> FinancialResult<()> {
        let scope = FinancialErrorV1::InvalidInput("ATOMIC_NET_OUTPUT_SCOPE");
        if spec.nodes.len() != 3
            || spec.locus != AlgorithmLocusV1::Native
            || spec.target_units != 1
            || spec.maximum_attempts != 1
            || spec.maximum_steps < 3
            || spec.recovery_policy != PackageRecoveryV1::Abandon
            || spec.hedge.is_some()
            || spec.risk_recovery
            || spec.sweep_currency.is_some()
            || spec.net_limit_count.is_some()
            || spec.net_currency.is_some()
            || spec.fees_included
        {
            return Err(scope);
        }
        for (index, node) in spec.nodes.iter().enumerate() {
            let PackageLegActionV1::Trade(OrderCommandV1 {
                kind: OrderCommandKindV1::Place(place),
                ..
            }) = &node.action
            else {
                return Err(scope);
            };
            if place.account != spec.account
                || !matches!(place.demand, OrderDemandV1::Lots(lots) if lots > 0)
                || !matches!(place.style, OrderStyleV1::Limit { .. })
                || place.reduce_only
                || place.post_only
                || node.recovery
            {
                return Err(scope);
            }
            match (index, &node.resource) {
                (0, None) if node.after.is_empty() => {}
                (1..=2, Some(resource))
                    if node.after.as_slice() == [spec.nodes[index - 1].node_id]
                        && resource.from_node == spec.nodes[index - 1].node_id
                        && resource.account == spec.account
                        && resource.maximum_count > 0
                        && resource.numerator == 1
                        && resource.denominator == 1 => {}
                _ => return Err(scope),
            }
        }
        Ok(())
    }
    #[expect(
        clippy::too_many_arguments,
        reason = "Keep the existing public package trace API with separate causal fields."
    )]
    pub fn trace(
        &mut self,
        at: i64,
        node: Option<u64>,
        order: Option<u64>,
        kind: &'static str,
        count: i64,
        reason: Option<&'static str>,
        audit: bool,
    ) {
        if !audit {
            return;
        }
        if self.trace.len() >= self.spec.maximum_steps.saturating_mul(8).saturating_add(32) {
            self.trace.remove(0);
            self.trace_dropped += 1;
        }
        self.trace.push(PackageTraceV1 {
            at,
            node_id: node,
            order_id: order,
            kind,
            count,
            reason,
        });
    }
    pub fn residual_statistics(
        &self,
        at: i64,
    ) -> FinancialResult<Option<crate::account::products::residual::ResidualStatisticsV1>> {
        let Some(mut reducer) = self.residual.clone() else {
            return Ok(None);
        };
        if let Some(end) = self
            .physical_valid_until
            .filter(|end| *end <= at && self.physical_observed_at.is_some_and(|last| last < *end))
        {
            let h = self
                .spec
                .hedge
                .as_ref()
                .ok_or(FinancialErrorV1::InvalidInput("missing residual mandate"))?;
            reducer.observe(
                reducer.identity,
                crate::account::products::residual::ResidualObservationV1 {
                    economic_at: end,
                    actual_delta: None,
                    target: h.target,
                    tolerance: h.tolerance,
                },
            )?;
        }
        reducer.statistics_through(at).map(Some)
    }
}
