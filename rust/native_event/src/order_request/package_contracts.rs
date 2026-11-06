use super::*;

pub(super) fn atomic(policy: PackagePolicyV1) -> bool {
    matches!(
        policy,
        PackagePolicyV1::SimAccountAtomic
            | PackagePolicyV1::ModeledNativeSpread
            | PackagePolicyV1::ModeledRfq
    )
}

pub(super) fn hedge_binding(spec: &PackageSpecV1, hedge: &PackageHedgeV1) -> PyResult<()> {
    if spec.policy != PackagePolicyV1::HedgeAfterPrimary
        || !spec.nodes.iter().any(|node| {
            node.node_id == hedge.node_id
                && matches!(
                    &node.action,
                    PackageLegActionV1::Trade(OrderCommandV1 {
                        kind: OrderCommandKindV1::Place(OrderPlaceV1 {
                            demand: OrderDemandV1::Lots(_),
                            ..
                        }),
                        ..
                    })
                )
        })
    {
        return Err(error(
            "hedge mandate must bind a lot-sized hedge-after-primary trade",
        ));
    }
    Ok(())
}

pub(super) fn validate(
    spec: &PackageSpecV1,
    native: &FinancialReplayRequestV1,
    started_at: i64,
) -> PyResult<()> {
    PackageStateV1::new(spec.clone()).map_err(|err| error(format!("package spec: {err:?}")))?;
    if spec.starts_at < started_at
        || spec.starts_at > native.valuation.as_of
        || !native.plan.accounts.contains(&spec.account)
        || spec.deadline_at.checked_add(spec.retry_delay_ns).is_none()
    {
        return Err(error("package account/horizon/retry clock"));
    }
    if spec.net_limit_count.is_some() != spec.net_currency.is_some()
        || (matches!(
            spec.policy,
            PackagePolicyV1::ModeledRfq | PackagePolicyV1::ModeledNativeSpread
        ) && spec.net_limit_count.is_none())
    {
        return Err(error("package requires paired signed net limit/currency"));
    }
    let mut ancestors: BTreeMap<u64, BTreeSet<u64>> = BTreeMap::new();
    while ancestors.len() < spec.nodes.len() {
        let ready: Vec<_> = spec
            .nodes
            .iter()
            .filter(|node| {
                !ancestors.contains_key(&node.node_id)
                    && node.after.iter().all(|id| ancestors.contains_key(id))
            })
            .collect();
        if ready.is_empty() {
            return Err(error("package DAG cycle/missing node"));
        }
        for node in ready {
            let mut lineage: BTreeSet<_> = node.after.iter().copied().collect();
            for id in &node.after {
                lineage.extend(&ancestors[id]);
            }
            ancestors.insert(node.node_id, lineage);
        }
    }
    let mut allocations: BTreeMap<_, (i128, i128)> = BTreeMap::new();
    for node in &spec.nodes {
        if node.after.len() != node.after.iter().collect::<BTreeSet<_>>().len()
            || node.after.contains(&node.node_id)
            || node.not_before >= spec.deadline_at
        {
            return Err(error("package dependency/not-before bounds"));
        }
        if let Some(resource) = &node.resource {
            if resource.account != spec.account
                || resource.numerator > resource.denominator
                || !ancestors[&node.node_id].contains(&resource.from_node)
            {
                return Err(error("package resource account/fraction/ancestor"));
            }
            let entry = allocations
                .entry((resource.from_node, resource.account, resource.currency))
                .or_insert((0, 1));
            let numerator = entry
                .0
                .checked_mul(i128::from(resource.denominator))
                .and_then(|sum| {
                    entry
                        .1
                        .checked_mul(i128::from(resource.numerator))
                        .and_then(|part| sum.checked_add(part))
                })
                .ok_or_else(|| error("resource rational capacity overflow"))?;
            let denominator = entry
                .1
                .checked_mul(i128::from(resource.denominator))
                .ok_or_else(|| error("resource denominator overflow"))?;
            if numerator > denominator {
                return Err(error("resource fractions oversubscribe output"));
            }
            let (mut a, mut b) = (numerator, denominator);
            while b != 0 {
                (a, b) = (b, a % b);
            }
            *entry = (numerator / a, denominator / a);
        }
        match &node.action {
            PackageLegActionV1::Trade(command) => {
                let OrderCommandKindV1::Place(place) = &command.kind else {
                    return Err(error("package requires place template"));
                };
                if place.account != spec.account {
                    return Err(error("trade account must match package"));
                }
                if matches!(place.tif, OrderTimeInForceV1::Gtd {expires_at} if expires_at <= spec.starts_at.max(node.not_before))
                {
                    return Err(error("package template expires before submission"));
                }
                if atomic(spec.policy)
                    && (!matches!(place.demand, OrderDemandV1::Lots(_))
                        || node.resource.is_some()
                        || node.recovery
                        || spec.hedge.is_some())
                {
                    return Err(error(
                        "atomic package requires fixed lots trade-only profile",
                    ));
                }
            }
            PackageLegActionV1::Financial { reference_node, .. } => {
                if atomic(spec.policy)
                    || reference_node.is_some_and(|id| !ancestors[&node.node_id].contains(&id))
                {
                    return Err(error("package financial reference/atomicity"));
                }
            }
        }
    }
    if let Some(hedge) = &spec.hedge {
        hedge_binding(spec, hedge)?;
    } else if spec.policy == PackagePolicyV1::HedgeAfterPrimary
        || spec.recovery_policy == PackageRecoveryV1::Hedge
    {
        return Err(error("missing package hedge mandate"));
    }
    Ok(())
}

