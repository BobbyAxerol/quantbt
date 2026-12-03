//! Hold modeled responses that could reveal a bar or its financial effects
//! before the corresponding market and execution feedback is public.
use crate::{
    account::{carry::*, native_currency::*},
    orders::{execution_v1::*, liquidity_v1::*},
    session::causal_clock::{ActorV1, ClockEventV1, ClockPhaseV1, EventIdV1},
};
use quantbt_domain::ids::AccountId;
use std::collections::{BTreeMap, BTreeSet};

type ReceiptTime = i64;

#[derive(Clone, Default)]
pub(in crate::account::carry) struct BarPublication {
    accounts: BTreeMap<AccountId, ReceiptTime>,
    markets: BTreeMap<u32, MarketPublication>,
}

#[derive(Clone)]
struct MarketPublication {
    until: ReceiptTime,
    accounts: BTreeMap<AccountId, ReceiptTime>,
}

impl BarPublication {
    fn hold_account(&mut self, account: AccountId, until: ReceiptTime) {
        let cutoff = self.accounts.entry(account).or_insert(until);
        *cutoff = (*cutoff).max(until);
    }

    pub(super) fn hold_bar(
        &mut self,
        at: i64,
        until: ReceiptTime,
        symbol: u32,
        accounts: &[AccountId],
    ) {
        self.accounts.retain(|_, cutoff| *cutoff >= at);
        self.markets.retain(|_, market| market.until >= at);
        let market = self
            .markets
            .entry(symbol)
            .or_insert_with(|| MarketPublication {
                until,
                accounts: BTreeMap::new(),
            });
        market.until = market.until.max(until);
        market.accounts.retain(|_, cutoff| *cutoff >= at);
        for &account in accounts {
            let cutoff = market.accounts.entry(account).or_insert(until);
            *cutoff = (*cutoff).max(until);
        }
        for &account in accounts {
            self.hold_account(account, until);
        }
    }

    fn exposed_accounts(&self, symbol: u32, at: i64) -> impl Iterator<Item = AccountId> + '_ {
        self.markets
            .get(&symbol)
            .into_iter()
            .flat_map(|market| market.accounts.iter())
            .filter_map(move |(&account, &cutoff)| (cutoff >= at).then_some(account))
    }
}

impl CarrySessionV1 {
    pub(super) fn modeled_delayed_bar(&self, source: &CarryEventV1) -> bool {
        self.mode == FinancialAdmissionV1::ModelProposal
            && source.received_at > source.available_at
            && matches!(
                &source.action,
                CarryActionV1::Order(OrderActionV1::Liquidity(LiquidityBookEventV1 {
                    kind: LiquidityEventKindV1::Bar { .. }
                        | LiquidityEventKindV1::ModeledBarPathV1 { .. },
                    ..
                }))
            )
    }

    pub(super) fn nominal_model_receipt(&self, event: &CarryEventV1) -> FinancialResult<i64> {
        if matches!(
            event.action,
            CarryActionV1::Order(OrderActionV1::BusinessResponse { .. })
        ) {
            // The declared response supplies its own receipt clock. Its
            // modeled report can still depend on an unpublished local fill.
            return Ok(event.received_at);
        }
        let state = self
            .order_execution
            .as_ref()
            .ok_or(FinancialErrorV1::InvalidInput("orders not configured"))?;
        let bar_receipt = event
            .available_at
            .checked_add(state.profile.feedback_latency_ns)
            .ok_or(FinancialErrorV1::Overflow)?
            .max(event.received_at);
        Ok(self
            .funding_publication_at(event)
            .map_or(bar_receipt, |receipt| receipt.max(bar_receipt)))
    }

    pub(super) fn bar_exposed_accounts(&self, symbol: u32, close: i64) -> Vec<AccountId> {
        let state = self.order_execution.as_ref().expect("orders");
        let mut accounts: BTreeSet<_> = self
            .bar_publication
            .exposed_accounts(symbol, close)
            .collect();
        for handle in state.indexes.active_priority_iter() {
            let Some(order) = state.orders.get(handle) else {
                continue;
            };
            if order.place.symbol == symbol
                && state
                    .liquidity_arrived_at
                    .get(&order.place.order_id)
                    .is_some_and(|at| *at < close)
            {
                accounts.insert(order.place.account);
            }
        }
        let mut scope = self.bar_resource_scope(&accounts);
        scope.sort_unstable();
        scope
    }

