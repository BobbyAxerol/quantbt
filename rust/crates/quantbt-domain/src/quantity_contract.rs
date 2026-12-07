//! Q121-02 exact boundary primitives, not a matching, fee, or account engine.
//!
//! Decimal scale is at most 18, counts are int64, and every intermediate is
//! checked in the symmetric signed-128 range. No dependency on the native ABI.

use core::{fmt, str::FromStr};

pub const MAX_SCALE: u32 = 18;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NumericError {
    pub code: &'static str,
    pub field: &'static str,
}

impl fmt::Display for NumericError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}: {}", self.code, self.field)
    }
}

impl std::error::Error for NumericError {}

pub type NumericResult<T> = Result<T, NumericError>;

const fn error(code: &'static str, field: &'static str) -> NumericError {
    NumericError { code, field }
}

fn checked(value: Option<i128>) -> NumericResult<i128> {
    value
        .filter(|v| *v != i128::MIN)
        .ok_or(error("NUMERIC_OVERFLOW", "intermediate"))
}

pub fn checked_count(value: i128) -> NumericResult<i64> {
    i64::try_from(value).map_err(|_| error("NUMERIC_OVERFLOW", "count"))
}

fn pow10(scale: u32) -> NumericResult<i128> {
    checked(10_i128.checked_pow(scale))
}

fn gcd(mut a: i128, mut b: i128) -> i128 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct ExactDecimalV1 {
    coefficient: i128,
    scale: u32,
}

impl ExactDecimalV1 {
    pub fn new(mut coefficient: i128, mut scale: u32) -> NumericResult<Self> {
        checked(Some(coefficient))?;
        if coefficient == 0 {
            return Ok(Self {
                coefficient: 0,
                scale: 0,
            });
        }
        while scale > 0 && coefficient % 10 == 0 {
            coefficient /= 10;
            scale -= 1;
        }
        if scale > MAX_SCALE {
            return Err(error("NUMERIC_PRECISION", "value"));
        }
        Ok(Self { coefficient, scale })
    }

    #[must_use]
    pub const fn coefficient(self) -> i128 {
        self.coefficient
    }

    #[must_use]
    pub const fn scale(self) -> u32 {
        self.scale
    }

    fn ratio(self) -> Rational {
        Rational::new(self.coefficient, 10_i128.pow(self.scale))
    }

    fn compare(self, other: Self) -> core::cmp::Ordering {
        // String magnitudes avoid an otherwise unnecessary scaling overflow.
        let left_negative = self.coefficient < 0;
        let right_negative = other.coefficient < 0;
        if left_negative != right_negative {
            return left_negative.cmp(&right_negative).reverse();
        }
        let mut left = self.coefficient.abs().to_string();
        let mut right = other.coefficient.abs().to_string();
        let scale = self.scale.max(other.scale);
        left.extend(core::iter::repeat_n('0', (scale - self.scale) as usize));
        right.extend(core::iter::repeat_n('0', (scale - other.scale) as usize));
        let left = left.trim_start_matches('0');
        let right = right.trim_start_matches('0');
        let order = left.len().cmp(&right.len()).then_with(|| left.cmp(right));
        if left_negative {
            order.reverse()
        } else {
            order
        }
    }
}

impl FromStr for ExactDecimalV1 {
    type Err = NumericError;

