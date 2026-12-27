//! Versioned, typed financial facts; no order matching or venue policy inference.
use std::sync::Arc;

use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};
use quantbt_domain::quantity_contract::{
    DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode,
};

pub type BalanceKeyV1 = (AccountId, CurrencyId);
pub type PositionKeyV1 = (AccountId, InstrumentId);
pub type FinancialResult<T> = Result<T, FinancialErrorV1>;

// Keep the legacy two-cell position-map wire. The upper bits belong to the
// storage key alone and must never enter a market/instrument lookup.
const POSITION_SIDE_SHIFT: u32 = 30;
pub(crate) const POSITION_INSTRUMENT_LIMIT: u32 = 1 << POSITION_SIDE_SHIFT;

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum PositionSideV1 {
    Net,
    Long,
    Short,
}

impl PositionSideV1 {
    pub(crate) const fn accepts_lots(self, lots: i64) -> bool {
        match self {
            Self::Net => true,
            Self::Long => lots >= 0,
            Self::Short => lots <= 0,
        }
    }
}

pub fn position_key_v1(
    account: AccountId,
    instrument: InstrumentId,
    side: PositionSideV1,
) -> FinancialResult<PositionKeyV1> {
    if instrument.0 >= POSITION_INSTRUMENT_LIMIT {
        return Err(FinancialErrorV1::UnknownInstrument);
    }
    let tag = match side {
        PositionSideV1::Net => 0,
        PositionSideV1::Long => 1,
        PositionSideV1::Short => 2,
    };
    Ok((
        account,
        InstrumentId(instrument.0 | (tag << POSITION_SIDE_SHIFT)),
    ))
}