    // Legacy joint completion evaluates pending orders across accounts. The
    // committed risk path restricts completion to the account or its pool.
    fn bar_resource_scope(&self, accounts: &BTreeSet<AccountId>) -> Vec<AccountId> {
        let state = self.order_execution.as_ref().expect("orders");
        let Some(risk) = state.risk.as_deref().filter(|_| !accounts.is_empty()) else {
            return accounts.iter().copied().collect();
        };
        if !self.uses_committed_gross_order_risk() {
            return self.account.plan.accounts.to_vec();
        }
        let pools: BTreeSet<_> = accounts
            .iter()
            .filter_map(|account| super::risk::pool_id(risk, *account))
            .collect();
        self.account
            .plan
            .accounts
            .iter()
            .copied()
            .filter(|account| {
                accounts.contains(account)
                    || super::risk::pool_id(risk, *account).is_some_and(|id| pools.contains(&id))
            })
            .collect()
    }

    pub(super) fn bar_response_receipt(
        &self,
        cause: &CarryEventV1,
        order: Option<&NativeOrderV1>,
        nominal: ReceiptTime,
    ) -> ReceiptTime {
        let Some(place) = response_place(cause, order) else {
            return nominal;
        };
        let account_cutoff = self.bar_publication.accounts.get(&place.account);
        let market_cutoff = place
            .post_only
            .then(|| self.bar_publication.markets.get(&place.symbol))
            .flatten()
            .map(|market| &market.until);
        [account_cutoff, market_cutoff]
            .into_iter()
            .flatten()
            .fold(nominal, |received, cutoff| received.max(*cutoff))
    }

    // Rebuild the applicable hold at a dispatched effect. A later client
    // receipt may have outlived the live cache by the time we restore.
    pub(super) fn bar_failure_receipt(
        &self,
        place: &OrderPlaceV1,
        effect: i64,
        failure_dispatch: usize,
        nominal: i64,
    ) -> FinancialResult<i64> {
        let prior_dispatch = |id| {
            self.clock
                .registered_dispatch_v1(id)
                .is_some_and(|(_, serial)| serial.is_some_and(|serial| serial < failure_dispatch))
        };
        let mut publication = nominal;
        for event in self.economic.values() {
            let (source_id, exposed) = match &event.action {
                CarryActionV1::Order(
                    OrderActionV1::BarLiquidityFeedback {
                        source_event_id,
                        exposed_accounts,
                    }
                    | OrderActionV1::BarLiquidityFeedbackV2 {
                        source_event_id,
                        exposed_accounts,
                    },
                ) => (*source_event_id, exposed_accounts),
                _ => continue,
            };
            let Some(source) = self
                .economic
                .get(&source_id)
                .filter(|_| prior_dispatch(source_id))
            else {
                continue;
            };
            let CarryActionV1::Order(OrderActionV1::Liquidity(row)) = &source.action else {
                continue;
            };
            if self.modeled_delayed_bar(source)
                && source.available_at <= effect
                && (exposed.contains(&place.account)
                    || (place.post_only && place.symbol == row.symbol))
            {
                publication = publication.max(self.nominal_model_receipt(source)?);
            }
        }
        if let Some(order) = &self.order_execution {
            for pending in order
                .reports
                .values()
                .filter(|pending| prior_dispatch(pending.cause))
            {
                if let Some((account, until)) =
                    self.delayed_bar_response_scope(pending.cause, &pending.report)?
                    && until > publication
                    && self
                        .bar_resource_scope(&BTreeSet::from([account]))
                        .contains(&place.account)
                {
                    publication = until;
                }
            }
        }
        Ok(publication)
    }

    // A market-dependent admission can change a previously independent
    // account's reservations. Later orders on that account inherit this hold.
    // The committed report and its physical cause are the durable witness.
    pub(super) fn retain_bar_response_scope(
        &mut self,
        cause: u64,
        report: &OrderReportV1,
    ) -> FinancialResult<()> {
        if self.bar_publication.markets.is_empty() {
            return Ok(());
        }
        if let Some((account, until)) = self.delayed_bar_response_scope(cause, report)? {
            let scope = self.bar_resource_scope(&BTreeSet::from([account]));
            for owner in scope {
                self.bar_publication.hold_account(owner, until);
            }
        }
        Ok(())
    }

