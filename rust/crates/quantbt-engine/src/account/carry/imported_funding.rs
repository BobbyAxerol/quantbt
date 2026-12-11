//! The audited carry owner transports funding obligations without replaying cash.
use super::*;
use crate::{account::native_currency::*, checkpoint_codec};
use quantbt_domain::ids::AccountId;
use std::collections::{BTreeMap, BTreeSet};

pub const IMPORTED_FUNDING_SETUP_ID: u64 = IMPORTED_CORRECTION_SETUP_ID + 1;
const MAX_BYTES: usize = 2 * 1024 * 1024;
const MAX_ROWS: usize = 4096;
const HISTORY_MAGIC: &[u8; 16] = b"QUANTBTFUNDING02";
const PROOF_MAGIC: &[u8; 16] = b"QUANTBTFUNDING03";

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) enum FundingFixingClock {
    Exact(i64),
    AtOrBefore(i64),
}

impl FundingFixingClock {
    fn bound(self) -> i64 {
        match self {
            Self::Exact(at) | Self::AtOrBefore(at) => at,
        }
    }

    pub(super) fn validate_payment(self, economic_at: i64) -> FinancialResult<()> {
        if economic_at >= self.bound() {
            return Ok(());
        }
        let detail = match self {
            Self::Exact(_) => "funding payment economic clock precedes its fixing",
            Self::AtOrBefore(_) => "imported funding payment requires the proved fixing clock",
        };
        Err(FinancialErrorV1::InvalidInput(detail))
    }
}

#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
enum PendingFixingProof {
    EarlierCauses,
    CausalLots {
        anchor: u64,
        dispatch_ordinal: usize,
        lots: i64,
    },
}

#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
struct FundingHandoffProof {
    fixing_clocks: BTreeMap<u64, FundingFixingClock>,
    pending_fixings: BTreeMap<u64, PendingFixingProof>,
}

impl FundingHandoffProof {
    fn rows(&self) -> usize {
        self.fixing_clocks.len() + self.pending_fixings.len()
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ImportedFundingHandoffV1 {
    observed_at: i64,
    entitlements: BTreeMap<u64, FundingEntitlementV1>,
    payments: BTreeMap<u64, FundingPaymentStateV1>,
    completed: BTreeMap<u64, (u64, u64)>,
    pending: Vec<CarryEventV1>,
}

/// V1 seed bytes and checkpoint variant remain readable on old detached roots.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ImportedFundingBoundaryV2 {
    funding: ImportedFundingHandoffV1,
    history: Option<FundingPositionHistoryV1>,
}

/// Native fixing proofs travel with a sealed predecessor. V1/V2 payloads and
/// their durable action layouts retain their original decoding.
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ImportedFundingBoundaryV3 {
    boundary: ImportedFundingBoundaryV2,
    proof: FundingHandoffProof,
}

fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("funding handoff differs from the sealed predecessor")
}

fn validate_payment_owner_lifetime(economic_at: i64, opening_at: i64) -> FinancialResult<()> {
    if economic_at < opening_at {
        return Err(FinancialErrorV1::InvalidInput(
            "imported funding payment predates its physical owner",
        ));
    }
    Ok(())
}

fn validate_correction_owner_lifetime(economic_at: i64, opening_at: i64) -> FinancialResult<()> {
    if economic_at < opening_at {
        return Err(FinancialErrorV1::InvalidInput(
            "imported funding correction predates its physical owner",
        ));
    }
    Ok(())
}

fn funding(action: &CarryActionV1) -> bool {
    matches!(
        action,
        CarryActionV1::FundingEntitlement { .. }
            | CarryActionV1::FundingPayment { .. }
            | CarryActionV1::FundingCorrection { .. }
    )
}

