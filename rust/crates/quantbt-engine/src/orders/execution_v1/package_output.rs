//! Cold package views refer to canonical reports and the single financial owner.
use super::*;
use crate::{account::native_currency::*, orders::packages_v1::*};

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageExecutionOutputV1 {
    pub matches: Vec<PackageMatchV1>,
    pub adverse: PackageAdverseV1,
    pub state: PackageStateV1,
    pub as_of: i64,
    pub audit: bool,
    pub legs: Vec<PackageActualLegV1>,
    pub quantity_complete: bool,
    pub lifecycle_complete: bool,
    pub sweep_complete: Option<bool>,
    pub balances: Vec<(quantbt_domain::ids::CurrencyId, NativeBalanceV1)>,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageMatchV1 {
    pub source_event_id: u64,
    pub quote_id: Option<u64>,
    pub units: i64,
    pub economic_at: i64,
    pub available_at: i64,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageAdverseV1 {
    #[serde(with = "crate::checkpoint_codec::labels::required")]
    pub status: crate::checkpoint_codec::labels::Label,
    pub minimum: Option<f64>,
    pub maximum: Option<f64>,
    pub paths: usize,
    pub rejected: usize,
}
impl PackageAdverseV1 {
    pub fn unavailable(status: &'static str) -> Self {
        Self {
            status,
            minimum: None,
            maximum: None,
            paths: 0,
            rejected: 0,
        }
    }
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PackageActualLegV1 {
    pub node_id: u64,
    pub filled: i64,
    pub fill_lots: i64,
    pub working: i64,
    pub pending: i64,
    pub terminal: i64,
    #[serde(with = "crate::checkpoint_codec::labels::required")]
    pub demand_unit: crate::checkpoint_codec::labels::Label,
}
impl OrderExecutionStateV1 {
    pub(super) fn package_output(
        &self,
        account: &FinancialAccountV1,
        retention: FinancialRetentionV1,
        as_of: i64,
    ) -> FinancialResult<Vec<PackageExecutionOutputV1>> {
        let mut rows = Vec::new();
        for package in self.packages.values() {
            let mut legs = Vec::new();
            let mut quantity = true;
            let mut live = false;
            for node in &package.spec.nodes {
                let state = &package.nodes[&node.node_id];
                let mut row = PackageActualLegV1 {
                    node_id: node.node_id,
                    filled: 0,
                    fill_lots: 0,
                    working: 0,
                    pending: 0,
                    terminal: 0,
                    demand_unit: "financial_operation",
                };
                if let PackageLegActionV1::Trade(template) = &node.action {
                    let OrderCommandKindV1::Place(p) = &template.kind else {
                        return Err(FinancialErrorV1::InvalidInput("package output template"));
                    };
                    row.demand_unit = match p.demand {
                        OrderDemandV1::Lots(_) => "lots",
                        OrderDemandV1::Quote { .. } => "quote_count",
                    };
                    for id in &state.orders {
                        if let Some(order) = self
                            .aliases
                            .resolve(*id as i64)
                            .and_then(|h| self.orders.get(h))
                        {
                            let q = order.lifecycle.quantities();
                            row.filled = row
                                .filled
                                .checked_add(
                                    i64::try_from(q.filled)
                                        .map_err(|_| FinancialErrorV1::Overflow)?,
                                )
                                .ok_or(FinancialErrorV1::Overflow)?;
                            row.fill_lots = row
                                .fill_lots
                                .checked_add(order.actual_fill_lots)
                                .ok_or(FinancialErrorV1::Overflow)?;
                            row.working = row
                                .working
                                .checked_add(
                                    i64::try_from(q.working)
                                        .map_err(|_| FinancialErrorV1::Overflow)?,
                                )
                                .ok_or(FinancialErrorV1::Overflow)?;
                            row.pending = row
                                .pending
                                .checked_add(
                                    i64::try_from(q.pending_submission)
                                        .map_err(|_| FinancialErrorV1::Overflow)?,
                                )
                                .ok_or(FinancialErrorV1::Overflow)?;
                            row.terminal = row
                                .terminal
                                .checked_add(
                                    i64::try_from(q.terminal_remainder)
                                        .map_err(|_| FinancialErrorV1::Overflow)?,
                                )
                                .ok_or(FinancialErrorV1::Overflow)?;
                        }
                    }
                    let original = if node.resource.is_some() {
                        state.requested_count
                    } else {
                        match p.demand {
                            OrderDemandV1::Lots(n) | OrderDemandV1::Quote { count: n, .. } => n,
                        }
                    };
                    if !node.recovery
                        && package
                            .spec
                            .hedge
                            .as_ref()
                            .is_none_or(|h| h.node_id != node.node_id)
                    {
                        quantity &= original > 0 && row.filled >= original;
                    }
                    live |= row.working > 0 || row.pending > 0;
                } else if !node.recovery {
                    quantity &= state.physical_disposition == "APPLIED";
                }
                legs.push(row);
            }
            if matches!(
                package.spec.policy,
                PackagePolicyV1::SimAccountAtomic
                    | PackagePolicyV1::ModeledNativeSpread
                    | PackagePolicyV1::ModeledRfq
            ) {
                quantity = package.matched_units
                    == package
                        .parent_control
                        .as_ref()
                        .map_or(package.spec.target_units, |p| p.accepted_target_units);
            }
            if package.spec.nodes.iter().all(|n| n.recovery) {
                quantity = legs.iter().all(|leg| {
                    let node = &package.nodes[&leg.node_id];
                    if leg.demand_unit == "financial_operation" {
                        node.physical_disposition == "APPLIED"
                    } else {
                        node.requested_count > 0 && leg.filled >= node.requested_count
                    }
                });
            }
            let balances: Vec<_> = account
                .state()
                .balances
                .iter()
                .filter(|((a, _), _)| *a == package.spec.account)
                .map(|((_, c), b)| (*c, *b))
                .collect();
            let liabilities = balances.iter().any(|(_, b)| {
                b.principal != 0
                    || b.interest != 0
                    || b.receivable != 0
                    || b.payable != 0
                    || b.locked != 0
                    || b.reserved != 0
            });
            let sweep = package.spec.sweep_currency.map(|c| {
                balances
                    .iter()
                    .all(|(key, b)| *key == c || b.fields().iter().all(|n| *n == 0))
            });
            let mut state = package.clone();
            if retention != FinancialRetentionV1::Audit {
                state.trace.clear();
            }
            rows.push(PackageExecutionOutputV1 {
                matches: vec![],
                adverse: PackageAdverseV1::unavailable("SESSION_ADAPTATION_REQUIRED"),
                state,
                as_of,
                audit: retention == FinancialRetentionV1::Audit,
                legs,
                quantity_complete: quantity,
                lifecycle_complete: quantity
                    && !live
                    && !liabilities
                    && sweep != Some(false)
                    && package.physical_valid_until.is_none_or(|end| as_of < end)
                    && package.spec.hedge.as_ref().is_none_or(|h| {
                        package
                            .physical_actual_residual
                            .is_some_and(|r| r.abs() <= h.tolerance)
                    }),
                sweep_complete: sweep,
                balances,
            });
        }
        Ok(rows)
    }
}
