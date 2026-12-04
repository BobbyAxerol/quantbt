//! Carry live product definitions, fixing vintage and scheduled settlement across owners.
use super::*;
use crate::account::{native_currency::*, products::*};
use crate::checkpoint_codec;
use quantbt_domain::ids::{AccountId, InstrumentId};
use std::collections::{BTreeMap, BTreeSet};

pub const IMPORTED_PRODUCT_LIFECYCLE_ID: u64 = IMPORTED_FUNDING_SETUP_ID + 1;
const MAX_BYTES: usize = 2 * 1024 * 1024;
const MAX_ROWS: usize = 4096;

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ImportedProductLifecycleV1 {
    observed_at: i64,
    product: ProductStateV1,
    positions: BTreeMap<PositionKeyV1, FinancialPositionV1>,
    completed: BTreeMap<u64, (u64, u64)>,
    pending: Vec<CarryEventV1>,
    owners: BTreeMap<u64, BTreeSet<AccountId>>,
}

fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("product lifecycle differs from the sealed predecessor")
}

fn lifecycle(action: &CarryActionV1) -> Option<&ProductActionV1> {
    match action {
        CarryActionV1::Product(
            action @ (ProductActionV1::Define(_)
            | ProductActionV1::Fixing { .. }
            | ProductActionV1::Expiry { .. }
            | ProductActionV1::ExpiryRetireOrdersV1 { .. }
            | ProductActionV1::Payment { .. }),
        ) => Some(action),
        _ => None,
    }
}

fn expiry(action: &ProductActionV1) -> Option<PositionKeyV1> {
    match action {
        ProductActionV1::Expiry {
            account,
            instrument,
            ..
        }
        | ProductActionV1::ExpiryRetireOrdersV1 {
            account,
            instrument,
            ..
        } => Some((*account, *instrument)),
        _ => None,
    }
}

impl ImportedProductLifecycleV1 {
    pub fn encode(&self) -> Option<Vec<u8>> {
        let bytes = checkpoint_codec::encode(self).ok()?;
        (bytes.len() <= MAX_BYTES).then_some(bytes)
    }

    pub fn decode(bytes: &[u8]) -> FinancialResult<Self> {
        if bytes.len() > MAX_BYTES {
            return Err(FinancialErrorV1::Capacity);
        }
        let value: Self = checkpoint_codec::decode(bytes).map_err(|_| invalid())?;
        if !value.valid() {
            return Err(invalid());
        }
        Ok(value)
    }

    pub fn profiles(&self) -> &BTreeMap<InstrumentId, ProductProfileV1> {
        &self.product.profiles
    }

    /// The account still owns matured positions with an official final fixing.
    pub fn has_unbooked_expiry(&self) -> bool {
        let mut due = self
            .positions
            .keys()
            .filter_map(|&(_, instrument)| {
                let profile = self.product.profiles.get(&instrument)?;
                (profile.expires_at <= self.observed_at).then_some(profile)
            })
            .peekable();
        due.peek().is_some()
            && due.all(|profile| {
                self.product.fixings.values().any(|fixing| {
                    fixing.instrument == profile.instrument
                        && fixing.final_fixing
                        && fixing.economic_at == profile.fixing_end
                        && fixing.available_at <= self.observed_at
                })
            })
    }

    pub fn scheduled_owners(&self) -> Vec<(u64, Vec<u32>)> {
        self.owners
            .iter()
            .map(|(&id, owners)| (id, owners.iter().map(|id| id.0).collect()))
            .collect()
    }

    fn rows(&self) -> usize {
        let state = &self.product;
        state.managed.len()
            + state.profiles.len()
            + state.fixings.len()
            + state.closed.len()
            + state.trade_basis.len()
            + state.position_changed_at.len()
            + self.positions.len()
            + self.completed.len()
            + self.pending.len()
            + self.owners.values().map(BTreeSet::len).sum::<usize>()
    }