impl ImportedFundingBoundaryV2 {
    pub fn encode(&self) -> Option<Vec<u8>> {
        let bytes = if self.history.is_some() {
            let mut bytes = HISTORY_MAGIC.to_vec();
            bytes.extend(checkpoint_codec::encode(self).ok()?);
            bytes
        } else {
            checkpoint_codec::encode(&self.funding).ok()?
        };
        (bytes.len() <= MAX_BYTES).then_some(bytes)
    }

    pub fn decode(bytes: &[u8]) -> FinancialResult<Self> {
        if bytes.len() > MAX_BYTES {
            return Err(FinancialErrorV1::Capacity);
        }
        let value: Self = if let Some(body) = bytes.strip_prefix(HISTORY_MAGIC) {
            let boundary: Self = checkpoint_codec::decode(body).map_err(|_| invalid())?;
            if boundary.history.is_none() {
                return Err(invalid());
            }
            boundary
        } else {
            Self {
                funding: checkpoint_codec::decode(bytes).map_err(|_| invalid())?,
                history: None,
            }
        };
        value.validate()?;
        Ok(value)
    }

    fn validate(&self) -> FinancialResult<()> {
        let funding = &self.funding;
        if self
            .history
            .as_ref()
            .is_some_and(|row| row.observed_at != funding.observed_at || !row.valid())
            || funding.rows()
                + self
                    .history
                    .as_ref()
                    .map_or(0, FundingPositionHistoryV1::rows)
                > MAX_ROWS
        {
            return Err(invalid());
        }
        funding.validate(self.history_start())
    }

    pub fn history_start(&self) -> Option<i64> {
        self.history.as_ref().map(|row| row.opening_at)
    }

    pub fn scheduled_owners(&self) -> Option<Vec<(u64, u32)>> {
        Some(
            self.funding
                .owners()?
                .into_iter()
                .map(|(event, account)| (event, account.0))
                .collect(),
        )
    }

    pub fn attach(&self, carry: &mut CarryBundleV1, opening_at: i64) -> FinancialResult<()> {
        let action = if self.history.is_some() {
            CarryActionV1::ImportFundingWithHistoryV2(Box::new(self.clone()))
        } else {
            CarryActionV1::ImportFundingV1(Box::new(self.funding.clone()))
        };
        self.funding
            .attach(carry, opening_at, action, &FundingHandoffProof::default())
    }

    pub(super) fn install(
        &self,
        session: &CarrySessionV1,
        state: &mut CarryStateV1,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        if self
            .history
            .as_ref()
            .is_none_or(|row| !row.matches(&session.account))
        {
            return Err(invalid());
        }
        self.funding.install(session, state, event)
    }
}

impl ImportedFundingBoundaryV3 {
    pub fn encode(&self) -> Option<Vec<u8>> {
        if self.proof.rows() == 0 {
            return self.boundary.encode();
        }
        let mut bytes = PROOF_MAGIC.to_vec();
        bytes.extend(checkpoint_codec::encode(self).ok()?);
        (bytes.len() <= MAX_BYTES).then_some(bytes)
    }

    pub fn decode(bytes: &[u8]) -> FinancialResult<Self> {
        if bytes.len() > MAX_BYTES {
            return Err(FinancialErrorV1::Capacity);
        }
        let value = if let Some(body) = bytes.strip_prefix(PROOF_MAGIC) {
            checkpoint_codec::decode(body).map_err(|_| invalid())?
        } else {
            Self {
                boundary: ImportedFundingBoundaryV2::decode(bytes)?,
                proof: FundingHandoffProof::default(),
            }
        };
        value.validate()?;
        Ok(value)
    }

