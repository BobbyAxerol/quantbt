//! Trading constraints from a detached, sealed predecessor owner.
use super::{CarryActionV1, CarryEventV1, CarrySessionV1};
use crate::account::{native_currency::*, products::*};
use crate::orders::execution_v1::{OrderActionV1, OrderCommandKindV1, OrderCommandV1, OrderInstrumentKindV1};
use quantbt_domain::ids::{AccountId, InstrumentId};
use std::collections::{BTreeMap, BTreeSet};

pub struct ImportedProductBoundaryV1 {
    profiles: BTreeMap<InstrumentId, ProductProfileV1>,
    closed: BTreeSet<(AccountId, InstrumentId)>,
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
        Ok(Self { profiles: roster, closed: closed_owners })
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
            self.check_operation(operation, &definitions)?;
        }
        for event in events {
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
