//! Trading constraints from a detached, sealed predecessor owner.
use super::{CarryActionV1, CarryEventV1, CarrySessionV1};
use crate::account::{native_currency::*, products::*};
use crate::orders::execution_v1::{OrderActionV1, OrderCommandKindV1, OrderCommandV1, OrderInstrumentKindV1};
use quantbt_domain::ids::{AccountId, InstrumentId};
use std::collections::{BTreeMap, BTreeSet};

pub struct ImportedProductBoundaryV1 {
    profiles: BTreeMap<InstrumentId, ProductProfileV1>,
    closed: BTreeSet<(AccountId, InstrumentId)>,
    claims: BTreeMap<u64, ProductClaimV1>,
}

impl ImportedProductBoundaryV1 {
    pub fn new(profiles: Vec<ProductProfileV1>, closed: Vec<(AccountId, InstrumentId)>)
        -> FinancialResult<Self> {
        let mut roster = BTreeMap::new();
        for profile in profiles {
            if profile.kind != ProductKindV1::LinearFuture || roster.insert(profile.instrument, profile).is_some() {
                return Err(FinancialErrorV1::InvalidInput("imported product boundary profile"));
            }
        }
        let mut closed_owners = BTreeSet::new();
        for key in closed {
            if !roster.contains_key(&key.1) || !closed_owners.insert(key) {
                return Err(FinancialErrorV1::InvalidInput("imported product boundary closed owner"));
            }
        }
        Ok(Self { profiles: roster, closed: closed_owners, claims: BTreeMap::new() })
    }

    pub fn with_claims(mut self, rows: Vec<(u64, ProductClaimV1)>, opening_at: i64) -> FinancialResult<Self> {
        for (id, claim) in rows {
            if id >= super::CARRY_OPERATION_BASE / 16 || claim.remaining == 0
                || !self.closed.contains(&(claim.account, claim.instrument))
                || !self.profiles.get(&claim.instrument).is_some_and(|profile| {
                    profile.settlement == claim.currency && profile.earliest_payment == claim.earliest_payment
                        && profile.expires_at <= opening_at
                }) || self.claims.insert(id, claim).is_some()
            {
                return Err(FinancialErrorV1::InvalidInput("invalid imported product claim"));
            }
        }
        Ok(self)
    }

    pub fn activate_claims(&self, session: &mut CarrySessionV1) -> FinancialResult<()> {
        if self.claims.is_empty() { return Ok(()); }
        if !session.pristine_checkpoint_target() || !session.state.products.claims.is_empty() {
            return Err(FinancialErrorV1::InvalidInput("imported product claims require a pristine owner"));
        }
        let mut expected = BTreeMap::<BalanceKeyV1, (i128, i128)>::new();
        for transfer in session.account.opening.transfer_claims.values() {
            expected.entry((transfer.from, transfer.amount.currency)).or_default().0 += i128::from(transfer.amount.count);
        }
        for claim in self.claims.values() {
            session.account.validate_position(claim.account, claim.instrument)?;
            session.account.validate_key((claim.account, claim.currency))?;
            let instrument = &session.account.plan.instruments[claim.instrument.0 as usize];
            if instrument.product != FinancialProductV1::Linear || instrument.settlement != claim.currency
                || session.account.opening.positions.get(&(claim.account, claim.instrument)).is_some_and(|p| p.lots != 0)
            {
                return Err(FinancialErrorV1::InvalidInput("imported product claim position or currency"));
            }
            let entry = expected.entry((claim.account, claim.currency)).or_default();
            let remaining = i128::from(claim.remaining);
            entry.0 += remaining.max(0);
            entry.1 += (-remaining).max(0);
        }
        let observed: BTreeMap<_, _> = session.account.opening.balances.iter().filter_map(|(&key, balance)| {
            (balance.receivable != 0 || balance.payable != 0)
                .then_some((key, (i128::from(balance.receivable), i128::from(balance.payable))))
        }).collect();
        if expected != observed {
            return Err(FinancialErrorV1::InvalidInput("imported product claims do not reconcile to opening settlement buckets"));
        }
        let products = &mut session.state.products;
        for claim in self.claims.values() {
            products.managed.insert(claim.instrument);
            products.profiles.insert(claim.instrument, self.profiles[&claim.instrument].clone());
            products.closed.insert((claim.account, claim.instrument));
        }
        products.claims.clone_from(&self.claims);
        Ok(())
    }