    fn validate(&self) -> FinancialResult<()> {
        self.boundary.validate()?;
        let funding = &self.boundary.funding;
        let pending: BTreeMap<_, _> = funding
            .pending
            .iter()
            .map(|row| (row.event_id, row))
            .collect();
        if funding.rows()
            + self
                .boundary
                .history
                .as_ref()
                .map_or(0, FundingPositionHistoryV1::rows)
            + self.proof.rows()
            > MAX_ROWS
            || self.proof.fixing_clocks.iter().any(|(id, clock)| {
                clock.bound() > funding.observed_at || !funding.entitlements.contains_key(id)
            })
            || self.proof.pending_fixings.iter().any(|(id, proof)| {
                pending.get(id).is_none_or(|row| {
                    row.economic_at > funding.observed_at
                        || row.economic_at == row.available_at
                        || !matches!(row.action, CarryActionV1::FundingEntitlement { .. })
                        || match proof {
                            PendingFixingProof::EarlierCauses => !funding.drops_fixing_cause(row),
                            PendingFixingProof::CausalLots {
                                anchor,
                                dispatch_ordinal,
                                ..
                            } => {
                                *dispatch_ordinal == 0
                                    || !row.causes.contains(anchor)
                                    || !funding.completed.contains_key(anchor)
                            }
                        }
                })
            })
        {
            return Err(invalid());
        }
        Ok(())
    }

    pub fn history_start(&self) -> Option<i64> {
        self.boundary.history_start()
    }

    pub fn scheduled_owners(&self) -> Option<Vec<(u64, u32)>> {
        self.boundary.scheduled_owners()
    }

    pub fn attach(&self, carry: &mut CarryBundleV1, opening_at: i64) -> FinancialResult<()> {
        if self.proof.rows() == 0 {
            return self.boundary.attach(carry, opening_at);
        }
        let action = CarryActionV1::ImportFundingWithProofV3(Box::new(self.clone()));
        self.boundary
            .funding
            .attach(carry, opening_at, action, &self.proof)
    }

    pub(super) fn install(
        &self,
        session: &CarrySessionV1,
        state: &mut CarryStateV1,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        if self.boundary.history.is_some() {
            self.boundary.install(session, state, event)
        } else {
            self.boundary.funding.install(session, state, event)
        }
    }
}

impl ImportedFundingHandoffV1 {
    fn rows(&self) -> usize {
        self.entitlements.len() + self.payments.len() + self.completed.len() + self.pending.len()
    }

    fn owners(&self) -> Option<Vec<(u64, AccountId)>> {
        let mut entitlements: BTreeMap<_, _> = self
            .entitlements
            .iter()
            .map(|(&id, row)| (id, row.account))
            .collect();
        let mut payments: BTreeMap<_, _> = self
            .payments
            .iter()
            .map(|(&id, row)| (id, row.entitlement))
            .collect();
        for row in &self.pending {
            match row.action {
                CarryActionV1::FundingEntitlement { account, .. } => {
                    if entitlements.insert(row.event_id, account).is_some() {
                        return None;
                    }
                }
                CarryActionV1::FundingPayment { entitlement, .. }
                    if payments.insert(row.event_id, entitlement).is_some() =>
                {
                    return None;
                }
                _ => {}
            }
        }
        self.pending
            .iter()
            .map(|row| {
                let account = match row.action {
                    CarryActionV1::FundingEntitlement { account, .. } => account,
                    CarryActionV1::FundingPayment { entitlement, .. } => {
                        *entitlements.get(&entitlement)?
                    }
                    CarryActionV1::FundingCorrection { payment, .. } => {
                        *entitlements.get(payments.get(&payment)?)?
                    }
                    _ => return None,
                };
                Some((row.event_id, account))
            })
            .collect()
    }