    fn from_str(input: &str) -> NumericResult<Self> {
        let input = input.trim().replace('_', "");
        let (negative, body) = if let Some(body) = input.strip_prefix('-') {
            (true, body)
        } else {
            (false, input.strip_prefix('+').unwrap_or(&input))
        };
        let lower = body.to_ascii_lowercase();
        if matches!(lower.as_str(), "inf" | "infinity")
            || lower
                .strip_prefix("nan")
                .or_else(|| lower.strip_prefix("snan"))
                .is_some_and(|digits| digits.bytes().all(|b| b.is_ascii_digit()))
        {
            return Err(error("NONFINITE_NUMBER", "value"));
        }
        let mut split = body.split(['e', 'E']);
        let mantissa = split.next().unwrap_or("");
        let exponent = split.next().unwrap_or("0");
        if split.next().is_some() {
            return Err(error("INVALID_NUMBER", "value"));
        }
        let exponent_digits = exponent
            .strip_prefix('+')
            .or_else(|| exponent.strip_prefix('-'))
            .unwrap_or(exponent);
        if exponent_digits.is_empty() || !exponent_digits.bytes().all(|b| b.is_ascii_digit()) {
            return Err(error("INVALID_NUMBER", "value"));
        }
        let mut digits = String::new();
        let mut dot = false;
        let mut fractional = 0_i64;
        for byte in mantissa.bytes() {
            match byte {
                b'.' if !dot => dot = true,
                b'0'..=b'9' => {
                    digits.push(char::from(byte));
                    fractional += i64::from(dot);
                }
                _ => return Err(error("INVALID_NUMBER", "value")),
            }
        }
        if digits.is_empty() {
            return Err(error("INVALID_NUMBER", "value"));
        }
        if digits.bytes().all(|b| b == b'0') {
            return Self::new(0, 0);
        }
        let exponent: i64 = exponent.parse().map_err(|_| {
            error(
                if exponent.starts_with('-') {
                    "NUMERIC_PRECISION"
                } else {
                    "NUMERIC_OVERFLOW"
                },
                "value",
            )
        })?;
        let trailing = digits.len() - digits.trim_end_matches('0').len();
        let digits = digits.trim_end_matches('0').trim_start_matches('0');
        let scale = fractional
            .checked_sub(exponent)
            .and_then(|v| v.checked_sub(trailing as i64))
            .ok_or(error("NUMERIC_OVERFLOW", "value"))?;
        if digits.len() > 39 || (scale < 0 && scale < -(39 - digits.len() as i64)) {
            return Err(error("NUMERIC_OVERFLOW", "value"));
        }
        if scale > i64::from(MAX_SCALE) {
            return Err(error("NUMERIC_PRECISION", "value"));
        }
        let mut coefficient: i128 = digits
            .parse()
            .map_err(|_| error("NUMERIC_OVERFLOW", "value"))?;
        if negative {
            coefficient = -coefficient;
        }
        if scale < 0 {
            coefficient = checked(coefficient.checked_mul(pow10((-scale) as u32)?))?;
        }
        Self::new(coefficient, scale.max(0) as u32)
    }
}