pub fn split_position_key_v1(
    (account, stored): PositionKeyV1,
) -> FinancialResult<(AccountId, InstrumentId, PositionSideV1)> {
    let side = match stored.0 >> POSITION_SIDE_SHIFT {
        0 => PositionSideV1::Net,
        1 => PositionSideV1::Long,
        2 => PositionSideV1::Short,
        _ => return Err(FinancialErrorV1::InvalidInput("position side key")),
    };
    let instrument = InstrumentId(stored.0 & (POSITION_INSTRUMENT_LIMIT - 1));
    Ok((account, instrument, side))
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum FinancialErrorV1 {
    InvalidInput(&'static str),
    Overflow,
    NumericContract(&'static str, &'static str),
    UnknownAccount,
    UnknownCurrency,
    UnknownInstrument,
    InsufficientSpendable,
    BorrowCapacity,
    InsufficientLiability,
    InvalidReservation,
    StalePreview,
    DuplicateConflict,
    UnsupportedCorrection,
    Capacity,
    Poisoned,
    InjectedPrecommit,
    CommittedOutputIncomplete,
}
impl std::fmt::Display for FinancialErrorV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for FinancialErrorV1 {}
impl From<quantbt_domain::quantity_contract::NumericError> for FinancialErrorV1 {
    fn from(error: quantbt_domain::quantity_contract::NumericError) -> Self {
        if error.code == "NUMERIC_OVERFLOW" {
            Self::Overflow
        } else {
            Self::NumericContract(error.code, error.field)
        }
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct NativeCurrencySpecV1 {
    pub quantum: DecimalQuantumV1,
    pub rounding: RoundingMode,
    /// Explicit model capacity per physical account; zero disables borrowing.
    pub principal_limit: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum FinancialProductV1 {
    Linear,
    Premium,
    Inverse,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum SettledCashflowChannelV1 {
    Funding,
    Income,
    Settlement,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialInstrumentV1 {
    pub settlement: CurrencyId,
    pub quantity_quantum: DecimalQuantumV1,
    pub multiplier: ExactDecimalV1,
    pub product: FinancialProductV1,
    pub price_domain: PriceDomain,
}
impl FinancialInstrumentV1 {
    pub fn accepts_price(&self, value: f64) -> bool {
        value.is_finite()
            && match self.price_domain {
                PriceDomain::Positive => value > 0.0,
                PriceDomain::Nonnegative => value >= 0.0,
                PriceDomain::Signed => true,
                PriceDomain::Bounded => false,
            }
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialPlanV1 {
    pub accounts: Vec<AccountId>,
    /// Dense IDs are compiled bindings, never ticker/alias identities.
    pub currencies: Vec<NativeCurrencySpecV1>,
    pub instruments: Vec<FinancialInstrumentV1>,
    pub maximum_operations: usize,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct NativeBalanceV1 {
    pub available: i64,
    pub reserved: i64,
    pub locked: i64,
    pub principal: i64,
    pub interest: i64,
    pub receivable: i64,
    pub payable: i64,
}
impl NativeBalanceV1 {
    /// Liquid base that a spot sell can reduce without increasing debt exposure.
    /// Locked assets and unsettled receipts cannot back a liquid reduction.
    pub(crate) fn settled_liquid_inventory(self) -> i128 {
        i128::from(self.available) + i128::from(self.reserved)
            - i128::from(self.principal)
            - i128::from(self.interest)
            - i128::from(self.payable)
    }

    /// Other orders' holds and liabilities are simultaneous claims on
    /// the base. A rebate from this sale is not yet a settled asset.
    pub(crate) fn spot_sale_capacity(self, own_hold: i128) -> i128 {
        if self.available < 0 {
            return 0;
        }
        let other = (i128::from(self.reserved) - own_hold).max(0);
        (self.settled_liquid_inventory() - other).max(0)
    }

    pub fn owned(self) -> FinancialResult<i64> {
        self.available
            .checked_add(self.reserved)
            .and_then(|v| v.checked_add(self.locked))
            .ok_or(FinancialErrorV1::Overflow)
    }
    pub fn net(self) -> FinancialResult<i64> {
        let net = i128::from(self.owned()?) + i128::from(self.receivable)
            - i128::from(self.principal)
            - i128::from(self.interest)
            - i128::from(self.payable);
        i64::try_from(net).map_err(|_| FinancialErrorV1::Overflow)
    }
    pub const fn fields(self) -> [i64; 7] {
        [
            self.available,
            self.reserved,
            self.locked,
            self.principal,
            self.interest,
            self.receivable,
            self.payable,
        ]
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialPositionV1 {
    pub lots: i64,
    pub average_entry: f64,
    /// Attribution only; already realized cash is not added to NAV again.
    pub realized_native_count: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NativeLiquidityV1 {
    pub available_balance: i64,
    pub spendable_count: i64,
    pub reserved_count: i64,
    pub locked_count: i64,
    pub borrow_capacity_count: i64,
    /// No venue withdrawal/margin profile is inferred from economic NAV.
    pub withdrawable_count: Option<i64>,
    pub available_margin_count: Option<i64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum BalanceBucketV1 {
    Available,
    Reserved,
    Locked,
    Principal,
    Interest,
    Receivable,
    Payable,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ResourceAmountV1 {
    pub currency: CurrencyId,
    pub count: i64,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialReservationV1 {
    pub id: u64,
    pub account: AccountId,
    pub parent_id: u64,
    pub package_id: u64,
    pub remaining: Vec<ResourceAmountV1>,
}

/// An index into receivable custody, never another NAV asset on top of it.
#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialTransferClaimV1 {
    pub claim_id: u64,
    pub from: AccountId,
    pub to: AccountId,
    pub amount: ResourceAmountV1,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ReservationUseV1 {
    pub id: u64,
    pub required_remainder: Vec<ResourceAmountV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialFeeV1 {
    pub currency: CurrencyId,
    /// Actual signed fee counts: positive debit, negative rebate.
    pub count: i64,
    pub source_id: u64,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum FinancialOperationKindV1 {
    Borrow {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    Repay {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    AccrueInterest {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    CapitalizeInterest {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    PayInterest {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    AccrueReceivable {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    SettleReceivable {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    AccruePayable {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    SettlePayable {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    Lock {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    Unlock {
        account: AccountId,
        amount: ResourceAmountV1,
    },
    /// Actual quantity transformation, not investor capital or a market fill.
    InventoryTransform {
        account: AccountId,
        currency: CurrencyId,
        available_delta: i64,
        locked_delta: i64,
    },
    /// Actual asset conversion/redemption fact; quote/eligibility is owned by
    /// the versioned lifecycle, not by an invented synthetic market order.
    AssetConversion {
        account: AccountId,
        input: ResourceAmountV1,
        output: ResourceAmountV1,
        from_locked: bool,
        to_receivable: bool,
    },
    /// Settled capital flow; delayed transfers are explicit later lifecycle events.
    Capital {
        from: Option<AccountId>,
        to: Option<AccountId>,
        amount: ResourceAmountV1,
    },
    TransferPending(FinancialTransferClaimV1),
    SettleTransfer {
        claim_id: u64,
        count: i64,
    },
    ReturnTransfer {
        claim_id: u64,
        count: i64,
    },
    SpotFill {
        account: AccountId,
        base: CurrencyId,
        quote: CurrencyId,
        base_count: i64,
        price: ExactDecimalV1,
    },
    PositionFill {
        account: AccountId,
        instrument: InstrumentId,
        lots: i64,
        price: ExactDecimalV1,
    },
    /// Product-owned settlement fact; no market fill or implicit hedge close.
    PositionSettlement {
        account: AccountId,
        instrument: InstrumentId,
        price: ExactDecimalV1,
        payout: ResourceAmountV1,
        close: bool,
        pending: bool,
    },
    Fee {
        account: AccountId,
    },
    SettledCashflow {
        account: AccountId,
        amount: ResourceAmountV1,
        channel: SettledCashflowChannelV1,
    },
    Reserve(FinancialReservationV1),
    Release {
        id: u64,
    },
    /// Restate only financial facts; never replay matching or strategy decisions.
    Correction {
        target: u64,
        replacement: Box<FinancialOperationV1>,
    },
    /// Append-only authoritative claim TOTAL revision, with no cash payment.
    /// Append variants only: durable V1 variant indices remain unchanged.
    PendingSettlementRevisionV2 {
        account: AccountId,
        instrument: InstrumentId,
        settlement_operation_id: u64,
        settlement_id: u64,
        currency: CurrencyId,
        previous_total: i64,
        revised_total: i64,
        previous_remaining: i64,
        revised_remaining: i64,
    },
    /// Engine-derived model rights, distinct from a supplied TOTAL authority.
    ModeledSettlementRevisionV3 {
        account: AccountId,
        instrument: InstrumentId,
        settlement_operation_id: u64,
        settlement_id: u64,
        currency: CurrencyId,
        previous_total: i64,
        revised_total: i64,
        previous_remaining: i64,
        revised_remaining: i64,
        retained_supplied_total: bool,
    },
    /// Signed fill of an explicitly selected linear hedge leg.
    PositionFillBySide {
        account: AccountId,
        instrument: InstrumentId,
        position_side: PositionSideV1,
        lots: i64,
        price: ExactDecimalV1,
    },
}

impl FinancialOperationKindV1 {
    pub(crate) fn position_fill(
        &self,
    ) -> Option<(AccountId, InstrumentId, PositionSideV1, i64, ExactDecimalV1)> {
        match *self {
            Self::PositionFill {
                account,
                instrument,
                lots,
                price,
            } => Some((account, instrument, PositionSideV1::Net, lots, price)),
            Self::PositionFillBySide {
                account,
                instrument,
                position_side,
                lots,
                price,
            } => Some((account, instrument, position_side, lots, price)),
            _ => None,
        }
    }
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct FinancialOperationV1 {
    pub operation_id: u64,
    pub source_event_id: u64,
    pub causation_id: Option<u64>,
    pub correlation_id: u64,
    pub economic_at: i64,
    pub available_at: i64,
    pub definition_revision: u64,
    pub revision: u32,
    pub kind: FinancialOperationKindV1,
    pub fees: Vec<FinancialFeeV1>,
    pub reservation: Option<ReservationUseV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum FinancialAdmissionV1 {
    ModelProposal,
    RecordedFact,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FinancialFaultV1 {
    None,
    AfterValidate,
    AfterReserve,
    AfterRiskPreview,
    AfterPostings,
    BeforeCommit,
    AfterCommit,
    RequiredOutput,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum FinancialRetentionV1 {
    Score,
    Compact,
    Audit,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum FinancialDiscrepancyV1 {
    CurrencyShortfall(BalanceKeyV1),
    BorrowLimit(BalanceKeyV1),
    ReservationOverrun(u64),
    UnfundedRemainder {
        id: u64,
        currency: quantbt_domain::ids::CurrencyId,
        required: i64,
        funded: i64,
    },
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct NativePostingV1 {
    pub operation_id: u64,
    pub source_event_id: u64,
    pub economic_at: i64,
    pub available_at: i64,
    pub definition_revision: u64,
    pub account: AccountId,
    pub currency: CurrencyId,
    pub bucket: BalanceBucketV1,
    pub before_count: i64,
    pub after_count: i64,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CapitalFlowV1 {
    pub operation_id: u64,
    pub economic_at: i64,
    pub from: Option<AccountId>,
    pub to: Option<AccountId>,
    pub amount: ResourceAmountV1,
}

#[derive(Clone, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct PositionPostingV1 {
    pub operation_id: u64,
    pub source_event_id: u64,
    pub economic_at: i64,
    pub available_at: i64,
    pub key: PositionKeyV1,
    pub before: FinancialPositionV1,
    pub after: FinancialPositionV1,
}

pub(crate) fn add(left: i64, right: i64) -> FinancialResult<i64> {
    left.checked_add(right).ok_or(FinancialErrorV1::Overflow)
}
pub(super) fn fits_exact_position_lots(lots: i64) -> bool {
    lots.unsigned_abs() < (1_u64 << f64::MANTISSA_DIGITS)
}
pub(super) fn position_lots_after_fill(previous: i64, delta: i64) -> FinancialResult<i64> {
    let lots = add(previous, delta)?;
    if !fits_exact_position_lots(lots) {
        return Err(FinancialErrorV1::Overflow);
    }
    Ok(lots)
}
pub(crate) fn negate(value: i64) -> FinancialResult<i64> {
    value.checked_neg().ok_or(FinancialErrorV1::Overflow)
}
pub(crate) fn decimal_float(value: ExactDecimalV1) -> FinancialResult<f64> {
    value
        .to_string()
        .parse::<f64>()
        .ok()
        .filter(|v| v.is_finite())
        .ok_or(FinancialErrorV1::InvalidInput(
            "nonfinite decimal conversion",
        ))
}
pub(crate) fn native_float(spec: &NativeCurrencySpecV1, count: i64) -> FinancialResult<f64> {
    decimal_float(spec.quantum.amount(count)?)
}
pub(crate) fn book_float(spec: &NativeCurrencySpecV1, value: f64) -> FinancialResult<i64> {
    if !value.is_finite() {
        return Err(FinancialErrorV1::Overflow);
    }
    // This is the declared binary-pricing boundary, not exact input parsing.
    // Never reject a subquantum PnL merely because its decimal exponent >18.
    let scaled = value / decimal_float(spec.quantum.step())?;
    if !scaled.is_finite() || scaled.abs() > 9_007_199_254_740_991.0 {
        return Err(FinancialErrorV1::Overflow);
    }
    let count = match spec.rounding {
        RoundingMode::HalfEven => scaled.round_ties_even(),
        RoundingMode::Floor => scaled.floor(),
        RoundingMode::Ceiling => scaled.ceil(),
        RoundingMode::TowardZero => scaled.trunc(),
        RoundingMode::Exact if scaled.fract() == 0.0 => scaled,
        RoundingMode::Exact => return Err(FinancialErrorV1::InvalidInput("off-grid pricing PnL")),
    };
    Ok(count as i64)
}
pub type SharedFinancialPlanV1 = Arc<FinancialPlanV1>;

#[cfg(test)]
mod position_lots_tests {
    use super::*;

    #[test]
    fn checked_position_lots_keep_one_way_flips_and_exact_bounds() {
        let maximum = (1_i64 << f64::MANTISSA_DIGITS) - 1;
        assert!(fits_exact_position_lots(maximum));
        assert!(fits_exact_position_lots(-maximum));
        assert!(!fits_exact_position_lots(maximum + 1));
        assert!(!fits_exact_position_lots(i64::MIN));
        assert_eq!(position_lots_after_fill(10, -4), Ok(6));
        assert_eq!(position_lots_after_fill(-6, 6), Ok(0));
        assert_eq!(position_lots_after_fill(6, -8), Ok(-2));
        assert_eq!(position_lots_after_fill(maximum - 1, 1), Ok(maximum));
        assert_eq!(
            position_lots_after_fill(maximum, 1),
            Err(FinancialErrorV1::Overflow)
        );
        assert_eq!(
            position_lots_after_fill(-maximum, -1),
            Err(FinancialErrorV1::Overflow)
        );
        assert_eq!(
            position_lots_after_fill(i64::MAX, 1),
            Err(FinancialErrorV1::Overflow)
        );
    }
}