    fn valid(&self) -> bool {
        let product = &self.product;
        let mut ids: BTreeSet<_> = self.completed.keys().copied().collect();
        let mut slots: BTreeSet<_> = self.completed.values().copied().collect();
        self.rows() <= MAX_ROWS
            && (!self.positions.is_empty() || !self.pending.is_empty())
            && ids.len() == slots.len()
            && product.claims.is_empty()
            && product.halted.is_empty()
            && product.risk.is_none()
            && product.risk_event.is_none()
            && product
                .profiles
                .iter()
                .all(|(id, p)| *id == p.instrument && p.kind == ProductKindV1::LinearFuture)
            && product.fixings.iter().all(|(id, row)| {
                ids.contains(id)
                    && row.available_at <= self.observed_at
                    && product.profiles.contains_key(&row.instrument)
            })
            && product
                .closed
                .iter()
                .all(|(_, instrument)| product.profiles.contains_key(instrument))
            && product.trade_basis.values().all(|p| p.is_finite())
            && product
                .position_changed_at
                .values()
                .all(|at| *at <= self.observed_at)
            && self.positions.iter().all(|(key, row)| {
                row.lots != 0
                    && product.profiles.contains_key(&key.1)
                    && !product.closed.contains(key)
                    && product.trade_basis.contains_key(key)
            })
            && self.pending.len() == self.owners.len()
            && self.pending.iter().all(|row| {
                lifecycle(&row.action).is_some()
                    && row.event_id < 1 << 56
                    && (1..1 << 63).contains(&row.source_id)
                    && row.economic_at <= row.available_at
                    && row.available_at <= row.received_at
                    && self.observed_at < row.available_at
                    && ids.insert(row.event_id)
                    && slots.insert((row.source_id, row.source_sequence))
                    && self.owners.get(&row.event_id).is_some_and(|owners| {
                        !owners.is_empty()
                            && lifecycle(&row.action)
                                .and_then(expiry)
                                .is_none_or(|(account, _)| {
                                    owners.len() == 1 && owners.contains(&account)
                                })
                    })
            })
    }

    pub fn attach(&self, carry: &mut CarryBundleV1, opening_at: i64) -> FinancialResult<()> {
        if opening_at != self.observed_at {
            return Err(invalid());
        }
        let completed = self.completed.keys().copied();
        let ids: BTreeSet<_> = completed
            .chain(self.pending.iter().map(|row| row.event_id))
            .collect();
        let slots: BTreeSet<_> = self
            .completed
            .values()
            .copied()
            .chain(
                self.pending
                    .iter()
                    .map(|row| (row.source_id, row.source_sequence)),
            )
            .collect();
        let expiries: BTreeSet<_> = self
            .pending
            .iter()
            .filter_map(|row| lifecycle(&row.action).and_then(expiry))
            .collect();
        for row in &mut carry.events {
            if let Some(action) = lifecycle(&row.action) {
                if ids.contains(&row.event_id)
                    || slots.contains(&(row.source_id, row.source_sequence))
                    || expiry(action).is_some_and(|key| expiries.contains(&key))
                {
                    return Err(FinancialErrorV1::InvalidInput(
                        "product input is already owned by the predecessor",
                    ));
                }
                self.rebind(row);
            }
        }
        carry.events.push(CarryEventV1 {
            event_id: IMPORTED_PRODUCT_LIFECYCLE_ID,
            source_id: (1 << 63) | IMPORTED_PRODUCT_LIFECYCLE_ID,
            source_sequence: 0,
            economic_at: opening_at,
            available_at: opening_at,
            received_at: opening_at,
            microstep: 0,
            revision: 0,
            causes: Vec::new(),
            fees: Vec::new(),
            action: CarryActionV1::ImportProductLifecycleV1(Box::new(self.clone())),
        });
        carry
            .events
            .extend(self.pending.iter().cloned().map(|mut row| {
                self.rebind(&mut row);
                row
            }));
        Ok(())
    }

    fn rebind(&self, row: &mut CarryEventV1) {
        row.causes
            .retain(|cause| !self.completed.contains_key(cause));
        if !row.causes.contains(&IMPORTED_PRODUCT_LIFECYCLE_ID) {
            row.causes.push(IMPORTED_PRODUCT_LIFECYCLE_ID);
        }
    }

