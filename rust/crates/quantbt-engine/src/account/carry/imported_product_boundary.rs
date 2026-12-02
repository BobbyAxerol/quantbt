//! Trading constraints from a detached, sealed predecessor owner.
use super::{
    CarryActionV1, CarryEventV1, CarrySessionV1, IMPORTED_CORRECTION_SETUP_ID,
    ImportedCorrectionHandoffV1,
};
use crate::account::{native_currency::*, products::*};
use crate::orders::execution_v1::{
    OrderActionV1, OrderCommandKindV1, OrderCommandV1, OrderInstrumentKindV1,
};
use crate::session::causal_clock::CausalClock;
use quantbt_domain::ids::{AccountId, InstrumentId, TimestampNs};
use std::collections::{BTreeMap, BTreeSet};

pub(super) const IMPORTED_DORMANT_PRODUCT_CLAIMS_ID: u64 = super::IMPORTED_PRODUCT_LIFECYCLE_ID + 1;

pub struct ImportedProductBoundaryV1 {
    profiles: BTreeMap<InstrumentId, ProductProfileV1>,
    closed: BTreeSet<(AccountId, InstrumentId)>,
    claims: BTreeMap<u64, ProductClaimV1>,
    dormant: BTreeMap<u64, ProductClaimV1>,
}

