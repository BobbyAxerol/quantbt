use crate::account::native_currency::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::ExactDecimalV1,
};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
pub enum ProductKindV1 {
    LinearFuture,
    InverseFuture,
    PremiumCall,
    PremiumPut,
    FuturesCall,
    FuturesPut,
    InverseCall,
    InversePut,
    InverseFuturesCall,
    InverseFuturesPut,
}
impl ProductKindV1 {
    pub fn option(self) -> bool {
        !matches!(self, Self::LinearFuture | Self::InverseFuture)
    }
    pub fn call(self) -> bool {
        matches!(
            self,
            Self::PremiumCall | Self::FuturesCall | Self::InverseCall | Self::InverseFuturesCall
        )
    }
    pub fn inverse_option(self) -> bool {
        matches!(
            self,
            Self::InverseCall
                | Self::InversePut
                | Self::InverseFuturesCall
                | Self::InverseFuturesPut
        )
    }
    pub fn native_product(self) -> FinancialProductV1 {
        match self {
            Self::InverseFuture => FinancialProductV1::Inverse,
            Self::PremiumCall | Self::PremiumPut | Self::InverseCall | Self::InversePut => {
                FinancialProductV1::Premium
            }
            _ => FinancialProductV1::Linear,
        }
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductProfileV1 {
    pub instrument: InstrumentId,
    pub kind: ProductKindV1,
    pub quote: CurrencyId,
    pub settlement: CurrencyId,
    pub strike: ExactDecimalV1,
    pub last_trade: i64,
    pub fixing_start: i64,
    pub fixing_end: i64,
    pub expires_at: i64,
    pub earliest_payment: i64,
    pub allow_early_termination: bool,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum ProductActionV1 {
    Define(ProductProfileV1),
    Fixing {
        instrument: InstrumentId,
        value: ExactDecimalV1,
        window_start: i64,
        window_end: i64,
        final_fixing: bool,
    },
    Variation {
        account: AccountId,
        instrument: InstrumentId,
        fixing: u64,
        pending: bool,
    },
    Expiry {
        account: AccountId,
        instrument: InstrumentId,
        fixing: u64,
        pending: bool,
    },
    Terminate {
        account: AccountId,
        instrument: InstrumentId,
        fixing: u64,
        pending: bool,
    },
    Payment {
        settlement: u64,
        count: i64,
    },
    Halt {
        instrument: InstrumentId,
        halted: bool,
    },
    Adjustment {
        settlement: u64,
        count: i64,
    },
    Risk(risk::ProductRiskRequestV1),
    /// Supplied revised TOTAL; actual prior payments remain immutable.
    ClaimRevisionV2 {
        settlement: u64,
        revised_total: i64,
    },
    /// Explicit source authority for one engine-derived settlement restatement.
    AuthorizeFillRestatementV3 {
        correction_operation_id: u64,
    },
    /// The expiry also retires working orders belonging to this position owner.
    ExpiryRetireOrdersV1 {
        account: AccountId,
        instrument: InstrumentId,
        fixing: u64,
        pending: bool,
    },
}

impl ProductActionV1 {
    pub fn supports_recorded_gross_margin(&self) -> bool {
        match self {
            Self::Define(profile) => profile.kind == ProductKindV1::LinearFuture,
            Self::Fixing { .. }
            | Self::Expiry { .. }
            | Self::Payment { .. }
            | Self::AuthorizeFillRestatementV3 { .. }
            | Self::ExpiryRetireOrdersV1 { .. } => true,
            _ => false,
        }
    }

    pub fn supports_modeled_okx_expiry(&self) -> bool {
        match self {
            Self::Define(profile) => {
                profile.kind.native_product() == FinancialProductV1::Premium
                    && !profile.allow_early_termination
            }
            Self::Fixing { final_fixing, .. } => *final_fixing,
            Self::ExpiryRetireOrdersV1 { pending, .. } => *pending,
            Self::Payment { .. } => true,
            _ => false,
        }
    }
}

use super::risk;
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductFixingV1 {
    pub instrument: InstrumentId,
    pub value: ExactDecimalV1,
    pub final_fixing: bool,
    pub economic_at: i64,
    pub available_at: i64,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductClaimV1 {
    pub account: AccountId,
    pub instrument: InstrumentId,
    pub currency: CurrencyId,
    pub remaining: i64,
    pub amount: i64,
    pub earliest_payment: i64,
    pub revision: u32,
}
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductStateV1 {
    pub managed: BTreeSet<InstrumentId>,
    pub profiles: BTreeMap<InstrumentId, ProductProfileV1>,
    pub fixings: BTreeMap<u64, ProductFixingV1>,
    pub claims: BTreeMap<u64, ProductClaimV1>,
    pub closed: BTreeSet<(AccountId, InstrumentId)>,
    pub halted: BTreeSet<InstrumentId>,
    pub trade_basis: BTreeMap<(AccountId, InstrumentId), f64>,
    pub position_changed_at: BTreeMap<(AccountId, InstrumentId), i64>,
    pub risk: Option<risk::ProductRiskOutputV1>,
    pub risk_event: Option<(u64, i64)>,
}
#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ProductTraceV1 {
    pub event_id: u64,
    pub account: Option<AccountId>,
    pub instrument: Option<InstrumentId>,
    pub action: u8,
    pub fixing: u64,
    pub quantity_before: i64,
    pub quantity_after: i64,
    pub currency: CurrencyId,
    pub amount: i64,
    pub remaining: i64,
    pub trade_basis: f64,
    pub settlement_basis: f64,
}