impl fmt::Display for ExactDecimalV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let digits = self.coefficient.abs().to_string();
        if self.coefficient < 0 {
            f.write_str("-")?;
        }
        let scale = self.scale as usize;
        if scale == 0 {
            f.write_str(&digits)
        } else if digits.len() > scale {
            let at = digits.len() - scale;
            write!(f, "{}.{}", &digits[..at], &digits[at..])
        } else {
            write!(f, "0.{}{}", "0".repeat(scale - digits.len()), digits)
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum RoundingMode {
    Exact,
    Floor,
    Ceiling,
    TowardZero,
    HalfEven,
}

impl FromStr for RoundingMode {
    type Err = NumericError;
    fn from_str(value: &str) -> NumericResult<Self> {
        match value {
            "exact" => Ok(Self::Exact),
            "floor" => Ok(Self::Floor),
            "ceiling" => Ok(Self::Ceiling),
            "toward_zero" => Ok(Self::TowardZero),
            "half_even" => Ok(Self::HalfEven),
            _ => Err(error("INVALID_NUMERIC_POLICY", "RoundingMode")),
        }
    }
}

fn rounded(numerator: i128, denominator: i128, mode: RoundingMode) -> NumericResult<i64> {
    let magnitude = numerator.abs();
    let mut count = magnitude / denominator;
    let remainder = magnitude % denominator;
    if remainder != 0 {
        let increment = match mode {
            RoundingMode::Exact => return Err(error("OFF_GRID", "value")),
            RoundingMode::Floor => numerator < 0,
            RoundingMode::Ceiling => numerator > 0,
            RoundingMode::TowardZero => false,
            RoundingMode::HalfEven => {
                remainder > denominator - remainder
                    || (remainder == denominator - remainder && count % 2 != 0)
            }
        };
        if increment {
            count = checked(count.checked_add(1))?;
        }
    }
    checked_count(if numerator < 0 { -count } else { count })
}

/// Round an exact ratio after validating the symmetric-i128 boundary.
pub fn round_ratio_count(
    numerator: i128,
    denominator: i128,
    rounding: RoundingMode,
) -> NumericResult<i64> {
    let numerator = checked(Some(numerator))?;
    let denominator = checked(Some(denominator))?;
    if denominator <= 0 {
        return Err(error("INVALID_NUMBER", "denominator"));
    }
    rounded(numerator, denominator, rounding)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct DecimalQuantumV1 {
    step: ExactDecimalV1,
}

impl DecimalQuantumV1 {
    pub fn new(step: ExactDecimalV1) -> NumericResult<Self> {
        if step.coefficient <= 0 {
            return Err(error("INVALID_QUANTUM", "step"));
        }
        Ok(Self { step })
    }

    #[must_use]
    pub const fn step(self) -> ExactDecimalV1 {
        self.step
    }

    pub fn count(self, value: ExactDecimalV1, mode: RoundingMode) -> NumericResult<i64> {
        let numerator = checked(
            value
                .coefficient
                .checked_mul(pow10(self.step.scale.saturating_sub(value.scale))?),
        )?;
        let denominator = checked(
            self.step
                .coefficient
                .checked_mul(pow10(value.scale.saturating_sub(self.step.scale))?),
        )?;
        rounded(numerator, denominator, mode)
    }

    /// Book an exact product once, without prematurely rounding a subquantum
    /// intermediate back into the 18-decimal ingress representation.
    pub fn product_count(
        self,
        factors: &[ExactDecimalV1],
        mode: RoundingMode,
    ) -> NumericResult<i64> {
        if factors.is_empty() || factors.len() > 3 {
            return Err(error("INVALID_NUMBER", "product factors"));
        }
        if factors.iter().any(|factor| factor.coefficient == 0) {
            return Ok(0);
        }
        let mut coefficient = 1_i128;
        let mut scale = 0;
        for factor in factors {
            coefficient = checked(coefficient.checked_mul(factor.coefficient))?;
            scale += factor.scale;
        }
        if scale <= self.step.scale {
            return rounded(
                checked(coefficient.checked_mul(pow10(self.step.scale - scale)?))?,
                self.step.coefficient,
                mode,
            );
        }
        let denominator = 10_u128
            .checked_pow(scale - self.step.scale)
            .and_then(|power| (self.step.coefficient as u128).checked_mul(power));
        if let Some(denominator) = denominator.filter(|v| *v <= i128::MAX as u128) {
            return rounded(coefficient, denominator as i128, mode);
        }
        // A larger denominator makes |quotient|<1. If it exceeds u128 as well,
        // it also exceeds twice every permitted signed-128 numerator.
        let magnitude = coefficient.unsigned_abs();
        let increment = match mode {
            RoundingMode::Exact if magnitude != 0 => return Err(error("OFF_GRID", "value")),
            RoundingMode::Floor => coefficient < 0,
            RoundingMode::Ceiling => coefficient > 0,
            RoundingMode::HalfEven => {
                denominator.is_some_and(|denominator| magnitude > denominator - magnitude)
            }
            _ => false,
        };
        Ok(if increment {
            if coefficient < 0 { -1 } else { 1 }
        } else {
            0
        })
    }

    pub fn amount(self, count: i64) -> NumericResult<ExactDecimalV1> {
        ExactDecimalV1::new(
            checked(self.step.coefficient.checked_mul(i128::from(count)))?,
            self.step.scale,
        )
    }

    /// Smallest positive integer multiplier that makes this product an exact
    /// count of the declared quantum. Useful for exact-currency order sizing;
    /// no binary float or linear lot scan is needed.
    pub fn product_count_step(self, factors: &[ExactDecimalV1]) -> NumericResult<i64> {
        if factors.is_empty() || factors.len() > 8 {
            return Err(error("INVALID_NUMBER", "product lattice"));
        }
        if factors.iter().any(|value| value.coefficient == 0) {
            return Ok(1);
        }
        let (mut numerator, mut denominator) = (1_i128, 1_i128);
        for value in factors
            .iter()
            .map(|value| value.ratio())
            .chain(core::iter::once({
                let step = self.step.ratio();
                Rational::new(step.denominator, step.numerator)
            }))
        {
            let a = value.numerator.abs();
            let b = value.denominator;
            let left = gcd(numerator, b);
            let right = gcd(a, denominator);
            numerator = checked((numerator / left).checked_mul(a / right))?;
            denominator = checked((denominator / right).checked_mul(b / left))?;
        }
        checked_count(denominator)
    }

    /// Exact time-weighted products, with rational day-count rather than a
    /// rounded decimal dt/year. Cancellation precedes checked multiplication.
    pub fn product_ratio_count(
        self,
        factors: &[ExactDecimalV1],
        numerator: i64,
        denominator: i64,
        mode: RoundingMode,
    ) -> NumericResult<i64> {
        self.product_count_with_ratio(
            factors,
            i128::from(numerator),
            i128::from(denominator),
            mode,
        )
    }

    /// Compare or post a product divided by a positive decimal price without
    /// first rounding the reciprocal (for example an inverse contract).
    pub fn product_divided_count(
        self,
        factors: &[ExactDecimalV1],
        numerator: i64,
        divisor: ExactDecimalV1,
        mode: RoundingMode,
    ) -> NumericResult<i64> {
        let price = divisor.ratio();
        if price.numerator <= 0 {
            return Err(error("INVALID_NUMBER", "product divisor"));
        }
        self.product_count_with_ratio(
            factors,
            checked(i128::from(numerator).checked_mul(price.denominator))?,
            price.numerator,
            mode,
        )
    }

    fn product_count_with_ratio(
        self,
        factors: &[ExactDecimalV1],
        mut n: i128,
        mut d: i128,
        mode: RoundingMode,
    ) -> NumericResult<i64> {
        if d <= 0 || factors.is_empty() || factors.len() > 8 {
            return Err(error("INVALID_NUMBER", "product ratio"));
        }
        let common = gcd(n.abs(), d);
        n /= common;
        d /= common;
        for factor in factors {
            let value = factor.ratio();
            let left = gcd(n.abs(), value.denominator);
            let right = gcd(value.numerator.abs(), d);
            n = checked((n / left).checked_mul(value.numerator / right))?;
            d = checked((d / right).checked_mul(value.denominator / left))?;
        }
        let step = self.step.ratio();
        let left = gcd(n.abs(), step.numerator);
        let right = gcd(step.denominator, d);
        n = checked((n / left).checked_mul(step.denominator / right))?;
        d = checked((d / right).checked_mul(step.numerator / left))?;
        rounded(n, d, mode)
    }

    pub fn quantize(
        self,
        value: ExactDecimalV1,
        mode: RoundingMode,
    ) -> NumericResult<ExactDecimalV1> {
        self.amount(self.count(value, mode)?)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum QuantityUnit {
    Base,
    Quote,
    Contracts,
    Shares,
    Debt,
}

impl FromStr for QuantityUnit {
    type Err = NumericError;
    fn from_str(value: &str) -> NumericResult<Self> {
        match value {
            "base" => Ok(Self::Base),
            "quote" => Ok(Self::Quote),
            "contracts" => Ok(Self::Contracts),
            "shares" => Ok(Self::Shares),
            "debt" => Ok(Self::Debt),
            _ => Err(error("INVALID_NUMERIC_POLICY", "QuantityUnit")),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct QuantityV1 {
    count: i64,
    quantum: DecimalQuantumV1,
    unit: QuantityUnit,
}

impl QuantityV1 {
    pub fn new(count: i64, quantum: DecimalQuantumV1, unit: QuantityUnit) -> NumericResult<Self> {
        quantum.amount(count)?;
        Ok(Self {
            count,
            quantum,
            unit,
        })
    }

    #[must_use]
    pub const fn count(self) -> i64 {
        self.count
    }

    #[must_use]
    pub const fn unit(self) -> QuantityUnit {
        self.unit
    }

    #[must_use]
    pub const fn quantum(self) -> DecimalQuantumV1 {
        self.quantum
    }

    pub fn amount(self) -> NumericResult<ExactDecimalV1> {
        self.quantum.amount(self.count)
    }

    fn compatible(self, other: Self) -> NumericResult<()> {
        if (self.quantum, self.unit) != (other.quantum, other.unit) {
            return Err(error("UNIT_MISMATCH", "quantity"));
        }
        Ok(())
    }

    pub fn checked_add(self, other: Self) -> NumericResult<Self> {
        self.compatible(other)?;
        Self::new(
            checked_count(i128::from(self.count) + i128::from(other.count))?,
            self.quantum,
            self.unit,
        )
    }

    pub fn checked_sub(self, other: Self) -> NumericResult<Self> {
        self.compatible(other)?;
        Self::new(
            checked_count(i128::from(self.count) - i128::from(other.count))?,
            self.quantum,
            self.unit,
        )
    }

    pub fn checked_mul(self, multiplier: i64) -> NumericResult<Self> {
        Self::new(
            checked_count(i128::from(self.count) * i128::from(multiplier))?,
            self.quantum,
            self.unit,
        )
    }
}

#[derive(Clone, Copy)]
struct Rational {
    numerator: i128,
    denominator: i128,
}

impl Rational {
    fn new(numerator: i128, denominator: i128) -> Self {
        let divisor = gcd(numerator.abs(), denominator);
        Self {
            numerator: numerator / divisor,
            denominator: denominator / divisor,
        }
    }

    fn divide(self, other: Self) -> NumericResult<Self> {
        Ok(Self::new(
            checked(self.numerator.checked_mul(other.denominator))?,
            checked(self.denominator.checked_mul(other.numerator))?,
        ))
    }
}

/// Exact package lattice; ratios are positive native amounts per package unit.
/// Empty legs, nondecimal results, and checked-intermediate overflow are errors.
pub fn common_lot_step(
    steps: &[ExactDecimalV1],
    ratios: Option<&[ExactDecimalV1]>,
) -> NumericResult<ExactDecimalV1> {
    if steps.is_empty() || ratios.is_some_and(|r| r.len() != steps.len()) {
        return Err(error("INVALID_LOTS", "steps"));
    }
    let mut numerator = 1_i128;
    let mut denominator = 0_i128;
    for (index, step) in steps.iter().enumerate() {
        let ratio = ratios.map_or(
            ExactDecimalV1 {
                coefficient: 1,
                scale: 0,
            },
            |r| r[index],
        );
        if step.coefficient <= 0 || ratio.coefficient <= 0 {
            return Err(error("INVALID_LOTS", "steps/ratios"));
        }
        let fraction = Rational::new(
            checked(step.coefficient.checked_mul(pow10(ratio.scale)?))?,
            checked(ratio.coefficient.checked_mul(pow10(step.scale)?))?,
        );
        numerator = checked(
            (numerator / gcd(numerator, fraction.numerator)).checked_mul(fraction.numerator),
        )?;
        denominator = gcd(denominator, fraction.denominator);
    }
    let (mut rest, mut twos, mut fives) = (denominator, 0, 0);
    while rest % 2 == 0 {
        rest /= 2;
        twos += 1;
    }
    while rest % 5 == 0 {
        rest /= 5;
        fives += 1;
    }
    let scale = twos.max(fives);
    if rest != 1 || scale > MAX_SCALE {
        return Err(error("NUMERIC_PRECISION", "common_lot"));
    }
    ExactDecimalV1::new(
        checked(numerator.checked_mul(pow10(scale)? / denominator))?,
        scale,
    )
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum PriceDomain {
    Positive,
    Nonnegative,
    Signed,
    Bounded,
}

impl FromStr for PriceDomain {
    type Err = NumericError;
    fn from_str(value: &str) -> NumericResult<Self> {
        match value {
            "positive" => Ok(Self::Positive),
            "nonnegative" => Ok(Self::Nonnegative),
            "signed" => Ok(Self::Signed),
            "bounded" => Ok(Self::Bounded),
            _ => Err(error("INVALID_NUMERIC_POLICY", "PriceDomain")),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PricePurpose {
    LimitBuy,
    LimitSell,
    TriggerBuy,
    TriggerSell,
    Mark,
}

impl FromStr for PricePurpose {
    type Err = NumericError;
    fn from_str(value: &str) -> NumericResult<Self> {
        match value {
            "limit_buy" => Ok(Self::LimitBuy),
            "limit_sell" => Ok(Self::LimitSell),
            "trigger_buy" => Ok(Self::TriggerBuy),
            "trigger_sell" => Ok(Self::TriggerSell),
            "mark" => Ok(Self::Mark),
            _ => Err(error("INVALID_NUMERIC_POLICY", "PricePurpose")),
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PricePolicyV1 {
    quantum: DecimalQuantumV1,
    domain: PriceDomain,
    bounds: Option<(ExactDecimalV1, ExactDecimalV1)>,
}

impl PricePolicyV1 {
    pub fn new(
        quantum: DecimalQuantumV1,
        domain: PriceDomain,
        bounds: Option<(ExactDecimalV1, ExactDecimalV1)>,
    ) -> NumericResult<Self> {
        if (domain == PriceDomain::Bounded) != bounds.is_some()
            || bounds.is_some_and(|(lower, upper)| lower.compare(upper).is_gt())
        {
            return Err(error("INVALID_NUMERIC_POLICY", "bounds"));
        }
        Ok(Self {
            quantum,
            domain,
            bounds,
        })
    }

    pub fn validate(self, value: ExactDecimalV1) -> NumericResult<ExactDecimalV1> {
        let invalid = match self.domain {
            PriceDomain::Positive => value.coefficient <= 0,
            PriceDomain::Nonnegative => value.coefficient < 0,
            PriceDomain::Signed => false,
            PriceDomain::Bounded => self.bounds.is_none_or(|(lower, upper)| {
                value.compare(lower).is_lt() || value.compare(upper).is_gt()
            }),
        };
        if invalid {
            return Err(error("PRICE_DOMAIN", "price"));
        }
        Ok(value)
    }

    pub fn quantize(
        self,
        value: ExactDecimalV1,
        purpose: PricePurpose,
    ) -> NumericResult<ExactDecimalV1> {
        let mode = match purpose {
            PricePurpose::LimitBuy | PricePurpose::TriggerSell => RoundingMode::Floor,
            PricePurpose::LimitSell | PricePurpose::TriggerBuy => RoundingMode::Ceiling,
            PricePurpose::Mark => RoundingMode::HalfEven,
        };
        self.validate(self.quantum.quantize(self.validate(value)?, mode)?)
    }
}

pub fn validate_rate(value: ExactDecimalV1, allow_negative: bool) -> NumericResult<ExactDecimalV1> {
    if value.coefficient < 0 && !allow_negative {
        return Err(error("RATE_DOMAIN", "rate"));
    }
    Ok(value)
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum BudgetMode {
    Notional,
    FeeInclusive,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FeeCurrencyRole {
    Quote,
    Base,
    Third,
}

impl FromStr for BudgetMode {
    type Err = NumericError;
    fn from_str(value: &str) -> NumericResult<Self> {
        match value {
            "notional" => Ok(Self::Notional),
            "fee_inclusive" => Ok(Self::FeeInclusive),
            _ => Err(error("INVALID_NUMERIC_POLICY", "BudgetMode")),
        }
    }
}

impl FromStr for FeeCurrencyRole {
    type Err = NumericError;
    fn from_str(value: &str) -> NumericResult<Self> {
        match value {
            "quote" => Ok(Self::Quote),
            "base" => Ok(Self::Base),
            "third" => Ok(Self::Third),
            _ => Err(error("INVALID_NUMERIC_POLICY", "FeeCurrencyRole")),
        }
    }
}

/// Gross-base planning at one assumed positive price, before any posting round.
/// Does not simulate depth, fee minima, reservations, or available net output.
pub fn quote_budget_to_base(
    budget: ExactDecimalV1,
    price: ExactDecimalV1,
    lot: DecimalQuantumV1,
    mode: BudgetMode,
    fee_role: FeeCurrencyRole,
    fee_rate: ExactDecimalV1,
) -> NumericResult<ExactDecimalV1> {
    let (b, p, rate) = (budget.ratio(), price.ratio(), fee_rate.ratio());
    if b.numerator < 0 || p.numerator <= 0 || rate.numerator <= -rate.denominator {
        return Err(error("INVALID_BUDGET", "budget/price/rate"));
    }
    if mode == BudgetMode::FeeInclusive && fee_role != FeeCurrencyRole::Quote {
        return Err(error("UNSUPPORTED_BUDGET", "fee_role"));
    }
    let factor = if mode == BudgetMode::FeeInclusive {
        Rational::new(
            checked(rate.denominator.checked_add(rate.numerator))?,
            rate.denominator,
        )
    } else {
        Rational::new(1, 1)
    };
    let value = b.divide(p)?.divide(factor)?.divide(lot.step.ratio())?;
    lot.amount(rounded(
        value.numerator,
        value.denominator,
        RoundingMode::Floor,
    )?)
}

fn identifier(value: &str, field: &'static str) -> NumericResult<()> {
    if value.is_empty()
        || value.trim() != value
        || value.chars().count() > 512
        || value.chars().any(|c| u32::from(c) < 32)
    {
        return Err(error("INVALID_IDENTITY", field));
    }
    Ok(())
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CurrencyRoundingPolicyV1 {
    currency: String,
    quantum: DecimalQuantumV1,
    rounding: RoundingMode,
}

impl CurrencyRoundingPolicyV1 {
    pub fn new(
        currency: &str,
        quantum: DecimalQuantumV1,
        rounding: RoundingMode,
    ) -> NumericResult<Self> {
        identifier(currency, "currency")?;
        Ok(Self {
            currency: currency.to_owned(),
            quantum,
            rounding,
        })
    }

    #[must_use]
    pub fn currency(&self) -> &str {
        &self.currency
    }

    /// Round exactly one posting event. Do not silently coalesce events.
    pub fn post(&self, amount: ExactDecimalV1) -> NumericResult<ExactDecimalV1> {
        self.quantum.quantize(amount, self.rounding)
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct NumericToleranceV1 {
    unit: String,
    absolute: f64,
    relative: f64,
}

impl NumericToleranceV1 {
    pub fn new(unit: &str, absolute: f64, relative: f64) -> NumericResult<Self> {
        identifier(unit, "unit")?;
        if !absolute.is_finite() || absolute < 0.0 {
            return Err(error("INVALID_TOLERANCE", "absolute"));
        }
        if !relative.is_finite() || relative < 0.0 {
            return Err(error("INVALID_TOLERANCE", "relative"));
        }
        Ok(Self {
            unit: unit.to_owned(),
            absolute,
            relative,
        })
    }

    /// Analytical-only abs+relative tolerance, never for exact counts or grids.
    pub fn close(&self, left: f64, right: f64, unit: &str) -> NumericResult<bool> {
        if unit != self.unit {
            return Err(error("UNIT_MISMATCH", "tolerance"));
        }
        if !left.is_finite() || !right.is_finite() {
            return Err(error("NONFINITE_NUMBER", "comparison"));
        }
        let difference = (left - right).abs();
        let bound = self.absolute + self.relative * left.abs().max(right.abs());
        if !difference.is_finite() || !bound.is_finite() {
            return Err(error("NUMERIC_OVERFLOW", "comparison"));
        }
        Ok(difference <= bound)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const CORPUS: &str = include_str!("../tests/fixtures/q121_numeric_v1.tsv");

    fn decimal(value: &str) -> NumericResult<ExactDecimalV1> {
        value.parse()
    }

    fn quantum(value: &str) -> NumericResult<DecimalQuantumV1> {
        DecimalQuantumV1::new(decimal(value)?)
    }

    fn count(value: &str) -> NumericResult<i64> {
        checked_count(
            value
                .parse::<i128>()
                .map_err(|_| error("NUMERIC_OVERFLOW", "count"))?,
        )
    }

    fn decimals(values: &str) -> NumericResult<Vec<ExactDecimalV1>> {
        if values.is_empty() {
            return Ok(Vec::new());
        }
        values.split(',').map(decimal).collect()
    }

    fn evaluate(operation: &str, inputs: &str) -> NumericResult<String> {
        let a: Vec<_> = inputs.split('|').collect();
        match operation {
            "decimal" => Ok(decimal(a[0])?.to_string()),
            "count" => Ok(quantum(a[0])?
                .count(decimal(a[1])?, a[2].parse()?)?
                .to_string()),
            "amount" => Ok(quantum(a[0])?.amount(count(a[1])?)?.to_string()),
            "add" | "sub" | "mul" => {
                let left = QuantityV1::new(count(a[2])?, quantum(a[0])?, a[1].parse()?)?;
                let result = if operation == "mul" {
                    left.checked_mul(count(a[3])?)?
                } else {
                    let right = QuantityV1::new(count(a[5])?, quantum(a[3])?, a[4].parse()?)?;
                    if operation == "add" {
                        left.checked_add(right)?
                    } else {
                        left.checked_sub(right)?
                    }
                };
                Ok(result.count().to_string())
            }
            "common" => {
                let steps = decimals(a[0])?;
                let ratios = if a[1] == "default" {
                    None
                } else {
                    Some(decimals(a[1])?)
                };
                Ok(common_lot_step(&steps, ratios.as_deref())?.to_string())
            }
            "price" => {
                let bounds = match (a[2].is_empty(), a[3].is_empty()) {
                    (true, true) => None,
                    (false, false) => Some((decimal(a[2])?, decimal(a[3])?)),
                    _ => return Err(error("INVALID_NUMERIC_POLICY", "bounds")),
                };
                let policy = PricePolicyV1::new(quantum(a[0])?, a[1].parse()?, bounds)?;
                let value = decimal(a[4])?;
                Ok(if a[5] == "validate" {
                    policy.validate(value)?
                } else {
                    policy.quantize(value, a[5].parse()?)?
                }
                .to_string())
            }
            "rate" => Ok(validate_rate(decimal(a[0])?, a[1] == "true")?.to_string()),
            "budget" => Ok(quote_budget_to_base(
                decimal(a[0])?,
                decimal(a[1])?,
                quantum(a[2])?,
                a[3].parse()?,
                a[4].parse()?,
                decimal(a[5])?,
            )?
            .to_string()),
            "post" => {
                let grid = quantum(a[0])?;
                let policy = CurrencyRoundingPolicyV1::new(a[1], grid, a[2].parse()?)?;
                let mut total = 0_i128;
                for event in decimals(a[3])? {
                    total = checked(total.checked_add(i128::from(
                        grid.count(policy.post(event)?, RoundingMode::Exact)?,
                    )))?;
                }
                Ok(grid.amount(checked_count(total)?)?.to_string())
            }
            "tolerance" => {
                let number = |s: &str| {
                    s.parse::<f64>()
                        .map_err(|_| error("INVALID_NUMBER", "comparison"))
                };
                let policy = NumericToleranceV1::new(a[0], number(a[1])?, number(a[2])?)?;
                Ok(policy
                    .close(number(a[3])?, number(a[4])?, a[5])?
                    .to_string())
            }
            _ => panic!("unknown fixture operation: {operation}"),
        }
    }

    #[test]
    fn q121_02_w02_w03_shared_finite_corpus() {
        let mut seen = std::collections::BTreeSet::new();
        for line in CORPUS.lines().skip(1) {
            let fields: Vec<_> = line.split('\t').collect();
            assert_eq!(fields.len(), 4, "malformed TSV: {line}");
            let (id, operation, inputs, expected) = (fields[0], fields[1], fields[2], fields[3]);
            assert!(seen.insert(id), "duplicate corpus id: {id}");
            match evaluate(operation, inputs) {
                Err(actual) => {
                    assert_eq!(expected, format!("error:{}", actual.code), "{id}: {actual}")
                }
                Ok(actual) if matches!(expected, "true" | "false") => {
                    assert_eq!(actual, expected, "{id}")
                }
                Ok(actual) => {
                    assert!(
                        !expected.starts_with("error:"),
                        "{id}: unexpected success {actual}"
                    );
                    assert_eq!(
                        decimal(&actual).unwrap(),
                        decimal(expected).unwrap(),
                        "{id}"
                    );
                }
            }
        }
        assert!((100..=256).contains(&seen.len()));
    }

    #[test]
    fn q121_02_w03_rounding_independent_integer_enumeration() {
        for step in [3_i64, 6, 10] {
            let grid =
                DecimalQuantumV1::new(ExactDecimalV1::new(i128::from(step), 2).unwrap()).unwrap();
            for raw in -40_i64..=40 {
                let value = ExactDecimalV1::new(i128::from(raw), 2).unwrap();
                for mode in [
                    RoundingMode::Exact,
                    RoundingMode::Floor,
                    RoundingMode::Ceiling,
                    RoundingMode::TowardZero,
                    RoundingMode::HalfEven,
                ] {
                    let mut candidates = -20_i64..=20;
                    let expected = match mode {
                        RoundingMode::Exact => candidates.find(|n| n * step == raw),
                        RoundingMode::Floor => candidates.filter(|n| n * step <= raw).max(),
                        RoundingMode::Ceiling => candidates.filter(|n| n * step >= raw).min(),
                        RoundingMode::TowardZero => candidates
                            .filter(|n| {
                                (n * step).abs() <= raw.abs()
                                    && (*n == 0 || n.signum() == raw.signum())
                            })
                            .max_by_key(|n| n.abs()),
                        RoundingMode::HalfEven => {
                            candidates.min_by_key(|n| ((n * step - raw).abs(), n.rem_euclid(2)))
                        }
                    };
                    match expected {
                        Some(count) => assert_eq!(grid.count(value, mode).unwrap(), count),
                        None => assert_eq!(grid.count(value, mode).unwrap_err().code, "OFF_GRID"),
                    }
                }
            }
        }
    }

    #[test]
    fn e121_03_capacity_and_leg_feasibility() {
        let steps = [decimal("0.06").unwrap(), decimal("0.10").unwrap()];
        let common = common_lot_step(&steps, None).unwrap();
        assert_eq!(common, decimal("0.30").unwrap());
        let grid = DecimalQuantumV1::new(common).unwrap();
        let amount = grid
            .quantize(decimal("0.50").unwrap(), RoundingMode::Floor)
            .unwrap();
        assert_eq!(amount, decimal("0.30").unwrap());
        assert_eq!(
            quantum("0.06")
                .unwrap()
                .count(amount, RoundingMode::Exact)
                .unwrap(),
            5
        );
        assert_eq!(
            quantum("0.10")
                .unwrap()
                .count(amount, RoundingMode::Exact)
                .unwrap(),
            3
        );
        assert_eq!(
            grid.count(decimal("0.29").unwrap(), RoundingMode::Floor)
                .unwrap(),
            0
        );
    }

    #[test]
    fn e121_02_bounded_validation_compares_without_scaling_overflow() {
        let bound = decimal("170141183460469231731687303715884105727").unwrap();
        let policy = PricePolicyV1::new(
            quantum("0.1").unwrap(),
            PriceDomain::Bounded,
            Some((decimal("-0.1").unwrap(), bound)),
        )
        .unwrap();
        assert_eq!(policy.validate(bound).unwrap(), bound);
        assert_eq!(
            policy.validate(decimal("-0.01").unwrap()).unwrap(),
            decimal("-0.01").unwrap()
        );
        assert_eq!(
            policy.validate(decimal("-0.11").unwrap()).unwrap_err().code,
            "PRICE_DOMAIN"
        );
    }

    #[test]
    fn q121_02_w03_identifiers_and_nonfinite_analytics() {
        for bad in ["", " quote", "quote ", "quo\nte"] {
            assert_eq!(
                CurrencyRoundingPolicyV1::new(
                    bad,
                    quantum("0.01").unwrap(),
                    RoundingMode::HalfEven
                )
                .unwrap_err()
                .code,
                "INVALID_IDENTITY"
            );
            assert_eq!(
                NumericToleranceV1::new(bad, 0.0, 0.0).unwrap_err().code,
                "INVALID_IDENTITY"
            );
        }
        assert_eq!(
            NumericToleranceV1::new("base", 0.0, f64::INFINITY)
                .unwrap_err()
                .code,
            "INVALID_TOLERANCE"
        );
        assert_eq!(
            NumericToleranceV1::new("base", 0.0, 0.0)
                .unwrap()
                .close(f64::NAN, 0.0, "base")
                .unwrap_err()
                .code,
            "NONFINITE_NUMBER"
        );
    }
}