    fn validate(&self, history_start: Option<i64>) -> FinancialResult<()> {
        let mut ids: BTreeSet<_> = self.completed.keys().copied().collect();
        let mut slots: BTreeSet<_> = self.completed.values().copied().collect();
        let mut paid = BTreeSet::new();
        if self.rows() == 0 && history_start.is_none()
            || slots.len() != ids.len()
            || self.owners().is_none()
            || self.payments.iter().any(|(id, row)| {
                !ids.contains(id)
                    || !paid.insert(row.entitlement)
                    || !self
                        .entitlements
                        .get(&row.entitlement)
                        .is_some_and(|e| e.paid)
            })
            || self
                .entitlements
                .iter()
                .any(|(id, row)| !ids.contains(id) || row.paid != paid.contains(id))
        {
            return Err(invalid());
        }
        for row in &self.pending {
            if !funding(&row.action)
                || row.event_id >= 1 << 56
                || !(1..1 << 63).contains(&row.source_id)
                || row.economic_at > row.available_at
                || row.available_at > row.received_at
                || row.available_at <= self.observed_at
                || !ids.insert(row.event_id)
                || !slots.insert((row.source_id, row.source_sequence))
            {
                return Err(invalid());
            }
            if matches!(row.action, CarryActionV1::FundingEntitlement { .. })
                && row.economic_at <= self.observed_at
                && history_start.is_none_or(|start| row.economic_at <= start)
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "late funding entitlement requires original position history",
                ));
            }
        }
        Ok(())
    }

    fn drops_fixing_cause(&self, row: &CarryEventV1) -> bool {
        row.economic_at <= self.observed_at
            && row.causes.iter().any(|id| self.completed.contains_key(id))
    }

    fn validate_bound_event(
        &self,
        row: &CarryEventV1,
        proof: &FundingHandoffProof,
    ) -> FinancialResult<()> {
        match row.action {
            CarryActionV1::FundingEntitlement { .. }
                if self.drops_fixing_cause(row)
                    && !proof.pending_fixings.contains_key(&row.event_id) =>
            {
                Err(super::income::FUNDING_CAUSAL_HISTORY)
            }
            CarryActionV1::FundingPayment { entitlement, .. } => {
                if self.entitlements.contains_key(&entitlement) {
                    proof
                        .fixing_clocks
                        .get(&entitlement)
                        .copied()
                        .unwrap_or(FundingFixingClock::AtOrBefore(self.observed_at))
                        .validate_payment(row.economic_at)?;
                }
                validate_payment_owner_lifetime(row.economic_at, self.observed_at)
            }
            CarryActionV1::FundingCorrection { .. } => {
                validate_correction_owner_lifetime(row.economic_at, self.observed_at)
            }
            _ => Ok(()),
        }
    }

    fn validate_new_fixings(
        &self,
        carry: &CarryBundleV1,
        proof: &FundingHandoffProof,
    ) -> FinancialResult<()> {
        let mut exact = BTreeSet::new();
        let mut unproved = BTreeSet::new();
        for (&id, entry) in &self.entitlements {
            let key = (entry.account, entry.instrument);
            match proof.fixing_clocks.get(&id) {
                Some(FundingFixingClock::Exact(at)) => {
                    exact.insert((key, *at));
                }
                _ => {
                    unproved.insert(key);
                }
            }
        }
        for row in &carry.events {
            if let CarryActionV1::FundingEntitlement {
                account,
                instrument,
                ..
            } = row.action
                && row.economic_at <= self.observed_at
            {
                let key = (account, instrument);
                if exact.contains(&(key, row.economic_at)) {
                    return Err(FinancialErrorV1::InvalidInput(
                        "duplicate net funding fixing",
                    ));
                }
                if unproved.contains(&key) {
                    return Err(FinancialErrorV1::InvalidInput(
                        "historical funding requires the predecessor's proved fixing clocks",
                    ));
                }
            }
        }
        Ok(())
    }

    fn rebind_causes(&self, row: &mut CarryEventV1) {
        row.causes
            .retain(|cause| !self.completed.contains_key(cause));
        if !row.causes.contains(&IMPORTED_FUNDING_SETUP_ID) {
            row.causes.push(IMPORTED_FUNDING_SETUP_ID);
        }
    }

    fn attach(
        &self,
        carry: &mut CarryBundleV1,
        opening_at: i64,
        action: CarryActionV1,
        proof: &FundingHandoffProof,
    ) -> FinancialResult<()> {
        if opening_at != self.observed_at {
            return Err(invalid());
        }
        let ids: BTreeSet<_> = self
            .completed
            .keys()
            .copied()
            .chain(self.pending.iter().map(|r| r.event_id))
            .chain([IMPORTED_FUNDING_SETUP_ID])
            .collect();
        let slots: BTreeSet<_> = self
            .completed
            .values()
            .copied()
            .chain(
                self.pending
                    .iter()
                    .map(|r| (r.source_id, r.source_sequence)),
            )
            .collect();
        let payments: BTreeSet<_> = self
            .pending
            .iter()
            .filter_map(|row| match row.action {
                CarryActionV1::FundingPayment { entitlement, .. } => Some(entitlement),
                _ => None,
            })
            .chain(self.payments.values().map(|row| row.entitlement))
            .collect();
        let revisions: BTreeSet<_> = self
            .pending
            .iter()
            .filter_map(|row| match row.action {
                CarryActionV1::FundingCorrection { payment, .. } => Some((payment, row.revision)),
                _ => None,
            })
            .collect();
        if carry.events.iter().any(|row| funding(&row.action)
            && (ids.contains(&row.event_id) || slots.contains(&(row.source_id, row.source_sequence))
                || matches!(row.action, CarryActionV1::FundingPayment { entitlement, .. } if payments.contains(&entitlement))
                || matches!(row.action, CarryActionV1::FundingCorrection { payment, .. }
                    if revisions.contains(&(payment, row.revision))
                        || self.payments.get(&payment).is_some_and(|prior| row.revision <= prior.revision))))
        {
            return Err(FinancialErrorV1::InvalidInput("funding input is already owned by the predecessor"));
        }
        self.validate_new_fixings(carry, proof)?;
        for row in carry
            .events
            .iter()
            .filter(|row| funding(&row.action))
            .chain(&self.pending)
        {
            self.validate_bound_event(row, proof)?;
        }
        for row in carry.events.iter_mut().filter(|row| funding(&row.action)) {
            self.rebind_causes(row);
        }
        carry.events.push(CarryEventV1 {
            event_id: IMPORTED_FUNDING_SETUP_ID,
            source_id: (1 << 63) | IMPORTED_FUNDING_SETUP_ID,
            source_sequence: 0,
            economic_at: opening_at,
            available_at: opening_at,
            received_at: opening_at,
            microstep: 0,
            revision: 0,
            causes: Vec::new(),
            fees: Vec::new(),
            action,
        });
        carry
            .events
            .extend(self.pending.iter().cloned().map(|mut row| {
                self.rebind_causes(&mut row);
                row
            }));
        Ok(())
    }

    pub(super) fn install(
        &self,
        session: &CarrySessionV1,
        state: &mut CarryStateV1,
        event: &CarryEventV1,
    ) -> FinancialResult<()> {
        if event.event_id != IMPORTED_FUNDING_SETUP_ID
            || event.available_at != self.observed_at
            || !event.fees.is_empty()
            || !state.entitlements.is_empty()
            || !state.funding_payments.is_empty()
        {
            return Err(invalid());
        }
        for entitlement in self.entitlements.values() {
            session
                .account
                .validate_position(entitlement.account, entitlement.instrument)?;
            let instrument = &session.account.plan.instruments[entitlement.instrument.0 as usize];
            if instrument.product != FinancialProductV1::Linear
                || decimal_float(entitlement.reference)? <= 0.0
            {
                return Err(invalid());
            }
        }
        state.entitlements.clone_from(&self.entitlements);
        state.funding_payments.clone_from(&self.payments);
        Ok(())
    }
}