#[derive(Clone, Copy)]
struct Reservation {
    command: u64,
    command_end: u64,
    order: u64,
    order_end: u64,
    task: u64,
}

fn end(base: u64, span: usize) -> PyResult<u64> {
    base.checked_add(span as u64)
        .filter(|value| *value <= i64::MAX as u64)
        .ok_or_else(|| error("package reserved ID range overflow"))
}

pub(super) fn reservations(
    specs: &[PackageSpecV1],
    scheduled: &Bound<'_, PyTuple>,
    added: &[CarryEventV1],
) -> PyResult<()> {
    let mut ranges = Vec::new();
    for event in added {
        if let CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(algorithms)) = &event.action
        {
            for algorithm in algorithms {
                ranges.push(Reservation {
                    command: algorithm.command_id_base,
                    command_end: end(algorithm.command_id_base, algorithm.maximum_actions)?,
                    order: algorithm.template.order_id,
                    order_end: end(algorithm.template.order_id, algorithm.maximum_actions)?,
                    task: algorithm.template.task_id,
                });
            }
        }
    }
    for spec in specs {
        for node in &spec.nodes {
            let PackageLegActionV1::Trade(command) = &node.action else {
                continue;
            };
            let OrderCommandKindV1::Place(place) = &command.kind else {
                return Err(error("place template"));
            };
            let range = Reservation {
                command: command.command_id,
                command_end: end(
                    command.command_id,
                    spec.maximum_steps + spec.maximum_attempts + 32,
                )?,
                order: place.order_id,
                order_end: end(place.order_id, spec.maximum_attempts + 2)?,
                task: place.task_id,
            };
            if ranges.iter().any(|other: &Reservation| {
                other.task == range.task
                    || (range.command <= other.command_end && other.command <= range.command_end)
                    || (range.order <= other.order_end && other.order <= range.order_end)
            }) {
                return Err(error("package/algorithm task or reserved ID conflict"));
            }
            if !added.iter().any(|event| matches!(&event.action, CarryActionV1::Order(OrderActionV1::Configure {instruments, ..})
                if instruments.iter().any(|binding| binding.symbol == place.symbol))) { return Err(error("package symbol not bound")); }
            ranges.push(range);
        }
    }
    for row in scheduled.iter() {
        let command = commands::command(&row.getattr("command")?)?;
        for range in &ranges {
            let owned = match &command.kind {
                OrderCommandKindV1::Place(place) => {
                    (range.order..=range.order_end).contains(&place.order_id)
                        || range.task == place.task_id
                }
                OrderCommandKindV1::Amend { order_id, .. } => {
                    (range.order..=range.order_end).contains(order_id)
                }
                OrderCommandKindV1::Cancel { .. } => false,
            };
            if owned || (range.command..=range.command_end).contains(&command.command_id) {
                return Err(error(
                    "scheduled command overlaps package/algorithm namespace",
                ));
            }
        }
    }
    Ok(())
}