    pub(super) fn install(
        &self,
        session: &CarrySessionV1,
        state: &mut CarryStateV1,
        row: &CarryEventV1,
    ) -> FinancialResult<()> {
        let source = &self.product;
        let book = &mut state.products;
        let positions: BTreeMap<_, _> = session
            .account
            .opening
            .positions
            .iter()
            .filter(|(key, position)| position.lots != 0 && source.profiles.contains_key(&key.1))
            .map(|(&key, &position)| (key, position))
            .collect();
        if row.event_id != IMPORTED_PRODUCT_LIFECYCLE_ID
            || row.available_at != self.observed_at
            || !row.fees.is_empty()
            || positions != self.positions
            || self
                .owners
                .values()
                .flatten()
                .any(|id| !session.account.plan.accounts.contains(id))
            || book
                .profiles
                .iter()
                .any(|(id, p)| source.profiles.get(id).is_some_and(|old| old != p))
            || self.product.profiles.values().any(|p| {
                session
                    .account
                    .plan
                    .instruments
                    .get(p.instrument.0 as usize)
                    .is_none_or(|instrument| {
                        instrument.product != FinancialProductV1::Linear
                            || instrument.settlement != p.settlement
                    })
            })
        {
            return Err(invalid());
        }
        book.managed.extend(source.managed.iter().copied());
        book.profiles.extend(source.profiles.clone());
        book.fixings.extend(source.fixings.clone());
        book.closed.extend(source.closed.iter().copied());
        book.trade_basis.extend(source.trade_basis.clone());
        book.position_changed_at
            .extend(source.position_changed_at.clone());
        Ok(())
    }
}

impl CarrySessionV1 {
    pub(super) fn capture_product_lifecycle(
        &self,
        observed_at: i64,
        limit: usize,
    ) -> Option<ImportedProductLifecycleV1> {
        let state = &self.state.products;
        let mut completed = self
            .economic
            .get(&IMPORTED_PRODUCT_LIFECYCLE_ID)
            .and_then(|row| match &row.action {
                CarryActionV1::ImportProductLifecycleV1(prior) => Some(prior.completed.clone()),
                _ => None,
            })
            .unwrap_or_default();
        let mut pending = Vec::new();
        for row in self
            .economic
            .values()
            .filter(|row| lifecycle(&row.action).is_some())
        {
            let (_, dispatch) = self.clock.registered_dispatch_v1(row.event_id)?;
            if dispatch.is_some() {
                completed.insert(row.event_id, (row.source_id, row.source_sequence));
            } else {
                pending.push(row.clone());
            }
        }
        for id in pending
            .iter()
            .flat_map(|row| &row.causes)
            .copied()
            .filter(|id| *id != IMPORTED_PRODUCT_LIFECYCLE_ID)
        {
            if let Some((source, Some(_))) = self.clock.registered_dispatch_v1(id) {
                completed.insert(id, (source.source.0, source.source_sequence));
            }
        }
        let positions: BTreeMap<_, _> = self
            .account
            .state
            .positions
            .iter()
            .filter(|(key, position)| position.lots != 0 && state.profiles.contains_key(&key.1))
            .map(|(&key, &position)| (key, position))
            .collect();
        if positions.is_empty() && pending.is_empty() {
            return None;
        }
        let mut instrument_owners: BTreeMap<InstrumentId, BTreeSet<_>> = BTreeMap::new();
        let mut claim_owners: BTreeMap<_, _> = state
            .claims
            .iter()
            .map(|(&id, row)| (id, row.account))
            .collect();
        for &(account, instrument) in positions.keys() {
            instrument_owners
                .entry(instrument)
                .or_default()
                .insert(account);
        }
        for row in &pending {
            if let Some((account, instrument)) = lifecycle(&row.action).and_then(expiry) {
                instrument_owners
                    .entry(instrument)
                    .or_default()
                    .insert(account);
                if claim_owners.insert(row.event_id, account).is_some() {
                    return None;
                }
            }
        }
        let owners = pending
            .iter()
            .map(|row| {
                use ProductActionV1 as Action;
                let action = lifecycle(&row.action)?;
                let accounts = match action {
                    Action::Define(profile) => instrument_owners.get(&profile.instrument)?.clone(),
                    Action::Fixing { instrument, .. } => instrument_owners.get(instrument)?.clone(),
                    Action::Payment { settlement, .. } => {
                        BTreeSet::from([*claim_owners.get(settlement)?])
                    }
                    _ => BTreeSet::from([expiry(action)?.0]),
                };
                Some((row.event_id, accounts))
            })
            .collect::<Option<_>>()?;
        let mut product = state.clone();
        product.claims.clear();
        let handoff = ImportedProductLifecycleV1 {
            observed_at,
            product,
            positions,
            completed,
            pending,
            owners,
        };
        (handoff.rows() <= limit && handoff.valid()).then_some(handoff)
    }
}