impl CarrySessionV1 {
    fn imported_funding(&self) -> Option<&ImportedFundingHandoffV1> {
        match &self.economic.get(&IMPORTED_FUNDING_SETUP_ID)?.action {
            CarryActionV1::ImportFundingV1(prior) => Some(prior),
            CarryActionV1::ImportFundingWithHistoryV2(prior) => Some(&prior.funding),
            CarryActionV1::ImportFundingWithProofV3(prior) => Some(&prior.boundary.funding),
            _ => None,
        }
    }

    fn imported_funding_proof(&self) -> Option<&FundingHandoffProof> {
        match &self.economic.get(&IMPORTED_FUNDING_SETUP_ID)?.action {
            CarryActionV1::ImportFundingWithProofV3(prior) => Some(&prior.proof),
            _ => None,
        }
    }

    pub(super) fn imported_funding_history(&self) -> Option<&FundingPositionHistoryV1> {
        match &self.economic.get(&IMPORTED_FUNDING_SETUP_ID)?.action {
            CarryActionV1::ImportFundingWithHistoryV2(boundary) => boundary.history.as_ref(),
            CarryActionV1::ImportFundingWithProofV3(prior) => prior.boundary.history.as_ref(),
            _ => None,
        }
    }

    pub(super) fn funding_fixing_clock(&self, id: u64) -> Option<FundingFixingClock> {
        if let Some(row) = self.economic.get(&id)
            && matches!(
                row.action,
                CarryActionV1::FundingEntitlement { .. }
                    | CarryActionV1::FundingEntitlementBySide { .. }
            )
        {
            return Some(FundingFixingClock::Exact(row.economic_at));
        }
        let prior = self.imported_funding()?;
        prior.entitlements.contains_key(&id).then(|| {
            self.imported_funding_proof()
                .and_then(|proof| proof.fixing_clocks.get(&id))
                .copied()
                .unwrap_or(FundingFixingClock::AtOrBefore(prior.observed_at))
        })
    }