    fn delayed_bar_response_scope(
        &self,
        cause: u64,
        report: &OrderReportV1,
    ) -> FinancialResult<Option<(AccountId, ReceiptTime)>> {
        let Some(event) = self.economic.get(&cause) else {
            return Ok(None);
        };
        if !matches!(
            event.action,
            CarryActionV1::Order(
                OrderActionV1::CommandArrival(_) | OrderActionV1::BusinessResponse { .. }
            )
        ) || report.received_at <= self.nominal_model_receipt(event)?
        {
            return Ok(None);
        }
        let account = report
            .account
            .or_else(|| response_place(event, None).map(|place| place.account));
        Ok(account
            .filter(|owner| self.account.plan.accounts.contains(owner))
            .map(|owner| (owner, report.received_at)))
    }

    pub(in crate::account::carry) fn checkpoint_bar_publication(
        &self,
    ) -> FinancialResult<(BarPublication, bool)> {
        let mut publication = BarPublication::default();
        let Some(state) = &self.order_execution else {
            return Ok((publication, false));
        };
        if self.mode != FinancialAdmissionV1::ModelProposal
            || state
                .liquidity
                .as_ref()
                .is_none_or(|book| !book.spec().fidelity.is_bar_model())
        {
            return Ok((publication, false));
        }
        let frontier = self
            .clock
            .frontier()
            .map_or(i64::MIN, |instant| instant.ts.0);
        let mut witnessed = BTreeSet::new();
        let mut legacy_declared_effects = None;
        let mut has_legacy_witness = false;
        for event in self.economic.values() {
            let (source_event_id, exposed_accounts, supports_declared_responses) =
                match &event.action {
                    CarryActionV1::Order(OrderActionV1::BarLiquidityFeedback {
                        source_event_id,
                        exposed_accounts,
                    }) => (source_event_id, exposed_accounts, false),
                    CarryActionV1::Order(OrderActionV1::BarLiquidityFeedbackV2 {
                        source_event_id,
                        exposed_accounts,
                    }) => (source_event_id, exposed_accounts, true),
                    _ => continue,
                };
            let Some(source) = self.economic.get(source_event_id) else {
                return invalid_witness();
            };
            let CarryActionV1::Order(OrderActionV1::Liquidity(row)) = &source.action else {
                return invalid_witness();
            };
            if !self.modeled_delayed_bar(source)
                || event.causes.as_slice() != [*source_event_id]
                || event.source_id != ((1 << 63) | event.event_id)
                || (event.economic_at, event.available_at, event.received_at)
                    != (source.economic_at, source.available_at, source.received_at)
                || !self
                    .clock
                    .registered_dispatch_v1(*source_event_id)
                    .is_some_and(|(_, order)| order.is_some())
                || !self
                    .clock
                    .registered_dispatch_v1(event.event_id)
                    .is_some_and(|(node, _)| {
                        publication_clock_matches(node, event, *source_event_id)
                    })
                || exposed_accounts.windows(2).any(|pair| pair[0] >= pair[1])
                || exposed_accounts
                    .iter()
                    .any(|id| !self.account.plan.accounts.contains(id))
                || !witnessed.insert(*source_event_id)
            {
                return invalid_witness();
            }
            let until = self.nominal_model_receipt(source)?;
            has_legacy_witness |= !supports_declared_responses;
            if !supports_declared_responses && state.business_plan.is_some() {
                let effects: &BTreeSet<i64> = legacy_declared_effects.get_or_insert_with(|| {
                    self.economic
                        .values()
                        .filter(|row| {
                            matches!(
                                row.action,
                                CarryActionV1::Order(OrderActionV1::BusinessResponse { .. })
                            ) && self
                                .clock
                                .registered_dispatch_v1(row.event_id)
                                .is_some_and(|(_, dispatch)| dispatch.is_some())
                        })
                        .map(|row| row.available_at)
                        .collect()
                });
                if effects.range(source.available_at..until).next().is_some() {
                    // A historical dispatch could have left an early reply
                    // pending or already consumed by the actor.
                    return Err(FinancialErrorV1::InvalidInput(
                        "checkpoint lacks declared modeled response publication provenance",
                    ));
                }
            }
            if until >= frontier {
                publication.hold_bar(frontier, until, row.symbol, exposed_accounts);
            }
        }
        if self.economic.values().any(|source| {
            self.modeled_delayed_bar(source)
                && self
                    .clock
                    .registered_dispatch_v1(source.event_id)
                    .is_some_and(|(_, order)| order.is_some())
                && !witnessed.contains(&source.event_id)
        }) {
            // Historical continuations may contain an early reply already
            // delivered to a strategy. Rescheduling it cannot repair that prefix.
            return Err(FinancialErrorV1::InvalidInput(
                "checkpoint lacks delayed modeled bar publication provenance",
            ));
        }
        if !publication.markets.is_empty() {
            for pending in state
                .reports
                .values()
                .filter(|row| row.report.received_at >= frontier)
            {
                if let Some((account, until)) =
                    self.delayed_bar_response_scope(pending.cause, &pending.report)?
                {
                    for owner in self.bar_resource_scope(&BTreeSet::from([account])) {
                        publication.hold_account(owner, until);
                    }
                }
            }
        }
        Ok((publication, has_legacy_witness))
    }