impl ImportedProductBoundaryV1 {
    pub fn new(
        profiles: Vec<ProductProfileV1>,
        closed: Vec<(AccountId, InstrumentId)>,
    ) -> FinancialResult<Self> {
        let mut roster = BTreeMap::new();
        for profile in profiles {
            if profile.kind != ProductKindV1::LinearFuture
                || roster.insert(profile.instrument, profile).is_some()
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "imported product boundary profile",
                ));
            }
        }
        let mut closed_owners = BTreeSet::new();
        for key in closed {
            if !roster.contains_key(&key.1) || !closed_owners.insert(key) {
                return Err(FinancialErrorV1::InvalidInput(
                    "imported product boundary closed owner",
                ));
            }
        }
        Ok(Self {
            profiles: roster,
            closed: closed_owners,
            claims: BTreeMap::new(),
            dormant: BTreeMap::new(),
        })
    }

    pub fn with_claims(
        self,
        rows: Vec<(u64, ProductClaimV1)>,
        opening_at: i64,
    ) -> FinancialResult<Self> {
        self.with_correction_claims(rows, opening_at, None)
    }

    pub fn with_correction_claims(
        mut self,
        rows: Vec<(u64, ProductClaimV1)>,
        opening_at: i64,
        completed_history: Option<&ImportedCorrectionHandoffV1>,
    ) -> FinancialResult<Self> {
        for (id, claim) in rows {
            if id >= super::CARRY_OPERATION_BASE / 16
                || claim.remaining == 0
                    && !completed_history
                        .is_some_and(|history| history.journal.recognizes_claim(id, &claim))
                || !self.closed.contains(&(claim.account, claim.instrument))
                || !self.profiles.get(&claim.instrument).is_some_and(|profile| {
                    profile.settlement == claim.currency
                        && profile.earliest_payment == claim.earliest_payment
                        && profile.expires_at <= opening_at
                })
                || self.claims.insert(id, claim).is_some()
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "invalid imported product claim",
                ));
            }
        }
        Ok(self)
    }

    pub fn with_dormant_claims(
        self,
        rows: Vec<(u64, ProductClaimV1)>,
        opening_at: i64,
        history: Option<&ImportedCorrectionHandoffV1>,
    ) -> FinancialResult<Self> {
        if rows.len() > 4096 || rows.iter().any(|(_, claim)| claim.remaining != 0) {
            return Err(FinancialErrorV1::InvalidInput(
                "invalid dormant product claim roster",
            ));
        }
        let dormant = rows.iter().cloned().collect();
        let mut boundary = self.with_correction_claims(rows, opening_at, history)?;
        boundary.dormant = dormant;
        Ok(boundary)
    }

    pub fn attach_dormant_claims(
        &self,
        carry: &mut super::CarryBundleV1,
        opening_at: i64,
    ) -> FinancialResult<()> {
        if !self.dormant.is_empty() {
            let id = IMPORTED_DORMANT_PRODUCT_CLAIMS_ID;
            if carry.events.iter().any(|row| row.event_id == id) {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            carry.events.push(CarryEventV1 {
                event_id: id,
                source_id: (1 << 63) | id,
                source_sequence: 0,
                economic_at: opening_at,
                available_at: opening_at,
                received_at: opening_at,
                microstep: 0,
                revision: 0,
                causes: Vec::new(),
                fees: Vec::new(),
                action: CarryActionV1::ImportDormantProductClaimsV1(self.dormant.clone()),
            });
        }
        Ok(())
    }

    pub fn activate_claims(&self, session: &mut CarrySessionV1) -> FinancialResult<()> {
        self.validate_clocked_inputs(
            session.financial.values(),
            session.economic.values(),
            &session.clock,
        )?;
        if self.claims.is_empty() {
            return Ok(());
        }
        if !session.pristine_checkpoint_target() || !session.state.products.claims.is_empty() {
            return Err(FinancialErrorV1::InvalidInput(
                "imported product claims require a pristine owner",
            ));
        }
        let mut expected = BTreeMap::<BalanceKeyV1, (i128, i128)>::new();
        for transfer in session.account.opening.transfer_claims.values() {
            expected
                .entry((transfer.from, transfer.amount.currency))
                .or_default()
                .0 += i128::from(transfer.amount.count);
        }
        for claim in self.claims.values() {
            session
                .account
                .validate_position(claim.account, claim.instrument)?;
            session
                .account
                .validate_key((claim.account, claim.currency))?;
            let instrument = &session.account.plan.instruments[claim.instrument.0 as usize];
            if instrument.product != FinancialProductV1::Linear
                || instrument.settlement != claim.currency
                || session
                    .account
                    .opening
                    .positions
                    .get(&(claim.account, claim.instrument))
                    .is_some_and(|p| p.lots != 0)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "imported product claim position or currency",
                ));
            }
            let remaining = i128::from(claim.remaining);
            if remaining != 0 {
                let entry = expected.entry((claim.account, claim.currency)).or_default();
                entry.0 += remaining.max(0);
                entry.1 += (-remaining).max(0);
            }
        }
        let observed: BTreeMap<_, _> = session
            .account
            .opening
            .balances
            .iter()
            .filter_map(|(&key, balance)| {
                (balance.receivable != 0 || balance.payable != 0).then_some((
                    key,
                    (i128::from(balance.receivable), i128::from(balance.payable)),
                ))
            })
            .collect();
        if expected != observed {
            return Err(FinancialErrorV1::InvalidInput(
                "imported product claims do not reconcile to opening settlement buckets",
            ));
        }
        let products = &mut session.state.products;
        for claim in self.claims.values() {
            products.managed.insert(claim.instrument);
            products
                .profiles
                .insert(claim.instrument, self.profiles[&claim.instrument].clone());
            products.closed.insert((claim.account, claim.instrument));
        }
        products.claims.extend(
            self.claims
                .iter()
                .filter(|(id, _)| !self.dormant.contains_key(id))
                .map(|(&id, claim)| (id, claim.clone())),
        );
        Ok(())
    }

    fn payment<'a>(&self, event: &'a CarryEventV1) -> FinancialResult<Option<(u64, i64)>> {
        use ProductActionV1 as A;
        match &event.action {
            CarryActionV1::Product(A::Payment { settlement, count })
                if self.claims.contains_key(settlement) =>
            {
                let claim = &self.claims[settlement];
                if *count <= 0 || event.available_at < claim.earliest_payment {
                    return Err(FinancialErrorV1::InvalidInput(
                        "invalid imported product settlement payment",
                    ));
                }
                Ok(Some((*settlement, *count)))
            }
            CarryActionV1::Product(
                A::Adjustment { settlement, .. } | A::ClaimRevisionV2 { settlement, .. },
            ) if self.claims.contains_key(settlement) => {
                Err(FinancialErrorV1::UnsupportedCorrection)
            }
            _ => Ok(None),
        }
    }

    pub(super) fn validate_restored_claims(&self, session: &CarrySessionV1) -> FinancialResult<()> {
        if session.dormant_product_claims() != (!self.dormant.is_empty()).then_some(&self.dormant) {
            return Err(FinancialErrorV1::InvalidInput(
                "dormant product claims differ from the sealed predecessor",
            ));
        }
        if self.claims.is_empty() {
            return Ok(());
        }
        let mut expected = self.claims.clone();
        let mut unopened: BTreeSet<_> = self.dormant.keys().copied().collect();
        let mut revisions = BTreeMap::<u64, Vec<&FinancialOperationV1>>::new();
        for operation in &session.account.history {
            if let FinancialOperationKindV1::ModeledSettlementRevisionV3 { settlement_id, .. } =
                operation.kind
                && expected.contains_key(&settlement_id)
            {
                let source = operation
                    .causation_id
                    .ok_or(FinancialErrorV1::UnsupportedCorrection)?;
                revisions.entry(source).or_default().push(operation);
            }
        }
        let mut dispatched: Vec<_> = session.clock.dispatched_events_v2().collect();
        dispatched.sort_unstable_by_key(|(ordinal, _)| *ordinal);
        for (_, observed) in dispatched {
            for source in session
                .economic
                .get(&observed.id.0)
                .into_iter()
                .flat_map(recorded_operations)
                .chain(session.financial.get(&observed.id.0))
            {
                if let Some(operations) = revisions.remove(&source.operation_id) {
                    for operation in operations {
                        Self::restore_claim_revision(session, source, operation, &mut expected)?;
                        if let FinancialOperationKindV1::ModeledSettlementRevisionV3 {
                            settlement_id,
                            ..
                        } = operation.kind
                        {
                            unopened.remove(&settlement_id);
                        }
                    }
                }
            }
            let Some(event) = session.economic.get(&observed.id.0) else {
                continue;
            };
            let Some((settlement, count)) = self.payment(event)? else {
                continue;
            };
            let claim = expected
                .get_mut(&settlement)
                .expect("validated imported settlement");
            let amount = ResourceAmountV1 {
                currency: claim.currency,
                count,
            };
            let kind = if claim.remaining > 0 {
                FinancialOperationKindV1::SettleReceivable {
                    account: claim.account,
                    amount,
                }
            } else {
                FinancialOperationKindV1::SettlePayable {
                    account: claim.account,
                    amount,
                }
            };
            let operation = CarrySessionV1::operation(event, 0, kind)?;
            if i128::from(count) > i128::from(claim.remaining).abs()
                || session.account.applied.get(&operation.operation_id) != Some(&operation)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "imported product checkpoint payment differs from native journal",
                ));
            }
            if claim.remaining > 0 {
                claim.remaining -= count;
            } else {
                claim.remaining += count;
            }
        }
        if !revisions.is_empty() {
            return Err(FinancialErrorV1::UnsupportedCorrection);
        }
        for (id, claim) in &expected {
            let products = &session.state.products;
            let active = (!unopened.contains(id)).then_some(claim);
            if products.claims.get(id) != active
                || !products.closed.contains(&(claim.account, claim.instrument))
                || products.profiles.get(&claim.instrument) != self.profiles.get(&claim.instrument)
                || !products.managed.contains(&claim.instrument)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "imported product checkpoint claim differs from sealed predecessor",
                ));
            }
        }
        Ok(())
    }

    fn restore_claim_revision(
        session: &CarrySessionV1,
        source: &FinancialOperationV1,
        operation: &FinancialOperationV1,
        claims: &mut BTreeMap<u64, ProductClaimV1>,
    ) -> FinancialResult<()> {
        use FinancialOperationKindV1 as Kind;
        let invalid = || {
            FinancialErrorV1::InvalidInput(
                "imported claim revision differs from the native journal",
            )
        };
        let Kind::ModeledSettlementRevisionV3 {
            account,
            instrument,
            currency,
            settlement_id,
            settlement_operation_id,
            previous_total,
            revised_total,
            previous_remaining,
            revised_remaining,
            ..
        } = operation.kind
        else {
            return Err(invalid());
        };
        let claim = claims.get_mut(&settlement_id).ok_or_else(invalid)?;
        let original = session
            .imported_correction()
            .and_then(|handoff| handoff.journal.operation(settlement_operation_id))
            .ok_or_else(invalid)?;
        if (claim.account, claim.instrument, claim.currency) != (account, instrument, currency)
            || (claim.amount, claim.remaining) != (previous_total, previous_remaining)
            || operation.revision != claim.revision.checked_add(1).ok_or_else(invalid)?
            || !matches!(source.kind, Kind::Correction { .. })
            || session.account.applied.get(&source.operation_id).is_none()
            || (operation.economic_at, operation.available_at)
                != (source.available_at, source.available_at)
            || !matches!(original.kind, Kind::PositionSettlement { account:a, instrument:i, payout, .. }
                if (a,i,payout.currency,original.correlation_id) == (account,instrument,currency,settlement_id))
            || (i128::from(revised_total) - i128::from(revised_remaining))
                != (i128::from(previous_total) - i128::from(previous_remaining))
        {
            return Err(invalid());
        }
        claim.amount = revised_total;
        claim.remaining = revised_remaining;
        claim.revision = operation.revision;
        Ok(())
    }

    fn execution(
        &self,
        account: AccountId,
        instrument: InstrumentId,
        at: i64,
        definitions: &BTreeSet<InstrumentId>,
    ) -> FinancialResult<()> {
        let Some(profile) = self.profiles.get(&instrument) else {
            return Ok(());
        };
        if at >= profile.last_trade || self.closed.contains(&(account, instrument)) {
            return Err(FinancialErrorV1::InvalidInput(
                "execution after the imported native product trading boundary",
            ));
        }
        if !definitions.contains(&instrument) {
            return Err(FinancialErrorV1::InvalidInput(
                "imported execution requires its original native product definition",
            ));
        }
        Ok(())
    }

    fn check_operation(
        &self,
        operation: &FinancialOperationV1,
        definitions: &BTreeSet<InstrumentId>,
    ) -> FinancialResult<()> {
        let (fact, correction) = match &operation.kind {
            FinancialOperationKindV1::Correction { replacement, .. } => {
                (replacement.as_ref(), true)
            }
            _ => (operation, false),
        };
        if let FinancialOperationKindV1::PositionFill {
            account,
            instrument,
            lots,
            ..
        } = fact.kind
            && (lots != 0 || correction && self.closed.contains(&(account, instrument)))
        {
            self.execution(account, instrument, fact.economic_at, definitions)?;
        }
        Ok(())
    }

    fn qualified_correction(
        &self,
        op: &FinancialOperationV1,
        handoff: &ImportedCorrectionHandoffV1,
        authorities: &BTreeMap<u64, (u64, i64)>,
    ) -> Option<PositionKeyV1> {
        use FinancialOperationKindV1 as Kind;
        let Kind::Correction {
            target,
            replacement,
        } = &op.kind
        else {
            return None;
        };
        let original = handoff.journal.operation(*target)?;
        let Kind::PositionFill {
            account,
            instrument,
            ..
        } = original.kind
        else {
            return None;
        };
        let profile = self.profiles.get(&instrument)?;
        // Availability of a signed revision is independent of the trading
        // deadline of the fill being revised. An ordinary late fill still
        // uses the closed-position and last-trade guards.
        (matches!(replacement.kind, Kind::PositionFill { account:a, instrument:i, .. }
            if (a, i) == (account, instrument))
            && replacement.economic_at == original.economic_at
            && original.economic_at < profile.last_trade
            && authorities
                .get(&op.operation_id)
                .is_some_and(|&(event, at)| {
                    op.causation_id == Some(event) && op.available_at == at
                }))
        .then_some((account, instrument))
    }

    fn check_command(
        &self,
        command: &OrderCommandV1,
        at: i64,
        symbols: &BTreeMap<u32, InstrumentId>,
        definitions: &BTreeSet<InstrumentId>,
    ) -> FinancialResult<()> {
        if let OrderCommandKindV1::Place(place) = &command.kind
            && let Some(&instrument) = symbols.get(&place.symbol)
        {
            self.execution(place.account, instrument, at, definitions)?;
        }
        Ok(())
    }

    fn roster<'a>(
        &self,
        events: impl Iterator<Item = &'a CarryEventV1>,
    ) -> FinancialResult<(BTreeMap<u32, InstrumentId>, BTreeSet<InstrumentId>)> {
        let mut symbols = BTreeMap::new();
        let mut definitions = BTreeSet::new();
        for event in events {
            match &event.action {
                CarryActionV1::ImportProductLifecycleV1(handoff) => {
                    if handoff.profiles() != &self.profiles {
                        return Err(FinancialErrorV1::InvalidInput(
                            "imported native product profile roster differs from its audit",
                        ));
                    }
                    definitions.extend(handoff.profiles().keys().copied());
                }
                CarryActionV1::Product(ProductActionV1::Define(profile)) => {
                    if let Some(original) = self.profiles.get(&profile.instrument)
                        && original != profile
                    {
                        return Err(FinancialErrorV1::InvalidInput(
                            "imported native product lifecycle definition changed",
                        ));
                    }
                    definitions.insert(profile.instrument);
                }
                CarryActionV1::Order(OrderActionV1::Configure { instruments, .. }) => {
                    symbols.extend(instruments.iter().filter_map(|binding| match binding.kind {
                        OrderInstrumentKindV1::Position { instrument } => {
                            Some((binding.symbol, instrument))
                        }
                        OrderInstrumentKindV1::Spot { .. } => None,
                    }));
                }
                _ => (),
            }
        }
        Ok((symbols, definitions))
    }

    pub fn validate_inputs<'a>(
        &self,
        financial: impl Iterator<Item = &'a FinancialOperationV1>,
        events: impl Iterator<Item = &'a CarryEventV1> + Clone,
    ) -> FinancialResult<()> {
        self.validate_inputs_by_dispatch(financial, events, None)
    }

    pub(super) fn validate_clocked_inputs<'a>(
        &self,
        financial: impl Iterator<Item = &'a FinancialOperationV1>,
        events: impl Iterator<Item = &'a CarryEventV1> + Clone,
        clock: &CausalClock,
    ) -> FinancialResult<()> {
        self.validate_inputs_by_dispatch(financial, events, Some(clock))
    }

    fn validate_inputs_by_dispatch<'a>(
        &self,
        financial: impl Iterator<Item = &'a FinancialOperationV1>,
        events: impl Iterator<Item = &'a CarryEventV1> + Clone,
        clock: Option<&CausalClock>,
    ) -> FinancialResult<()> {
        if self.profiles.is_empty() {
            return Ok(());
        }
        let (symbols, definitions) = self.roster(events.clone())?;
        let handoff = events.clone().find_map(|event| match &event.action {
            CarryActionV1::Order(OrderActionV1::ImportCorrectionHistoryV1(handoff))
                if event.event_id == IMPORTED_CORRECTION_SETUP_ID =>
            {
                Some(handoff.as_ref())
            }
            _ => None,
        });
        let mut authorities = BTreeMap::new();
        if handoff.is_some() {
            for event in events.clone() {
                if let CarryActionV1::Product(ProductActionV1::AuthorizeFillRestatementV3 {
                    correction_operation_id,
                }) = event.action
                    && authorities
                        .insert(
                            correction_operation_id,
                            (event.event_id, event.available_at),
                        )
                        .is_some()
                {
                    return Err(FinancialErrorV1::UnsupportedCorrection);
                }
            }
        }
        let mut revisions = BTreeMap::<PositionKeyV1, (i64, BTreeSet<u64>)>::new();
        let direct = financial.map(|operation| (operation.operation_id, operation));
        let recorded = events.clone().flat_map(|event| {
            recorded_operations(event)
                .into_iter()
                .map(move |operation| (event.event_id, operation))
        });
        for (event_id, operation) in direct.chain(recorded) {
            if self.claims.contains_key(&operation.operation_id) {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            if let Some(key) = handoff
                .and_then(|handoff| self.qualified_correction(operation, handoff, &authorities))
            {
                let at = operation.available_at;
                let first = revisions
                    .entry(key)
                    .or_insert_with(|| (at, BTreeSet::new()));
                if at < first.0 {
                    *first = (at, BTreeSet::new());
                }
                if at == first.0 {
                    first.1.insert(event_id);
                }
            } else {
                self.check_operation(operation, &definitions)?;
            }
        }
        let mut payments = BTreeMap::new();
        for event in events {
            if self.claims.contains_key(&event.event_id) {
                return Err(FinancialErrorV1::DuplicateConflict);
            }
            if let Some((settlement, count)) = self.payment(event)? {
                if let Some((prior, _, _)) =
                    payments.insert(event.event_id, (event, settlement, count))
                    && prior != event
                {
                    return Err(FinancialErrorV1::DuplicateConflict);
                }
            }
            match &event.action {
                CarryActionV1::Order(
                    OrderActionV1::Submit(command) | OrderActionV1::CommandArrival(command),
                ) => {
                    self.check_command(command, event.available_at, &symbols, &definitions)?;
                }
                CarryActionV1::Product(
                    ProductActionV1::Expiry {
                        account,
                        instrument,
                        ..
                    }
                    | ProductActionV1::ExpiryRetireOrdersV1 {
                        account,
                        instrument,
                        ..
                    },
                ) if self.closed.contains(&(*account, *instrument)) => {
                    return Err(FinancialErrorV1::InvalidInput(
                        "imported native product is already closed",
                    ));
                }
                _ => (),
            }
        }
        self.validate_payments(payments, &revisions, clock)
    }

    fn validate_payments(
        &self,
        payments: BTreeMap<u64, (&CarryEventV1, u64, i64)>,
        revisions: &BTreeMap<PositionKeyV1, (i64, BTreeSet<u64>)>,
        clock: Option<&CausalClock>,
    ) -> FinancialResult<()> {
        let same_time = payments
            .values()
            .filter_map(|(event, settlement, _)| {
                let claim = &self.claims[settlement];
                let (at, _) = revisions.get(&(claim.account, claim.instrument))?;
                (*at == event.available_at).then_some(*at)
            })
            .max();
        let ordinals = match clock.zip(same_time) {
            Some((clock, at)) => project_dispatch_ordinals(clock, TimestampNs(at))?,
            None => BTreeMap::new(),
        };
        let mut sums = BTreeMap::<u64, i128>::new();
        for (event, settlement, count) in payments.into_values() {
            let claim = &self.claims[&settlement];
            if revisions
                .get(&(claim.account, claim.instrument))
                .is_some_and(|(at, sources)| {
                    *at < event.available_at
                        || *at == event.available_at
                            && ordinals.get(&event.event_id).is_some_and(|payment| {
                                sources.iter().any(|source| {
                                    ordinals
                                        .get(source)
                                        .is_some_and(|revision| revision < payment)
                                })
                            })
                })
            {
                // The signed revised amount is enforced by the native payment transaction.
                continue;
            }
            let total = sums.entry(settlement).or_default();
            *total += i128::from(count);
            if *total > i128::from(claim.remaining).abs() {
                return Err(FinancialErrorV1::InvalidInput(
                    "imported product settlement overpayment",
                ));
            }
        }
        Ok(())
    }

    pub fn validate_callback(
        &self,
        session: &CarrySessionV1,
        commands: &[OrderCommandV1],
    ) -> FinancialResult<()> {
        if self.profiles.is_empty() || commands.is_empty() {
            return Ok(());
        }
        let (symbols, definitions) = self.roster(session.economic.values())?;
        let Some(view) = session.pending_order_decision_v1()? else {
            return Ok(());
        };
        for command in commands {
            self.check_command(command, view.received_at, &symbols, &definitions)?;
        }
        Ok(())
    }
}