    fn payment<'a>(&self, event: &'a CarryEventV1) -> FinancialResult<Option<(u64, i64)>> {
        use ProductActionV1 as A;
        match &event.action {
            CarryActionV1::Product(A::Payment { settlement, count }) if self.claims.contains_key(settlement) => {
                let claim = &self.claims[settlement];
                if *count <= 0 || event.available_at < claim.earliest_payment {
                    return Err(FinancialErrorV1::InvalidInput("invalid imported product settlement payment"));
                }
                Ok(Some((*settlement, *count)))
            }
            CarryActionV1::Product(A::Adjustment { settlement, .. } | A::ClaimRevisionV2 { settlement, .. })
                if self.claims.contains_key(settlement) => Err(FinancialErrorV1::UnsupportedCorrection),
            _ => Ok(None),
        }
    }

    pub(super) fn validate_restored_claims(&self, session: &CarrySessionV1) -> FinancialResult<()> {
        if self.claims.is_empty() { return Ok(()); }
        let mut expected = self.claims.clone();
        for (_, observed) in session.clock.dispatched_events_v2() {
            let Some(event) = session.economic.get(&observed.id.0) else { continue; };
            let Some((settlement, count)) = self.payment(event)? else { continue; };
            let claim = expected.get_mut(&settlement).expect("validated imported settlement");
            let amount = ResourceAmountV1 { currency: claim.currency, count };
            let kind = if claim.remaining > 0 {
                FinancialOperationKindV1::SettleReceivable { account: claim.account, amount }
            } else {
                FinancialOperationKindV1::SettlePayable { account: claim.account, amount }
            };
            let operation = CarrySessionV1::operation(event, 0, kind)?;
            if i128::from(count) > i128::from(claim.remaining).abs()
                || session.account.applied.get(&operation.operation_id) != Some(&operation)
            {
                return Err(FinancialErrorV1::InvalidInput("imported product checkpoint payment differs from native journal"));
            }
            if claim.remaining > 0 { claim.remaining -= count; } else { claim.remaining += count; }
        }
        for (id, claim) in &expected {
            let products = &session.state.products;
            if products.claims.get(id) != Some(claim) || !products.closed.contains(&(claim.account, claim.instrument))
                || products.profiles.get(&claim.instrument) != self.profiles.get(&claim.instrument)
                || !products.managed.contains(&claim.instrument)
            {
                return Err(FinancialErrorV1::InvalidInput("imported product checkpoint claim differs from sealed predecessor"));
            }
        }
        Ok(())
    }

    fn execution(&self, account: AccountId, instrument: InstrumentId, at: i64,
        definitions: &BTreeSet<InstrumentId>) -> FinancialResult<()> {
        let Some(profile) = self.profiles.get(&instrument) else { return Ok(()); };
        if at >= profile.last_trade || self.closed.contains(&(account, instrument)) {
            return Err(FinancialErrorV1::InvalidInput("execution after the imported native product trading boundary"));
        }
        if !definitions.contains(&instrument) {
            return Err(FinancialErrorV1::InvalidInput("imported execution requires its original native product definition"));
        }
        Ok(())
    }

    fn check_operation(&self, operation: &FinancialOperationV1, definitions: &BTreeSet<InstrumentId>) -> FinancialResult<()> {
        let fact = match &operation.kind {
            FinancialOperationKindV1::Correction { replacement, .. } => replacement.as_ref(),
            _ => operation,
        };
        if let FinancialOperationKindV1::PositionFill { account, instrument, lots, .. } = fact.kind
            && lots != 0 {
            self.execution(account, instrument, fact.economic_at, definitions)?;
        }
        Ok(())
    }

    fn check_command(&self, command: &OrderCommandV1, at: i64, symbols: &BTreeMap<u32, InstrumentId>,
        definitions: &BTreeSet<InstrumentId>) -> FinancialResult<()> {
        if let OrderCommandKindV1::Place(place) = &command.kind
            && let Some(&instrument) = symbols.get(&place.symbol) {
            self.execution(place.account, instrument, at, definitions)?;
        }
        Ok(())
    }

    fn roster<'a>(&self, events: impl Iterator<Item = &'a CarryEventV1>)
        -> FinancialResult<(BTreeMap<u32, InstrumentId>, BTreeSet<InstrumentId>)> {
        let mut symbols = BTreeMap::new();
        let mut definitions = BTreeSet::new();
        for event in events {
            match &event.action {
                CarryActionV1::Product(ProductActionV1::Define(profile)) => {
                    if let Some(original) = self.profiles.get(&profile.instrument)
                        && original != profile {
                        return Err(FinancialErrorV1::InvalidInput("imported native product lifecycle definition changed"));
                    }
                    definitions.insert(profile.instrument);
                }
                CarryActionV1::Order(OrderActionV1::Configure { instruments, .. }) => {
                    symbols.extend(instruments.iter().filter_map(|binding| match binding.kind {
                        OrderInstrumentKindV1::Position { instrument } => Some((binding.symbol, instrument)),
                        OrderInstrumentKindV1::Spot { .. } => None,
                    }));
                }
                _ => (),
            }
        }
        Ok((symbols, definitions))
    }

    pub fn validate_inputs<'a>(&self, financial: impl Iterator<Item = &'a FinancialOperationV1>,
        events: impl Iterator<Item = &'a CarryEventV1> + Clone) -> FinancialResult<()> {
        if self.profiles.is_empty() { return Ok(()); }
        let (symbols, definitions) = self.roster(events.clone())?;
        for operation in financial {
            if self.claims.contains_key(&operation.operation_id) {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            self.check_operation(operation, &definitions)?;
        }
        let mut payments = BTreeMap::new();
        let mut sums = BTreeMap::<u64, i128>::new();
        for event in events {
            if self.claims.contains_key(&event.event_id) {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            if let Some((settlement, count)) = self.payment(event)? {
                match payments.insert(event.event_id, event) {
                    Some(prior) if prior != event => return Err(FinancialErrorV1::DuplicateConflict),
                    Some(_) => (),
                    None => {
                        let total = sums.entry(settlement).or_default();
                        *total += i128::from(count);
                        if *total > i128::from(self.claims[&settlement].remaining).abs() {
                            return Err(FinancialErrorV1::InvalidInput("imported product settlement overpayment"));
                        }
                    }
                }
            }
            match &event.action {
                CarryActionV1::Order(OrderActionV1::ObservedReport { operation: Some(operation), .. }) => {
                    self.check_operation(operation, &definitions)?;
                }
                CarryActionV1::Order(OrderActionV1::Submit(command) | OrderActionV1::CommandArrival(command)) => {
                    self.check_command(command, event.available_at, &symbols, &definitions)?;
                }
                CarryActionV1::Product(ProductActionV1::Expiry { account, instrument, .. }
                    | ProductActionV1::ExpiryRetireOrdersV1 { account, instrument, .. })
                    if self.closed.contains(&(*account, *instrument)) => {
                    return Err(FinancialErrorV1::InvalidInput("imported native product is already closed"));
                }
                _ => (),
            }
        }
        Ok(())
    }

    pub fn validate_callback(&self, session: &CarrySessionV1, commands: &[OrderCommandV1]) -> FinancialResult<()> {
        if self.profiles.is_empty() || commands.is_empty() { return Ok(()); }
        let (symbols, definitions) = self.roster(session.economic.values())?;
        let Some(view) = session.pending_order_decision_v1()? else { return Ok(()); };
        for command in commands {
            self.check_command(command, view.received_at, &symbols, &definitions)?;
        }
        Ok(())
    }
}
