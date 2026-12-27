//! One scoped Insurance Fund and an explicit ADL population on the live ledger.
use super::invalid;
use crate::{
    account::{
        carry::{
            CarryActionV1, CarryBundleV1, CarryDispositionV1, CarryEventV1, CarrySessionV1,
            CarryTraceV1,
        },
        native_currency::*,
        risk::{RiskMethodV1, assess_risk_v1},
    },
    checkpoint_codec,
    orders::execution_v1::*,
};
use std::collections::{BTreeMap, BTreeSet};

const MAX_CANDIDATES: usize = 6;
const MAX_POSITION_LOTS: u64 = (1 << 53) - 1;

fn authored_causes(event: &CarryEventV1) -> impl Iterator<Item = u64> + '_ {
    // Order lowering appends the reserved setup IDs after checking the input.
    event.causes.iter().copied().filter(|id| *id < (1 << 56))
}

fn digest(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn terminal_ioc_reports(
    orders: &OrderExecutionStateV1,
    order_id: u64,
) -> impl Iterator<Item = &PendingOrderReportV1> {
    orders
        .report_ids_by_order
        .get(&order_id)
        .into_iter()
        .flatten()
        .rev()
        .filter_map(|id| orders.reports.get(id))
        .filter(|row| {
            row.delivered
                && row.report.working_count == 0
                && row.report.terminal_unfilled_count > 0
                && matches!(
                    row.report.kind,
                    OrderReportKindV1::Canceled | OrderReportKindV1::Filled
                )
        })
}

fn ioc_receipt_digest(
    maintenance_event_id: u64,
    row: &PendingOrderReportV1,
) -> FinancialResult<[u8; 32]> {
    let material = checkpoint_codec::encode(&(
        "quantbt.binance-native-ioc-receipt.v1",
        maintenance_event_id,
        row.cause,
        row.feedback_event_id,
        &row.report,
    ))
    .map_err(|_| FinancialErrorV1::InvalidInput("Binance native IOC receipt encoding"))?;
    Ok(checkpoint_codec::digest(&material))
}

pub(super) fn validate_binance_takeover_ingress(
    request: &FinancialReplayRequestV1,
    bundle: &CarryBundleV1,
) -> FinancialResult<()> {
    let mut scopes = BTreeMap::new();
    let mut mandates = BTreeMap::new();
    let mut checks = BTreeMap::new();
    for event in &bundle.events {
        match &event.action {
            CarryActionV1::Order(OrderActionV1::BinanceTakeoverScopeV1(scope)) => {
                if scopes
                    .insert(event.event_id, (event, scope))
                    .is_some_and(|(old, _)| old != event)
                {
                    return invalid("conflicting Binance takeover scope");
                }
            }
            CarryActionV1::Order(
                OrderActionV1::BinanceTakeoverV1(mandate)
                | OrderActionV1::BinanceTakeoverNativeIocV1 { mandate, .. },
            ) => {
                if mandates
                    .insert(event.event_id, (event, mandate))
                    .is_some_and(|(old, _)| old != event)
                {
                    return invalid("conflicting Binance takeover mandate");
                }
            }
            CarryActionV1::Order(OrderActionV1::MaintenanceCheck(check)) => {
                checks.insert(event.event_id, (event, check));
            }
            _ => (),
        }
    }
    if scopes.is_empty() && mandates.is_empty() {
        return Ok(());
    }
    let Some((source, scope)) = scopes.values().next().filter(|_| scopes.len() == 1) else {
        return invalid("Binance takeover requires one immutable fund scope");
    };
    let fund = request
        .opening
        .balances
        .get(&(scope.fund, scope.settlement))
        .copied()
        .unwrap_or_default();
    if request.admission != FinancialAdmissionV1::ModelProposal
        || request.retention != FinancialRetentionV1::Audit
        || scope.account == scope.fund
        || !request.plan.accounts.contains(&scope.account)
        || !request.plan.accounts.contains(&scope.fund)
        || usize::from(scope.settlement.0) >= request.plan.currencies.len()
        || scope.capacity < 0
        || fund.available < scope.capacity
        || fund.locked != 0
        || fund.reserved != 0
        || !digest(&scope.authority_sha256)
        || source.revision != 0
        || !source.fees.is_empty()
        || authored_causes(source).next().is_some()
        || source.economic_at != source.available_at
        || source.received_at != source.available_at
        || !request.operations.is_empty()
    {
        return invalid("invalid Binance takeover scope or opening fund");
    }
    let mut configured = None;
    for row in &bundle.events {
        match &row.action {
            CarryActionV1::Order(OrderActionV1::Configure {
                risk, instruments, ..
            }) => {
                let Some(risk) = risk else {
                    return invalid("Binance takeover requires its native margin profile");
                };
                if risk.profiles.len() != 1
                    || risk.profiles[0].account != scope.account
                    || !risk.profiles[0].method.is_binance_account()
                    || row.available_at >= source.available_at
                    || configured.replace(instruments).is_some()
                {
                    return invalid("Binance takeover requires one immutable active margin trader");
                }
            }
            CarryActionV1::Order(OrderActionV1::Submit(command)) => {
                if let OrderCommandKindV1::Place(place) = &command.kind
                    && place.account != scope.account
                {
                    return invalid("Binance Insurance Fund and ADL accounts must be passive");
                }
            }
            CarryActionV1::Order(OrderActionV1::MaintenanceCheck(check))
                if check.account != scope.account =>
            {
                return invalid("Binance takeover maintenance must bind the active trader");
            }
            CarryActionV1::Order(_)
            | CarryActionV1::MarkObservation { .. }
            | CarryActionV1::FxObservation { .. } => (),
            _ => {
                return invalid(
                    "Binance takeover scope only admits order and committed price events",
                );
            }
        }
    }
    let Some(bindings) = configured else {
        return invalid("Binance takeover requires its native order owner");
    };
    let mut used = BTreeSet::new();
    for (event, mandate) in mandates.values() {
        let mut causes = authored_causes(event);
        let (Some(cause), None) = (causes.next(), causes.next()) else {
            return invalid("Binance takeover requires exactly one maintenance IOC cause");
        };
        let Some((ioc, check)) = checks.get(&cause) else {
            return invalid("Binance takeover requires a native maintenance IOC cause");
        };
        let binding = bindings
            .iter()
            .find(|binding| binding.symbol == check.symbol);
        let instrument = request.plan.instruments.get(mandate.instrument.0 as usize);
        if !used.insert(cause)
            || (mandate.account, mandate.fund, mandate.settlement)
                != (scope.account, scope.fund, scope.settlement)
            || check.account != scope.account
            || binding.is_none_or(|binding| {
                binding.kind
                    != (OrderInstrumentKindV1::Position {
                        instrument: mandate.instrument,
                    })
            })
            || instrument.is_none_or(|d| {
                d.settlement != scope.settlement
                    || !matches!(
                        d.product,
                        FinancialProductV1::Linear | FinancialProductV1::Inverse
                    )
            })
            || source.available_at >= ioc.available_at
            || ioc.available_at > mandate.ioc_terminal_at
            || mandate.ioc_terminal_at > mandate.ioc_received_at
            || mandate.ioc_received_at >= event.available_at
            || event.economic_at != event.available_at
            || event.received_at != event.available_at
            || event.revision != 0
            || !event.fees.is_empty()
            || mandate.remaining_lots == 0
            || mandate.remaining_lots.unsigned_abs() > MAX_POSITION_LOTS
            || mandate.maximum_fund_lots < 0
            || mandate.available_fund_count < 0
            || mandate.coverage_per_lot <= 0
            || mandate.bankruptcy_price.coefficient() <= 0
            || mandate.mark.value <= 0.0
            || !mandate.mark.value.is_finite()
            || mandate.mark.maximum_age_ns < 0
            || mandate.mark.revision == 0
            || mandate.mark.economic_at > mandate.mark.available_at
            || mandate.mark.available_at > event.available_at
            || !digest(&mandate.authority_sha256)
            || mandate.candidates.len() > MAX_CANDIDATES
        {
            return invalid("invalid Binance takeover mandate, clock or owned contract");
        }
        let mut accounts = BTreeSet::from([mandate.account, mandate.fund]);
        for row in &mandate.candidates {
            if !accounts.insert(row.account)
                || !request.plan.accounts.contains(&row.account)
                || row.signed_lots.unsigned_abs() > MAX_POSITION_LOTS
                || row.maximum_lots < 0
                || row.maximum_lots.unsigned_abs() > row.signed_lots.unsigned_abs()
            {
                return invalid("invalid Binance ADL account or authorized lots");
            }
        }
    }
    Ok(())
}

impl CarrySessionV1 {
    fn report_from_binance_maintenance(
        &self,
        maintenance_event_id: u64,
        check: &OrderMaintenanceCheckV1,
        row: &PendingOrderReportV1,
    ) -> bool {
        let report = &row.report;
        if report.order_id != check.order_id
            || report.command_id != check.command_id
            || report.task_id != Some(check.task_id)
            || report.account != Some(check.account)
            || report.symbol != Some(check.symbol)
        {
            return false;
        }
        let mut cause = row.cause;
        while cause != maintenance_event_id {
            let Some(event) = self.economic.get(&cause) else {
                return false;
            };
            let [parent] = event.causes.as_slice() else {
                return false;
            };
            if event.source_id != ((1 << 63) | cause) || *parent >= cause {
                return false;
            }
            cause = *parent;
        }
        true
    }

    /// Hash the exact delivered terminal remainder from this owner's maintenance IOC.
    pub fn binance_ioc_receipt_sha256_v1(
        &self,
        maintenance_event_id: u64,
    ) -> FinancialResult<Option<[u8; 32]>> {
        let Some(orders) = self.order_execution.as_ref() else {
            return Ok(None);
        };
        let Some(source) = self.economic.get(&maintenance_event_id) else {
            return Ok(None);
        };
        let CarryActionV1::Order(OrderActionV1::MaintenanceCheck(check)) = &source.action else {
            return Ok(None);
        };
        if !self.economic.values().any(|event| {
            matches!(&event.action,
                CarryActionV1::Order(OrderActionV1::BinanceTakeoverScopeV1(scope))
                    if scope.account == check.account && event.available_at < source.available_at)
        }) {
            return Ok(None);
        }
        terminal_ioc_reports(orders, check.order_id)
            .find(|row| self.report_from_binance_maintenance(maintenance_event_id, check, row))
            .map(|row| ioc_receipt_digest(maintenance_event_id, row))
            .transpose()
    }

    pub(in crate::account::carry::orders) fn execute_binance_takeover(
        &mut self,
        event: &CarryEventV1,
        mandate: &BinanceTakeoverMandateV1,
        expected_ioc_receipt: Option<&[u8; 32]>,
    ) -> FinancialResult<()> {
        let (assigned, funded) =
            self.apply_binance_takeover(event, mandate, expected_ioc_receipt)?;
        let requested_count = mandate.remaining_lots.abs();
        let disposition = if assigned == 0 {
            CarryDispositionV1::Rejected
        } else if assigned < requested_count {
            CarryDispositionV1::Shortfall
        } else {
            CarryDispositionV1::Applied
        };
        self.report.visited += 1;
        self.report.last_event = Some(event.event_id);
        self.report.rejected += usize::from(disposition == CarryDispositionV1::Rejected);
        self.report.shortfalls += usize::from(disposition == CarryDispositionV1::Shortfall);
        self.report.trace.push(CarryTraceV1 {
            event_id: event.event_id,
            economic_at: event.economic_at,
            available_at: event.available_at,
            account: Some(mandate.account),
            currency: Some(mandate.settlement),
            eligible_count: funded,
            amount_count: assigned,
            requested_count,
            disposition,
        });
        Ok(())
    }

    fn apply_binance_takeover(
        &mut self,
        event: &CarryEventV1,
        mandate: &BinanceTakeoverMandateV1,
        expected_ioc_receipt: Option<&[u8; 32]>,
    ) -> FinancialResult<(i64, i64)> {
        let Some(orders) = self.order_execution.as_ref() else {
            return invalid("Binance takeover requires an active order owner");
        };
        let Some(scope) = self
            .economic
            .values()
            .find_map(|source| match &source.action {
                CarryActionV1::Order(OrderActionV1::BinanceTakeoverScopeV1(scope))
                    if source.available_at < event.available_at =>
                {
                    Some(scope)
                }
                _ => None,
            })
        else {
            return invalid("Binance takeover scope has not opened");
        };
        let Some((maintenance_event_id, check)) = authored_causes(event)
            .next()
            .and_then(|id| self.economic.get(&id))
            .and_then(|source| match &source.action {
                CarryActionV1::Order(OrderActionV1::MaintenanceCheck(check)) => {
                    Some((source.event_id, check))
                }
                _ => None,
            })
        else {
            return invalid("Binance takeover lost its maintenance receipt authority");
        };
        let requested = mandate.remaining_lots.abs();
        let close_side = -mandate.remaining_lots.signum() as i8;
        let Some(ioc) = terminal_ioc_reports(orders, check.order_id).find(|row| {
            row.report.terminal_unfilled_count >= requested
                && row.report.economic_at == mandate.ioc_terminal_at
                && row.report.received_at == mandate.ioc_received_at
                && row.report.side == Some(close_side)
                && (expected_ioc_receipt.is_none()
                    || self.report_from_binance_maintenance(maintenance_event_id, check, row))
        }) else {
            return Ok((0, 0));
        };
        if let Some(expected) = expected_ioc_receipt
            && ioc_receipt_digest(maintenance_event_id, ioc)? != *expected
        {
            return Ok((0, 0));
        }
        let mark = self.frame.instrument_marks[mandate.instrument.0 as usize];
        let cutoff = event.available_at;
        if mark != Some(mandate.mark)
            || i128::from(cutoff) - i128::from(mandate.mark.economic_at)
                > i128::from(mandate.mark.maximum_age_ns)
            || self
                .account
                .position(mandate.account, mandate.instrument, PositionSideV1::Net)?
                .lots
                != mandate.remaining_lots
        {
            return Ok((0, 0));
        }
        let Some(template) = orders.risk.as_deref() else {
            return invalid("Binance takeover requires committed account risk");
        };
        let mut current = self.current_order_risk_request(template, cutoff)?;
        self.pending_order_risk(&mut current, None, &[], false, None, |a| {
            a == mandate.account
        })?;
        let risk = assess_risk_v1(&self.account, &current, &self.liquidity_ladder()?)?;
        let still_breached = risk.actual.units.iter().any(|row| {
            row.account == mandate.account
                && !row.flags.unavailable
                && row
                    .method
                    .as_ref()
                    .is_some_and(RiskMethodV1::is_binance_account)
                && row
                    .eligible_collateral
                    .zip(row.maintenance_margin)
                    .is_some_and(|(equity, margin)| margin > 0.0 && equity <= 1.05 * margin)
        });
        if !still_breached {
            return Ok((0, 0));
        }
        let balance = self.balance(mandate.fund, mandate.settlement)?;
        let fund_position = self
            .account
            .position(mandate.fund, mandate.instrument, PositionSideV1::Net)?
            .lots;
        let authorized = balance
            .available
            .min(scope.capacity.saturating_sub(balance.locked))
            .min(mandate.available_fund_count);
        let available = i64::try_from(
            i128::from(authorized)
                .min(balance.settled_liquid_inventory())
                .max(0),
        )
        .map_err(|_| FinancialErrorV1::Overflow)?;
        let funded =
            if fund_position == 0 || fund_position.signum() == mandate.remaining_lots.signum() {
                requested
                    .min(mandate.maximum_fund_lots)
                    .min(available / mandate.coverage_per_lot)
            } else {
                0
            };
        let mut allotments = Vec::new();
        if funded > 0 {
            allotments.push((mandate.fund, funded));
        }
        let mut left = requested - funded;
        if mandate.candidates.iter().any(|row| row.maximum_lots > 0) {
            let valuation = self.account.full_valuation(&current.frame)?;
            let spec = self.spec(mandate.settlement)?;
            let mut eligible = Vec::new();
            for candidate in mandate.candidates.iter().filter(|row| row.maximum_lots > 0) {
                let actual = self.account.position(
                    candidate.account,
                    mandate.instrument,
                    PositionSideV1::Net,
                )?;
                let custody = self.balance(candidate.account, mandate.settlement)?;
                if actual.lots != candidate.signed_lots
                    || custody.available < 0
                    || custody.reserved != 0
                    || custody.locked != 0
                    || custody.principal != 0
                    || custody.interest != 0
                    || custody.receivable != 0
                    || custody.payable != 0
                    || valuation.positions.iter().any(|row| {
                        row.key.0 == candidate.account
                            && row.key.1 != mandate.instrument
                            && row.quantity != 0.0
                    })
                    || valuation.exposures.iter().any(|row| {
                        row.account == candidate.account
                            && row.currency != mandate.settlement
                            && (row.available != 0.0
                                || row.reserved != 0.0
                                || row.locked != 0.0
                                || row.principal != 0.0
                                || row.interest != 0.0
                                || row.receivable != 0.0
                                || row.payable != 0.0)
                    })
                {
                    return Ok((0, 0));
                }
                let Some(_validated_pnl) = valuation
                    .positions
                    .iter()
                    .find(|row| row.key == (candidate.account, mandate.instrument))
                    .and_then(|row| row.economic_value_native)
                else {
                    return Ok((0, 0));
                };
                let pnl = self
                    .account
                    .marked_pnl_counts((candidate.account, mandate.instrument), mandate.mark.value)?
                    .count(spec.rounding)?;
                let equity = add(custody.available, pnl)?;
                if pnl != candidate.pnl_count || equity != candidate.equity_count {
                    return Ok((0, 0));
                }
                // A supplied fact cannot exclude a candidate before native validation.
                if left > 0
                    && actual.lots.signum() == i64::from(close_side)
                    && pnl > 0
                    && equity > 0
                {
                    eligible.push(candidate);
                }
            }
            eligible.sort_unstable_by(|a, b| {
                (i128::from(b.pnl_count) * i128::from(a.equity_count))
                    .cmp(&(i128::from(a.pnl_count) * i128::from(b.equity_count)))
                    .then_with(|| a.account.cmp(&b.account))
            });
            for row in eligible {
                let lots = row.maximum_lots.min(left);
                allotments.push((row.account, lots));
                left -= lots;
                if left == 0 {
                    break;
                }
            }
        }
        if allotments.is_empty() {
            return Ok((0, 0));
        }
        let mut operations = Vec::new();
        if funded > 0 {
            let count = funded
                .checked_mul(mandate.coverage_per_lot)
                .ok_or(FinancialErrorV1::Overflow)?;
            operations.push(Self::operation(
                event,
                0,
                FinancialOperationKindV1::Lock {
                    account: mandate.fund,
                    amount: ResourceAmountV1 {
                        currency: mandate.settlement,
                        count,
                    },
                },
            )?);
        }
        for (owner, amount) in allotments {
            let delta = i64::from(close_side) * amount;
            for (account, lots) in [(mandate.account, delta), (owner, -delta)] {
                operations.push(Self::operation(
                    event,
                    operations.len() as u64,
                    FinancialOperationKindV1::PositionFill {
                        account,
                        instrument: mandate.instrument,
                        lots,
                        price: mandate.bankruptcy_price,
                    },
                )?);
            }
        }
        for operation in &mut operations {
            operation.causation_id = Some(event.event_id);
        }
        // An authorized bankruptcy execution can realize a settlement debit.
        // Retain its actual discrepancy without minting a covering balance.
        let preview = self.account.preview_batch(
            &operations,
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )?;
        self.commit_prepared_account_effects_v3(
            event.event_id,
            event.economic_at,
            event.available_at,
            Some(event.received_at),
            &operations,
            preview,
        )?;
        Ok((requested - left, funded))
    }
}
