//! Exact contingent levels and target quotas, not account or lifecycle state.
//! Anchors and actual eligible quantities are supplied by the financial owner.
//! Specifications contain integer counts only; they do not accept floating values.

use crate::quantity_contract::{
    NumericError, NumericResult, RoundingMode, checked_count, round_ratio_count,
};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum LevelSpecV1 {
    AbsoluteTicks(i64),
    DistanceTicks(i64),
    Fraction { numerator: i64, denominator: i64 },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[derive(serde::Serialize, serde::Deserialize)]
pub enum QuantitySpecV1 {
    FixedLots(i64),
    Share { numerator: i64, denominator: i64 },
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TargetAllocationV1 {
    pub target_lots: Vec<i64>,
    pub runner_lots: i64,
}

fn error(code: &'static str, field: &'static str) -> NumericError {
    NumericError { code, field }
}

fn checked(value: Option<i128>) -> NumericResult<i128> {
    value
        .filter(|value| *value != i128::MIN)
        .ok_or(NumericError {
            code: "NUMERIC_OVERFLOW",
            field: "intermediate",
        })
}

fn gcd(mut left: i128, mut right: i128) -> i128 {
    while right != 0 {
        (left, right) = (right, left % right);
    }
    left
}

fn reduced(numerator: i128, denominator: i128) -> (i128, i128) {
    let divisor = gcd(numerator, denominator);
    (numerator / divisor, denominator / divisor)
}

fn positive(value: i128, code: &'static str, field: &'static str) -> NumericResult<i128> {
    checked(Some(value))?;
    if value <= 0 {
        return Err(error(code, field));
    }
    Ok(value)
}

/// Resolve one level from an exact positive tick anchor, rounding only once.
/// Reduce ratios and cross-cancel before checked products, matching the oracle.
pub fn resolve_level_v1(
    spec: LevelSpecV1,
    anchor_numerator: i128,
    anchor_denominator: i128,
    entry_side: i8,
    is_profit: bool,
    rounding: RoundingMode,
) -> NumericResult<i64> {
    let anchor_numerator = positive(anchor_numerator, "INVALID_ANCHOR", "anchor_numerator")?;
    let anchor_denominator = positive(anchor_denominator, "INVALID_ANCHOR", "anchor_denominator")?;
    let (anchor_numerator, anchor_denominator) = reduced(anchor_numerator, anchor_denominator);
    if ![-1, 1].contains(&entry_side) {
        return Err(error("INVALID_SIDE", "entry_side"));
    }
    let upward = (entry_side == 1) == is_profit;
    let (numerator, denominator) = match spec {
        LevelSpecV1::AbsoluteTicks(price) => (
            positive(i128::from(price), "INVALID_COUNT", "numerator")?,
            1,
        ),
        LevelSpecV1::DistanceTicks(distance) => {
            let distance = positive(i128::from(distance), "INVALID_COUNT", "numerator")?;
            let distance = checked(distance.checked_mul(anchor_denominator))?;
            let price = checked(if upward {
                anchor_numerator.checked_add(distance)
            } else {
                anchor_numerator.checked_sub(distance)
            })?;
            (price, anchor_denominator)
        }
        LevelSpecV1::Fraction {
            numerator,
            denominator,
        } => {
            let numerator = positive(i128::from(numerator), "INVALID_COUNT", "numerator")?;
            let denominator = positive(i128::from(denominator), "INVALID_COUNT", "denominator")?;
            let (numerator, denominator) = reduced(numerator, denominator);
            let factor = checked(if upward {
                denominator.checked_add(numerator)
            } else {
                denominator.checked_sub(numerator)
            })?;
            if factor <= 0 {
                return Err(error("PRICE_DOMAIN", "level"));
            }
            let (factor, denominator) = reduced(factor, denominator);
            let left = gcd(anchor_numerator, denominator);
            let right = gcd(factor, anchor_denominator);
            (
                checked((anchor_numerator / left).checked_mul(factor / right))?,
                checked((anchor_denominator / right).checked_mul(denominator / left))?,
            )
        }
    };
    if numerator <= 0 {
        return Err(error("PRICE_DOMAIN", "level"));
    }
    let price = round_ratio_count(numerator, denominator, rounding)?;
    if price <= 0 {
        return Err(error("PRICE_DOMAIN", "level"));
    }
    Ok(price)
}

fn add_share(total: (i128, i128), share: (i128, i128)) -> NumericResult<(i128, i128)> {
    let common = gcd(total.1, share.1);
    let left = checked(total.0.checked_mul(share.1 / common))?;
    let right = checked(share.0.checked_mul(total.1 / common))?;
    let numerator = checked(left.checked_add(right))?;
    let denominator = checked(total.1.checked_mul(share.1 / common))?;
    let total = reduced(numerator, denominator);
    if total.0 > total.1 {
        return Err(error("TARGET_OVERSUBSCRIPTION", "shares"));
    }
    Ok(total)
}

/// Floor each share independently from actual Q0; dust stays with the runner.
pub fn allocate_targets_v1(
    actual_lots: i64,
    targets: &[QuantitySpecV1],
) -> NumericResult<TargetAllocationV1> {
    positive(i128::from(actual_lots), "INVALID_COUNT", "actual_lots")?;
    if targets.is_empty() || targets.len() > 64 {
        return Err(error("INVALID_TARGETS", "targets"));
    }
    let mut shares = (0_i128, 1_i128);
    let mut fixed = 0_i128;
    for &target in targets {
        match target {
            QuantitySpecV1::FixedLots(lots) => {
                positive(i128::from(lots), "INVALID_COUNT", "numerator")?;
                fixed = checked(fixed.checked_add(i128::from(lots)))?;
                if fixed > i128::from(actual_lots) {
                    return Err(error("TARGET_OVERSUBSCRIPTION", "fixed_lots"));
                }
            }
            QuantitySpecV1::Share {
                numerator,
                denominator,
            } => {
                let numerator = positive(i128::from(numerator), "INVALID_COUNT", "numerator")?;
                let denominator =
                    positive(i128::from(denominator), "INVALID_COUNT", "denominator")?;
                if numerator > denominator {
                    return Err(error("INVALID_QUANTITY_SPEC", "share"));
                }
                shares = add_share(shares, reduced(numerator, denominator))?;
            }
        }
    }
    let mut target_lots = Vec::with_capacity(targets.len());
    let mut allocated = 0_i128;
    for &target in targets {
        let lots = match target {
            QuantitySpecV1::FixedLots(lots) => lots,
            QuantitySpecV1::Share {
                numerator,
                denominator,
            } => {
                let (numerator, denominator) =
                    reduced(i128::from(numerator), i128::from(denominator));
                round_ratio_count(
                    checked(i128::from(actual_lots).checked_mul(numerator))?,
                    denominator,
                    RoundingMode::Floor,
                )?
            }
        };
        allocated = checked(allocated.checked_add(i128::from(lots)))?;
        if allocated > i128::from(actual_lots) {
            return Err(error("TARGET_OVERSUBSCRIPTION", "target_lots"));
        }
        target_lots.push(lots);
    }
    Ok(TargetAllocationV1 {
        target_lots,
        runner_lots: actual_lots - checked_count(allocated)?,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use super::{allocate_targets_v1 as allocate, resolve_level_v1 as level};
    use LevelSpecV1::{AbsoluteTicks as Absolute, DistanceTicks as Distance, Fraction};
    use RoundingMode::{Ceiling, Exact, Floor, HalfEven, TowardZero};

    fn share(numerator: i64, denominator: i64) -> QuantitySpecV1 {
        QuantitySpecV1::Share {
            numerator,
            denominator,
        }
    }

    #[test]
    fn actual_110_anchor_resolves_long_99_132_and_short_121_88() {
        let stop = Fraction {
            numerator: 1,
            denominator: 10,
        };
        let profit = Fraction {
            numerator: 1,
            denominator: 5,
        };
        for (side, expected_stop, expected_profit) in [(1, 99, 132), (-1, 121, 88)] {
            assert_eq!(
                level(stop, 110, 1, side, false, Exact).unwrap(),
                expected_stop
            );
            assert_eq!(
                level(profit, 110, 1, side, true, Exact).unwrap(),
                expected_profit
            );
        }
    }

    #[test]
    fn fractional_anchor_rounding_is_explicit_and_applied_once() {
        for (rounding, expected) in [
            (Floor, 101),
            (Ceiling, 102),
            (TowardZero, 101),
            (HalfEven, 102),
        ] {
            assert_eq!(
                level(Distance(1), 201, 2, 1, true, rounding).unwrap(),
                expected
            );
        }
        assert_eq!(level(Distance(1), 199, 2, 1, true, HalfEven).unwrap(), 100);
        assert_eq!(
            level(Distance(1), 201, 2, 1, true, Exact).unwrap_err().code,
            "OFF_GRID"
        );
        let fraction = Fraction {
            numerator: 1,
            denominator: 3,
        };
        assert_eq!(level(fraction, 201, 2, 1, true, Exact).unwrap(), 134);
    }

    #[test]
    fn terminal_vwap_four_at_100_six_at_110_anchors_at_106_not_first_fill() {
        let weighted = 4_i128 * 100 + 6 * 110;
        assert_eq!(
            level(Distance(1), weighted, 10, 1, true, Exact).unwrap(),
            107
        );
        assert_eq!(level(Distance(1), 100, 1, 1, true, Exact).unwrap(), 101);
        let profit = Fraction {
            numerator: 1,
            denominator: 10,
        };
        assert_eq!(level(profit, weighted, 10, 1, true, Floor).unwrap(), 116);
        assert_eq!(level(profit, weighted, 10, 1, true, Ceiling).unwrap(), 117);
    }

    #[test]
    fn large_fraction_is_allowed_but_raw_and_rounded_levels_stay_positive() {
        let fraction = Fraction {
            numerator: 2,
            denominator: 1,
        };
        assert_eq!(level(fraction, 110, 1, 1, true, Exact).unwrap(), 330);
        assert_eq!(level(fraction, 110, 1, -1, false, Exact).unwrap(), 330);
        assert!(level(fraction, 110, 1, 1, false, Ceiling).is_err());
        assert!(level(fraction, 110, 1, -1, true, Ceiling).is_err());
        assert!(level(Distance(1), 1, 2, 1, false, Ceiling).is_err());
        let near_zero = Fraction {
            numerator: 9,
            denominator: 10,
        };
        assert!(level(near_zero, 1, 1, 1, false, Floor).is_err());
        assert_eq!(level(near_zero, 1, 1, 1, false, Ceiling).unwrap(), 1);
        let all = Fraction {
            numerator: 1,
            denominator: 1,
        };
        assert!(level(all, 1, 1, 1, false, Exact).is_err());
    }

    #[test]
    fn invalid_levels_anchors_sides_and_ratios_fail_closed() {
        let valid = Absolute(10);
        for side in [i8::MIN, -2, 0, 2, i8::MAX] {
            assert!(level(valid, 100, 1, side, true, Exact).is_err());
        }
        for (numerator, denominator) in [
            (0, 1),
            (-1, 1),
            (1, 0),
            (1, -1),
            (i128::MIN, 1),
            (1, i128::MIN),
        ] {
            assert!(level(valid, numerator, denominator, 1, true, Exact).is_err());
        }
        for value in [0, -1, i64::MIN] {
            assert!(level(Absolute(value), 100, 1, 1, true, Exact).is_err());
            assert!(level(Distance(value), 100, 1, 1, true, Exact).is_err());
        }
        for (numerator, denominator) in [
            (0, 1),
            (-1, 1),
            (1, 0),
            (1, -1),
            (i64::MIN, 1),
            (1, i64::MIN),
        ] {
            assert!(
                level(
                    Fraction {
                        numerator,
                        denominator
                    },
                    100,
                    1,
                    1,
                    true,
                    Exact
                )
                .is_err()
            );
        }
    }

    #[test]
    fn extreme_i128_and_count_overflows_are_checked_without_float_conversion() {
        assert_eq!(
            level(Distance(1), i128::MAX, i128::MAX, 1, true, Exact).unwrap(),
            2
        );
        let unreduced = Fraction {
            numerator: i64::MAX,
            denominator: i64::MAX,
        };
        assert_eq!(
            level(unreduced, i128::MAX, i128::MAX, 1, true, Exact).unwrap(),
            2
        );
        let half = Fraction {
            numerator: 1,
            denominator: 2,
        };
        assert_eq!(
            level(half, i128::MAX - 1, i128::MAX, 1, false, Ceiling).unwrap(),
            1
        );
        let double = Fraction {
            numerator: 1,
            denominator: 1,
        };
        assert_eq!(
            level(double, i128::MAX, i128::MAX - 1, 1, true, Floor).unwrap(),
            2
        );
        assert_eq!(
            level(Absolute(i64::MAX), i128::MAX, 1, 1, true, Exact).unwrap(),
            i64::MAX
        );
        let error = level(Distance(1), i128::MAX, 1, 1, true, Exact).unwrap_err();
        assert_eq!(error.code, "NUMERIC_OVERFLOW");
        assert_eq!(
            level(double, i128::MAX, 1, 1, true, Exact)
                .unwrap_err()
                .code,
            "NUMERIC_OVERFLOW"
        );
        let tiny = Fraction {
            numerator: 1,
            denominator: i64::MAX,
        };
        assert_eq!(
            level(tiny, 1, i128::MAX, 1, true, Ceiling)
                .unwrap_err()
                .code,
            "NUMERIC_OVERFLOW"
        );
        assert!(level(Distance(1), i128::from(i64::MAX), 1, 1, true, Exact).is_err());
    }

    #[test]
    fn public_ratio_rounder_reuses_all_signed_modes_and_symmetric_bounds() {
        for (mode, expected) in [(Floor, -2), (Ceiling, -1), (TowardZero, -1), (HalfEven, -2)] {
            assert_eq!(round_ratio_count(-3, 2, mode).unwrap(), expected);
        }
        assert_eq!(round_ratio_count(-5, 2, HalfEven).unwrap(), -2);
        assert_eq!(round_ratio_count(3, 2, Exact).unwrap_err().code, "OFF_GRID");
        assert_eq!(round_ratio_count(i128::MAX, i128::MAX, Exact).unwrap(), 1);
        assert_eq!(
            round_ratio_count(i128::from(i64::MIN), 1, Exact).unwrap(),
            i64::MIN
        );
        assert_eq!(
            round_ratio_count(i128::from(i64::MAX), 1, Exact).unwrap(),
            i64::MAX
        );
        for denominator in [0, -1, i128::MIN] {
            assert!(round_ratio_count(1, denominator, Floor).is_err());
        }
        assert_eq!(
            round_ratio_count(i128::MIN, 1, Floor).unwrap_err().code,
            "NUMERIC_OVERFLOW"
        );
        assert_eq!(
            round_ratio_count(i128::MAX, 1, Floor).unwrap_err().code,
            "NUMERIC_OVERFLOW"
        );
    }

    #[test]
    fn actual_seven_four_twenty_percent_targets_leave_runner_three() {
        assert_eq!(
            allocate(7, &[share(1, 5); 4]).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![1; 4],
                runner_lots: 3
            }
        );
        assert_eq!(
            allocate(10, &[share(1, 4); 4]).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![2; 4],
                runner_lots: 2
            }
        );
    }

    #[test]
    fn exact_total_share_above_one_rejects_even_when_floors_hide_excess() {
        let targets = [
            share(1, 2),
            share(500_000_000_000_000_001, 1_000_000_000_000_000_000),
        ];
        assert_eq!(allocate(7, &targets).unwrap_err().field, "shares");
        assert_eq!(
            allocate(1, &[share(1, 2); 2]).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![0, 0],
                runner_lots: 1
            }
        );
    }

    #[test]
    fn fixed_and_mixed_oversubscription_reject_without_clipping() {
        use QuantitySpecV1::FixedLots;
        assert_eq!(
            allocate(7, &[FixedLots(4), share(1, 2)]).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![4, 3],
                runner_lots: 0
            }
        );
        assert!(allocate(7, &[FixedLots(5), share(1, 2)]).is_err());
        assert!(allocate(7, &[FixedLots(8)]).is_err());
        assert!(allocate(7, &[FixedLots(4), FixedLots(4)]).is_err());
        assert!(allocate(i64::MAX, &[FixedLots(i64::MAX), FixedLots(1)]).is_err());
    }

    #[test]
    fn invalid_actual_counts_target_counts_and_share_ratios_reject() {
        for actual in [0, -1, i64::MIN] {
            assert!(allocate(actual, &[share(1, 1)]).is_err());
        }
        assert!(allocate(1, &[]).is_err());
        assert!(allocate(100, &[share(1, 100); 65]).is_err());
        for count in [0, -1, i64::MIN] {
            assert!(allocate(7, &[QuantitySpecV1::FixedLots(count)]).is_err());
        }
        for (numerator, denominator) in [
            (0, 1),
            (-1, 1),
            (1, 0),
            (1, -1),
            (2, 1),
            (i64::MIN, 1),
            (1, i64::MIN),
        ] {
            assert!(allocate(7, &[share(numerator, denominator)]).is_err());
        }
    }

    #[test]
    fn maximum_sixty_four_targets_and_int64_quantities_keep_exact_dust() {
        assert_eq!(
            allocate(64, &[share(1, 64); 64]).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![1; 64],
                runner_lots: 0
            }
        );
        assert_eq!(
            allocate(i64::MAX, &[share(1, 1)]).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![i64::MAX],
                runner_lots: 0
            }
        );
        assert_eq!(
            allocate(i64::MAX, &[share(1, 64); 64]).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![i64::MAX / 64; 64],
                runner_lots: 63
            }
        );
        assert_eq!(
            allocate(i64::MAX, &[share(i64::MAX, i64::MAX)]).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![i64::MAX],
                runner_lots: 0
            }
        );
        let targets: Vec<_> = (0..64)
            .map(|index| share(1, i64::MAX - index % 2))
            .collect();
        assert_eq!(
            allocate(1, &targets).unwrap(),
            TargetAllocationV1 {
                target_lots: vec![0; 64],
                runner_lots: 1
            }
        );
    }

    #[test]
    fn exact_share_accumulation_overflow_fails_closed() {
        let targets = [
            share(1, i64::MAX),
            share(1, i64::MAX - 1),
            share(1, i64::MAX - 2),
        ];
        assert_eq!(allocate(1, &targets).unwrap_err().code, "NUMERIC_OVERFLOW");
    }
}