    pub(in crate::account::carry) fn restore_bar_publication(&mut self) -> FinancialResult<()> {
        let (publication, has_legacy_witness) = self.checkpoint_bar_publication()?;
        self.bar_publication = publication;
        if !has_legacy_witness {
            return Ok(());
        }
        // Validation has excluded old private windows with a processed declared
        // response. This restored owner will apply the current publication rule
        // to every future dispatch, so it can certify that rule at the next
        // checkpoint while preserving the generated event's identity and clocks.
        for event in self.economic.values_mut() {
            if let CarryActionV1::Order(OrderActionV1::BarLiquidityFeedback {
                source_event_id,
                exposed_accounts,
            }) = &mut event.action
            {
                event.action = CarryActionV1::Order(OrderActionV1::BarLiquidityFeedbackV2 {
                    source_event_id: *source_event_id,
                    exposed_accounts: std::mem::take(exposed_accounts),
                });
            }
        }
        Ok(())
    }
}

fn response_place<'a>(
    cause: &'a CarryEventV1,
    order: Option<&'a NativeOrderV1>,
) -> Option<&'a OrderPlaceV1> {
    // A duplicate place can claim a different account from the existing
    // order whose quantities are returned in the rejection.
    if let Some(order) = order {
        return Some(&order.place);
    }
    match &cause.action {
        CarryActionV1::Order(OrderActionV1::CommandArrival(OrderCommandV1 {
            kind: OrderCommandKindV1::Place(place),
            ..
        })) => Some(place),
        _ => None,
    }
}

fn invalid_witness<T>() -> FinancialResult<T> {
    Err(FinancialErrorV1::InvalidInput(
        "invalid delayed modeled bar publication witness",
    ))
}

fn publication_clock_matches(node: &ClockEventV1, event: &CarryEventV1, source: u64) -> bool {
    node.actor == ActorV1::Client
        && node.phase == ClockPhaseV1::Feedback
        && node.source.0 == event.source_id
        && node.source_sequence == event.source_sequence
        && node.times == super::metadata::event_times(event)
        && node.at.ts.0 == event.received_at
        && node.at.microstep == event.microstep
        && node.causes.as_slice() == [EventIdV1(source)]
}

#[test]
fn overlapping_bar_receipts_expire_each_market_account_separately() {
    let mut warm = BarPublication::default();
    let first = AccountId(0);
    let second = AccountId(1);
    warm.hold_bar(10, 50, 7, &[first]);
    warm.hold_bar(20, 30, 7, &[first, second]);
    assert_eq!(
        warm.exposed_accounts(7, 29).collect::<Vec<_>>(),
        [first, second]
    );
    let mut cold = BarPublication::default();
    cold.hold_bar(35, 50, 7, &[first]);
    assert_eq!(warm.exposed_accounts(7, 35).collect::<Vec<_>>(), [first]);
    assert!(
        warm.exposed_accounts(7, 35)
            .eq(cold.exposed_accounts(7, 35))
    );
}
