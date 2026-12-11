use super::*;

impl CarrySessionV1 {
    pub(super) fn validate_package_namespaces(
        &self,
        specs: &[PackageSpecV1],
    ) -> FinancialResult<()> {
        let mut ranges = Vec::new();
        let mut tasks = BTreeSet::new();
        for spec in specs {
            PackageStateV1::new(spec.clone())?;
            for node in &spec.nodes {
                let PackageLegActionV1::Trade(c) = &node.action else {
                    continue;
                };
                let OrderCommandKindV1::Place(p) = &c.kind else {
                    return invalid("package requires place template");
                };
                let ce = c
                    .command_id
                    .checked_add(spec.maximum_steps as u64 + spec.maximum_attempts as u64 + 32)
                    .ok_or(FinancialErrorV1::Overflow)?;
                let oe = p
                    .order_id
                    .checked_add(spec.maximum_attempts as u64 + 2)
                    .ok_or(FinancialErrorV1::Overflow)?;
                if !tasks.insert(p.task_id)
                    || ranges.iter().any(|&(cs, cend, os, oend)| {
                        c.command_id <= cend && cs <= ce || p.order_id <= oend && os <= oe
                    })
                {
                    return invalid("cross-package identity namespace overlap");
                }
                ranges.push((c.command_id, ce, p.order_id, oe));
                if self.economic.values().any(|e| match &e.action {
                    CarryActionV1::Order(OrderActionV1::Submit(command)) => {
                        let id = match &command.kind {
                            OrderCommandKindV1::Place(p) => p.order_id,
                            OrderCommandKindV1::Cancel { order_id }
                            | OrderCommandKindV1::Amend { order_id, .. } => *order_id,
                        };
                        (c.command_id..=ce).contains(&command.command_id)
                            || !matches!(command.kind, OrderCommandKindV1::Cancel { .. })
                                && (p.order_id..=oe).contains(&id)
                    }
                    _ => false,
                }) {
                    return invalid("scheduled external command overlaps package namespace");
                }
            }
        }
        Ok(())
    }
    pub(super) fn validate_package_spec(
        &self,
        spec: &PackageSpecV1,
        at: i64,
    ) -> FinancialResult<()> {
        PackageStateV1::new(spec.clone())?;
        let order = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        if self.mode != FinancialAdmissionV1::ModelProposal
            || spec.starts_at < at
            || !self.account.plan.accounts.contains(&spec.account)
        {
            return invalid("package requires model-proposal scope/account/clock");
        }
        if spec.net_limit_count.is_some() != spec.net_currency.is_some() {
            return invalid("package signed limit/currency pair");
        }
        for c in [spec.net_currency, spec.sweep_currency]
            .into_iter()
            .flatten()
        {
            self.spec(c)?;
        }
        let mut ranges = Vec::new();
        let mut tasks = BTreeSet::new();
        for n in &spec.nodes {
            if n.after.iter().collect::<BTreeSet<_>>().len() != n.after.len()
                || n.not_before >= spec.deadline_at
            {
                return invalid("package dependency/not-before bounds");
            }
            if let Some(r) = &n.resource {
                self.spec(r.currency)?;
                if r.account != spec.account
                    || r.maximum_count <= 0
                    || r.numerator == 0
                    || r.denominator == 0
                    || r.numerator > r.denominator
                {
                    return invalid("package resource units/fraction");
                }
                let mut ancestors = n.after.clone();
                let mut seen = BTreeSet::new();
                while let Some(id) = ancestors.pop() {
                    if !seen.insert(id) {
                        continue;
                    }
                    let p = spec
                        .nodes
                        .iter()
                        .find(|p| p.node_id == id)
                        .ok_or(FinancialErrorV1::InvalidInput("package dependency missing"))?;
                    ancestors.extend(&p.after);
                }
                if !seen.contains(&r.from_node) {
                    return invalid("package resource must reference dependency ancestor");
                }
            }
            match &n.action {
                PackageLegActionV1::Trade(command) => {
                    let OrderCommandKindV1::Place(p) = &command.kind else {
                        return invalid("package trade requires place template");
                    };
                    if p.account != spec.account
                        || !order.bindings.contains_key(&p.symbol)
                        || !tasks.insert(p.task_id)
                    {
                        return invalid("package trade account/symbol/task");
                    }
                    let ce = command
                        .command_id
                        .checked_add(spec.maximum_steps as u64 + spec.maximum_attempts as u64 + 32)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    let oe = p
                        .order_id
                        .checked_add(spec.maximum_attempts as u64 + 2)
                        .ok_or(FinancialErrorV1::Overflow)?;
                    if ce > i64::MAX as u64
                        || oe > i64::MAX as u64
                        || ranges.iter().any(|&(cs, cend, os, oend)| {
                            command.command_id <= cend && cs <= ce || p.order_id <= oend && os <= oe
                        })
                    {
                        return invalid("package command/order namespace overlap");
                    }
                    ranges.push((command.command_id, ce, p.order_id, oe));
                    for algorithm in order.algorithms.values() {
                        let a = algorithm.spec();
                        if command.command_id <= a.command_id_base + a.maximum_actions as u64
                            && a.command_id_base <= ce
                            || p.order_id <= a.template.order_id + a.maximum_actions as u64
                                && a.template.order_id <= oe
                        {
                            return invalid("package overlaps algorithm namespace");
                        }
                    }
                    if spec.policy.uses_atomic_execution()
                        && (!matches!(p.demand, OrderDemandV1::Lots(_))
                            || n.resource.is_some()
                                && spec.policy != PackagePolicyV1::SimAccountAtomicNetOutput
                            || n.recovery
                            || spec.hedge.is_some())
                    {
                        return invalid("atomic package requires fixed-lot trade graph");
                    }
                }
                PackageLegActionV1::Financial {
                    action,
                    fees,
                    reference_node,
                } => {
                    if spec.policy.uses_atomic_execution() || fees.len() > 16 {
                        return invalid("atomic financial-leg combination unsupported");
                    }
                    if let Some(reference) = reference_node {
                        let mut pending = n.after.clone();
                        let mut seen = BTreeSet::new();
                        while let Some(id) = pending.pop() {
                            if seen.insert(id) {
                                let parent = spec.nodes.iter().find(|n| n.node_id == id).ok_or(
                                    FinancialErrorV1::InvalidInput("missing financial dependency"),
                                )?;
                                pending.extend(&parent.after);
                            }
                        }
                        if !seen.contains(reference) {
                            return invalid(
                                "financial reference must be an explicit dependency ancestor",
                            );
                        }
                    }
                    match &**action {
                        CarryActionV1::Borrow { account, .. }
                        | CarryActionV1::Accrue { account, .. }
                        | CarryActionV1::Repay { account, .. }
                        | CarryActionV1::Recall { account, .. }
                        | CarryActionV1::RedeemRequest { account, .. }
                            if *account == spec.account => {}
                        CarryActionV1::TransferRequest { from, .. } if *from == spec.account => {}
                        CarryActionV1::ClaimPayment { .. }
                        | CarryActionV1::RedeemAccept { .. }
                        | CarryActionV1::RedeemPayment { .. }
                        | CarryActionV1::RedeemCancel { .. }
                        | CarryActionV1::TransferCredit { .. }
                        | CarryActionV1::TransferReturn { .. } => {}
                        _ => return invalid("unsupported package financial operation or scope"),
                    }
                }
            }
        }
        for group in spec
            .nodes
            .iter()
            .filter_map(|n| n.resource.as_ref())
            .map(|r| (r.from_node, r.account, r.currency))
            .collect::<BTreeSet<_>>()
        {
            let (mut sum, mut den) = (0_i128, 1_i128);
            for r in spec
                .nodes
                .iter()
                .filter_map(|n| n.resource.as_ref())
                .filter(|r| (r.from_node, r.account, r.currency) == group)
            {
                sum = sum
                    .checked_mul(i128::from(r.denominator))
                    .and_then(|v| v.checked_add(den.checked_mul(i128::from(r.numerator))?))
                    .ok_or(FinancialErrorV1::Overflow)?;
                den = den
                    .checked_mul(i128::from(r.denominator))
                    .ok_or(FinancialErrorV1::Overflow)?;
            }
            if sum > den {
                return invalid("package resource allocations exceed actual source output");
            }
        }
        if let Some(h) = &spec.hedge {
            self.spec(h.risk_currency)?;
            if spec.policy != PackagePolicyV1::HedgeAfterPrimary
                || ![h.target, h.tolerance, h.exposure_per_lot]
                    .iter()
                    .all(|v| v.is_finite())
                || h.tolerance < 0.0
                || h.exposure_per_lot == 0.0
                || h.maximum_lots <= 0
            {
                return invalid("package hedge contract");
            }
            let Some(node) = spec.nodes.iter().find(|n| n.node_id == h.node_id) else {
                return invalid("missing package hedge node");
            };
            if !matches!(
                &node.action,
                PackageLegActionV1::Trade(OrderCommandV1 {
                    kind: OrderCommandKindV1::Place(OrderPlaceV1 {
                        demand: OrderDemandV1::Lots(_),
                        ..
                    }),
                    ..
                })
            ) {
                return invalid("hedge requires lot-sized trade template");
            }
        } else if spec.policy == PackagePolicyV1::HedgeAfterPrimary {
            return invalid("missing hedge mandate");
        }
        if matches!(
            spec.policy,
            PackagePolicyV1::ModeledRfq | PackagePolicyV1::ModeledNativeSpread
        ) && (spec.net_limit_count.is_none() || spec.net_currency.is_none())
        {
            return invalid("modeled quote package requires signed net constraint");
        }
        Ok(())
    }
}