    pub(super) fn validate_imported_payment_owner(&self, economic_at: i64) -> FinancialResult<()> {
        if let Some(prior) = self.imported_funding() {
            validate_payment_owner_lifetime(economic_at, prior.observed_at)?;
        }
        Ok(())
    }

    pub(super) fn validate_funding_correction_authority(
        &self,
        payment: u64,
        economic_at: i64,
    ) -> FinancialResult<()> {
        let prior = self.imported_funding();
        if let Some(row) = self.economic.get(&payment)
            && matches!(row.action, CarryActionV1::FundingPayment { .. })
        {
            super::income::validate_funding_correction_clock(economic_at, row.economic_at)?;
        } else if !prior.is_some_and(|owner| owner.payments.contains_key(&payment)) {
            return Err(FinancialErrorV1::InvalidInput("unknown funding payment"));
        }
        if let Some(owner) = prior {
            // An inherited bill was already posted by the previous owner's seal.
            validate_correction_owner_lifetime(economic_at, owner.observed_at)?;
        }
        Ok(())
    }

    fn imported_pending_fixing(&self, id: u64) -> FinancialResult<Option<PendingFixingProof>> {
        if let Some(proof) = self
            .imported_funding_proof()
            .and_then(|proof| proof.pending_fixings.get(&id))
            .copied()
        {
            return Ok(Some(proof));
        }
        // A restored historical session can already contain rebound events.
        // Recover the original cause roster from the sealed import action.
        if let Some(prior) = self.imported_funding()
            && prior
                .pending
                .iter()
                .any(|row| row.event_id == id && prior.drops_fixing_cause(row))
        {
            return Err(super::income::FUNDING_CAUSAL_HISTORY);
        }
        Ok(None)
    }

    pub(super) fn imported_funding_lots(&self, id: u64) -> FinancialResult<Option<i64>> {
        match self.imported_pending_fixing(id)? {
            Some(PendingFixingProof::CausalLots { lots, .. }) => Ok(Some(lots)),
            _ => Ok(None),
        }
    }

