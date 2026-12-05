//! The audited carry owner transports funding obligations without replaying cash.
use super::*;
use crate::{account::native_currency::*, checkpoint_codec};
use quantbt_domain::ids::AccountId;
use std::collections::{BTreeMap, BTreeSet};

pub const IMPORTED_FUNDING_SETUP_ID: u64 = IMPORTED_CORRECTION_SETUP_ID + 1;
const MAX_BYTES: usize = 2 * 1024 * 1024;
const MAX_ROWS: usize = 4096;
const HISTORY_MAGIC: &[u8; 16] = b"QUANTBTFUNDING02";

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

fn invalid() -> FinancialErrorV1 {
    FinancialErrorV1::InvalidInput("funding handoff differs from the sealed predecessor")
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
        self.funding.attach(carry, opening_at, action)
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
    pub(super) fn imported_funding_history(&self) -> Option<&FundingPositionHistoryV1> {
        match &self.economic.get(&IMPORTED_FUNDING_SETUP_ID)?.action {
            CarryActionV1::ImportFundingWithHistoryV2(boundary) => boundary.history.as_ref(),
            _ => None,
        }
    }

    pub(super) fn capture_funding_handoff(
        &self,
        opening_at: i64,
        observed_at: i64,
        budget: usize,
    ) -> Option<ImportedFundingBoundaryV2> {
        if self
            .economic
            .values()
            .any(|row| matches!(row.action, CarryActionV1::FundingEntitlementBySide { .. }))
        {
            return None;
        }
        let mut completed = self
            .economic
            .get(&IMPORTED_FUNDING_SETUP_ID)
            .and_then(|row| match &row.action {
                CarryActionV1::ImportFundingV1(prior) => Some(prior.completed.clone()),
                CarryActionV1::ImportFundingWithHistoryV2(prior) => {
                    Some(prior.funding.completed.clone())
                }
                _ => None,
            })
            .unwrap_or_default();
        let mut pending = Vec::new();
        for row in self.economic.values().filter(|row| funding(&row.action)) {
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
                    remaining,
                )
            })
            .flatten();
        let mut value = ImportedFundingBoundaryV2 { funding, history };
        if value.history.is_some() && value.encode().is_none() {
            value.history = None;
        }
        value.validate().ok()?;
        Some(value)
    }
}