impl CarrySessionV1 {
    pub(crate) fn dormant_product_claims(&self) -> Option<&BTreeMap<u64, ProductClaimV1>> {
        match &self
            .economic
            .get(&IMPORTED_DORMANT_PRODUCT_CLAIMS_ID)?
            .action
        {
            CarryActionV1::ImportDormantProductClaimsV1(rows) => Some(rows),
            _ => None,
        }
    }
}

fn project_dispatch_ordinals(
    clock: &CausalClock,
    through: TimestampNs,
) -> FinancialResult<BTreeMap<u64, usize>> {
    let invalid = |_| FinancialErrorV1::InvalidInput("imported product settlement causal ordering");
    // Dispatch metadata on a copy. The live clock and native ledger have not run the inputs.
    let mut projected = clock.clone();
    projected
        .seal_through(
            projected
                .input_watermark_v2()
                .map_or(through, |at| at.max(through)),
        )
        .map_err(invalid)?;
    while let Some(event) = projected.pop_next().map_err(invalid)? {
        if event.at.ts > through {
            break;
        }
    }
    Ok(projected
        .dispatched_events_v2()
        .filter(|(_, event)| event.at.ts <= through)
        .map(|(ordinal, event)| (event.id.0, ordinal))
        .collect())
}

fn recorded_operations(event: &CarryEventV1) -> Vec<&FinancialOperationV1> {
    match &event.action {
        CarryActionV1::Order(OrderActionV1::ObservedReport {
            operation: Some(operation),
            ..
        }) => vec![operation],
        CarryActionV1::Order(OrderActionV1::ObservedCorrectionGroup(group)) => group
            .members
            .iter()
            .map(|member| &member.operation)
            .collect(),
        CarryActionV1::Order(OrderActionV1::ObservedCorrectionBatch(legs)) => legs
            .iter()
            .flat_map(|leg| &leg.members)
            .map(|member| &member.operation)
            .collect(),
        _ => Vec::new(),
    }
}