    fn prove_pending_fixing(&self, row: &CarryEventV1) -> Option<PendingFixingProof> {
        let CarryActionV1::FundingEntitlement {
            account,
            instrument,
            ..
        } = row.action
        else {
            return None;
        };
        if let Some(proof @ PendingFixingProof::CausalLots { .. }) =
            self.imported_pending_fixing(row.event_id).ok()?
        {
            return Some(proof);
        }
        let local = self.economic.get(&row.event_id)?;
        let Some((dispatch_ordinal, anchor)) = self.funding_causal_prefix(local).ok()? else {
            return Some(PendingFixingProof::EarlierCauses);
        };
        let lots = self
            .funding_position_lots(
                local,
                (account, instrument, PositionSideV1::Net),
                Some(dispatch_ordinal),
            )
            .ok()?;
        Some(PendingFixingProof::CausalLots {
            anchor,
            dispatch_ordinal,
            lots,
        })
    }

    pub(super) fn capture_funding_handoff(
        &self,
        opening_at: i64,
        observed_at: i64,
        budget: usize,
    ) -> Option<ImportedFundingBoundaryV3> {
        if self
            .economic
            .values()
            .any(|row| matches!(row.action, CarryActionV1::FundingEntitlementBySide { .. }))
        {
            return None;
        }
        let prior = self.imported_funding();
        let mut completed = prior
            .map(|prior| prior.completed.clone())
            .unwrap_or_default();
        let inherited: BTreeMap<_, _> = prior
            .into_iter()
            .flat_map(|prior| &prior.pending)
            .map(|row| (row.event_id, row))
            .collect();
        let mut pending = Vec::new();
        for row in self.economic.values().filter(|row| funding(&row.action)) {
            let (_, dispatch) = self.clock.registered_dispatch_v1(row.event_id)?;
            if dispatch.is_some() {
                completed.insert(row.event_id, (row.source_id, row.source_sequence));
            } else {
                // Preserve the actual source causes across multiple owners.
                pending.push(inherited.get(&row.event_id).copied().unwrap_or(row).clone());
            }
        }
        for id in pending
            .iter()
            .flat_map(|row| &row.causes)
            .copied()
            .filter(|id| *id != IMPORTED_FUNDING_SETUP_ID)
        {
            if let Some((source, Some(_))) = self.clock.registered_dispatch_v1(id) {
                completed.insert(id, (source.source.0, source.source_sequence));
            }
        }
        let funding = ImportedFundingHandoffV1 {
            observed_at,
            entitlements: self.state.entitlements.clone(),
            payments: self.state.funding_payments.clone(),
            completed,
            pending,
        };
        let remaining = budget.min(MAX_ROWS).checked_sub(funding.rows())?;
        let pending_fixings: BTreeMap<_, _> = funding
            .pending
            .iter()
            .filter(|row| funding.drops_fixing_cause(row))
            .filter_map(|row| {
                self.prove_pending_fixing(row)
                    .map(|proof| (row.event_id, proof))
            })
            .take(remaining)
            .collect();
        // Preserve unpaid clocks first. The original clock of a paid fixing
        // still identifies its economic obligation when a source reissues it.
        let entitlements = &funding.entitlements;
        let fixing_clocks = [false, true]
            .into_iter()
            .flat_map(|paid| entitlements.iter().filter(move |(_, row)| row.paid == paid))
            .filter_map(|(&id, _)| match self.funding_fixing_clock(id)? {
                clock @ FundingFixingClock::Exact(_) => Some((id, clock)),
                FundingFixingClock::AtOrBefore(_) => None,
            })
            .take(remaining - pending_fixings.len())
            .collect();
        let proof = FundingHandoffProof {
            fixing_clocks,
            pending_fixings,
        };
        let history = self
            .account
            .plan
            .instruments
            .iter()
            .any(|row| row.product == FinancialProductV1::Linear)
            .then(|| {
                FundingPositionHistoryV1::capture(
                    &self.account,
                    self.imported_funding_history(),
                    opening_at,
                    observed_at,
                    remaining - proof.rows(),
                )
            })
            .flatten();
        let mut value = ImportedFundingBoundaryV3 {
            boundary: ImportedFundingBoundaryV2 { funding, history },
            proof,
        };
        if value.boundary.history.is_some() && value.encode().is_none() {
            value.boundary.history = None;
        }
        value.validate().ok()?;
        Some(value)
    }
}
