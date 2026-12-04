//! Pure preparation witnesses and configuration guards; no bars are executed.

use super::chronology::{ChronologicalOHLCV1, ModeledPathV1};
use super::{
    ChronologicalPreparationV1, FullMarketData, FullSession, validate_chronological_preparation_v1,
};
use std::sync::Arc;

const ALIGNMENT_ERROR: &str =
    "chronology requires aligned opening clocks and finite minimum notionals";
const CLOCK_ERROR: &str = "chronology opening/closing intervals overlap or are invalid";
const MARKET_ERROR: &str = "chronology requires finite positive OHLC envelopes and funding";

fn market() -> FullMarketData {
    let opens: Vec<f64> = (0..12).map(|index| 100.0 + index as f64).collect();
    FullMarketData::new(
        vec![10, 20, 30, 40, 50, 60],
        opens.clone(),
        opens.iter().map(|price| price + 4.0).collect(),
        opens.iter().map(|price| price - 4.0).collect(),
        opens.iter().map(|price| price + 2.0).collect(),
        vec![0.0; 12],
        vec![0.0; 12],
        vec![false; 6],
        2,
    )
    .unwrap()
}

fn profile() -> ChronologicalOHLCV1 {
    ChronologicalOHLCV1::new(vec![0, 10, 20, 30, 40, 50], ModeledPathV1::OHLC)
}

#[test]
fn chronology_clock_windows_are_local_nested_and_share_storage() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let source = ChronologicalOHLCV1::new(vec![0, 10, 20, 30, 40, 50], path);
        let window = source.window(1, 6).unwrap();
        let nested = window.window(1, 4).unwrap();
        let prefix = nested.window(0, 2).unwrap();
        assert_eq!(source.opening_ns(), &[0, 10, 20, 30, 40, 50]);
        assert_eq!(window.opening_ns(), &[10, 20, 30, 40, 50]);
        assert_eq!(nested.opening_ns(), &[20, 30, 40]);
        assert_eq!(prefix.opening_ns(), &[20, 30]);
        assert_eq!(nested.path(), path);
        assert!(std::ptr::eq(
            window.opening_ns(),
            &source.opening_ns()[1..6]
        ));
        assert!(std::ptr::eq(
            nested.opening_ns(),
            &source.opening_ns()[2..5]
        ));
        assert!(std::ptr::eq(
            prefix.opening_ns(),
            &source.opening_ns()[2..4]
        ));
        assert!(std::ptr::eq(
            nested.clone().opening_ns(),
            nested.opening_ns()
        ));
        drop(source);
        drop(window);
        assert_eq!(nested.opening_ns(), &[20, 30, 40]);
        assert_eq!(prefix.opening_ns(), &[20, 30]);
    }
}

#[test]
fn chronology_clock_equality_uses_only_visible_clocks_and_path() {
    let local = ChronologicalOHLCV1::new(vec![20, 30, 40], ModeledPathV1::OHLC);
    let nested = profile().window(1, 6).unwrap().window(1, 4).unwrap();
    let hidden =
        ChronologicalOHLCV1::new(vec![i64::MIN, 20, 30, 40, i64::MAX], ModeledPathV1::OHLC)
            .window(1, 4)
            .unwrap();
    assert_eq!(local, nested);
    assert_eq!(nested, hidden);
    assert_eq!(local, hidden);
    assert_eq!(format!("{local:?}"), format!("{hidden:?}"));
    assert_ne!(
        local,
        ChronologicalOHLCV1::new(vec![20, 31, 40], ModeledPathV1::OHLC)
    );
    assert_ne!(
        local,
        ChronologicalOHLCV1::new(vec![20, 30, 40], ModeledPathV1::OLHC)
    );
    assert_ne!(local, nested.window(0, 2).unwrap());
}

#[test]
fn chronology_clock_windows_reject_empty_reversed_and_outside_local_ranges() {
    let source = profile();
    let window = source.window(2, 5).unwrap();
    for (start, end) in [
        (0, 0),
        (1, 1),
        (2, 1),
        (0, 4),
        (3, 4),
        (usize::MAX, usize::MAX),
        (1, usize::MAX),
    ] {
        assert!(window.window(start, end).is_err(), "range {start}..{end}");
    }
    assert_eq!(window.window(0, 3).unwrap(), window);
    let empty = ChronologicalOHLCV1::new(Vec::new(), ModeledPathV1::OHLC);
    assert!(empty.opening_ns().is_empty());
    assert!(empty.window(0, 0).is_err());
    assert!(empty.window(0, 1).is_err());
}

#[test]
fn chronology_preparation_pairs_nested_profile_with_absolute_market_offset() {
    let market = market();
    let local = profile().window(1, 6).unwrap().window(1, 4).unwrap();
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let local = ChronologicalOHLCV1::new(vec![0, 10, 20, 30, 40, 50], path)
            .window(1, 6)
            .unwrap()
            .window(1, 4)
            .unwrap();
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0, 5.0], 0.25),
            Ok(())
        );
    }
    assert_eq!(
        validate_chronological_preparation_v1(&market, 1, 4, &local, &[0.0; 2], 0.0),
        Err(CLOCK_ERROR.to_owned())
    );
    for wrong in [profile(), local.window(0, 2).unwrap()] {
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &wrong, &[0.0; 2], 0.0),
            Err(ALIGNMENT_ERROR.to_owned())
        );
    }
}

#[test]
fn chronology_preparation_ignores_values_and_clocks_outside_view() {
    let mut market = market();
    let local = ChronologicalOHLCV1::new(
        vec![i64::MIN, i64::MAX, 20, 30, 40, i64::MIN],
        ModeledPathV1::OHLC,
    )
    .window(1, 6)
    .unwrap()
    .window(1, 4)
    .unwrap();
    assert_eq!(
        validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
        Ok(())
    );
    for bar in [0, 1, 5] {
        market.timestamps_ns[bar] = i64::MAX;
        for symbol in 0..2 {
            let index = bar * 2 + symbol;
            market.opens[index] = f64::NAN;
            market.highs[index] = f64::NEG_INFINITY;
            market.lows[index] = f64::INFINITY;
            market.closes[index] = -1.0;
            market.funding[index] = f64::NAN;
        }
    }
    assert_eq!(
        validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
        Ok(())
    );
    let preparation =
        ChronologicalPreparationV1::new(Arc::new(market), 2, 5, local, vec![0.0; 2], 0.0).unwrap();
    assert_eq!(preparation.window(1, 3).unwrap().market_range(), (3, 5));
}

#[test]
fn chronology_preparation_rejects_invalid_market_ranges_without_indexing() {
    let market = market();
    for (start, end) in [
        (0, 0),
        (2, 2),
        (3, 2),
        (0, 7),
        (6, 7),
        (usize::MAX, usize::MAX),
        (1, usize::MAX),
        (usize::MAX, 0),
    ] {
        assert_eq!(
            validate_chronological_preparation_v1(&market, start, end, &profile(), &[0.0; 2], 0.0),
            Err("chronology market range is outside source tape".to_owned()),
            "range {start}..{end}"
        );
    }
}

#[test]
fn chronology_preparation_rejects_public_market_shape_corruption_and_overflow() {
    let local = profile().window(2, 5).unwrap();
    for field in 0..8 {
        let mut market = market();
        match field {
            0 => market.timestamps_ns = Vec::new().into_boxed_slice(),
            1 => market.opens = Vec::new().into_boxed_slice(),
            2 => market.highs = Vec::new().into_boxed_slice(),
            3 => market.lows = Vec::new().into_boxed_slice(),
            4 => market.closes = Vec::new().into_boxed_slice(),
            5 => market.volumes = Vec::new().into_boxed_slice(),
            6 => market.funding = Vec::new().into_boxed_slice(),
            7 => market.funding_mask = Vec::new().into_boxed_slice(),
            _ => unreachable!(),
        }
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
            Err("full market arrays have inconsistent shapes".to_owned()),
            "field {field}"
        );
    }
    for (bars, symbols) in [(0, 2), (7, 2), (6, 0), (6, usize::MAX), (usize::MAX, 2)] {
        let mut market = market();
        market.n_bars = bars;
        market.n_symbols = symbols;
        assert!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0).is_err(),
            "dimensions {bars} x {symbols}"
        );
    }
}

#[test]
fn chronology_preparation_rejects_interior_opening_clock_mutations() {
    let market = market();
    for opening in [i64::MIN, 29, 40, 41, i64::MAX] {
        let local = ChronologicalOHLCV1::new(vec![20, opening, 40], ModeledPathV1::OHLC);
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
            Err(CLOCK_ERROR.to_owned()),
            "interior opening {opening}"
        );
    }
}

#[test]
fn chronology_preparation_rejects_interior_closing_clock_mutations() {
    let local = profile().window(2, 5).unwrap();
    for closing in [i64::MIN, 29, 30, 50, i64::MAX] {
        let mut market = market();
        market.timestamps_ns[3] = closing;
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
            Err(CLOCK_ERROR.to_owned()),
            "interior closing {closing}"
        );
    }
}

#[test]
fn chronology_preparation_accepts_adjacent_gapped_and_extreme_clock_intervals() {
    let market = market();
    for openings in [vec![20, 30, 40], vec![21, 31, 41]] {
        let local = ChronologicalOHLCV1::new(openings, ModeledPathV1::OHLC);
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
            Ok(())
        );
    }
    let extremes = FullMarketData::new(
        vec![i64::MIN + 2, i64::MAX],
        vec![1.0; 2],
        vec![1.0; 2],
        vec![1.0; 2],
        vec![1.0; 2],
        vec![0.0; 2],
        vec![0.0; 2],
        vec![false; 2],
        1,
    )
    .unwrap();
    let local = ChronologicalOHLCV1::new(vec![i64::MIN + 1, i64::MAX - 1], ModeledPathV1::OLHC);
    assert_eq!(
        validate_chronological_preparation_v1(&extremes, 0, 2, &local, &[0.0], 0.0),
        Ok(())
    );
}

#[test]
fn chronology_preparation_rejects_nonpositive_and_nonfinite_interior_ohlc() {
    let local = profile().window(2, 5).unwrap();
    for field in 0..4 {
        for value in [
            f64::NAN,
            f64::INFINITY,
            f64::NEG_INFINITY,
            0.0,
            -0.0,
            -f64::MIN_POSITIVE,
        ] {
            let mut market = market();
            let prices = match field {
                0 => &mut market.opens,
                1 => &mut market.highs,
                2 => &mut market.lows,
                3 => &mut market.closes,
                _ => unreachable!(),
            };
            // Source row 3, symbol 1 is the second row of market range 2..5.
            prices[7] = value;
            assert_eq!(
                validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
                Err(MARKET_ERROR.to_owned()),
                "field {field}, value {value}"
            );
        }
    }
}

#[test]
fn chronology_preparation_enforces_exact_interior_ohlc_envelopes() {
    let local = profile().window(2, 5).unwrap();
    // Source cell 7 has O=107, H=111, L=103, C=109.
    for (field, value) in [
        (0, 112.0),
        (1, 106.0),
        (1, 108.0),
        (1, f64::from_bits(109.0_f64.to_bits() - 1)),
        (2, 108.0),
        (2, 112.0),
        (2, f64::from_bits(107.0_f64.to_bits() + 1)),
        (3, 112.0),
        (3, 102.0),
    ] {
        let mut market = market();
        let prices = match field {
            0 => &mut market.opens,
            1 => &mut market.highs,
            2 => &mut market.lows,
            3 => &mut market.closes,
            _ => unreachable!(),
        };
        prices[7] = value;
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
            Err(MARKET_ERROR.to_owned()),
            "field {field}, value {value}"
        );
    }
    let mut market = market();
    market.opens[7] = 100.0;
    market.highs[7] = 100.0;
    market.lows[7] = 100.0;
    market.closes[7] = 100.0;
    market.volumes[7] = f64::NAN;
    assert_eq!(
        validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
        Ok(())
    );
}

#[test]
fn chronology_preparation_checks_interior_funding_even_without_settlement() {
    let local = profile().window(2, 5).unwrap();
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let mut market = market();
        market.funding[7] = value;
        assert!(!market.funding_mask[3]);
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
            Err(MARKET_ERROR.to_owned())
        );
    }
    for value in [-f64::MAX, -0.1, 0.0, f64::MAX] {
        let mut market = market();
        market.funding[7] = value;
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], 0.0),
            Ok(())
        );
    }
}

#[test]
fn chronology_preparation_requires_aligned_finite_nonnegative_minima() {
    let market = market();
    let local = profile().window(2, 5).unwrap();
    for minima in [vec![], vec![0.0], vec![0.0; 3]] {
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &minima, 0.0),
            Err(ALIGNMENT_ERROR.to_owned())
        );
    }
    for value in [
        f64::NAN,
        f64::INFINITY,
        f64::NEG_INFINITY,
        -f64::MIN_POSITIVE,
    ] {
        for symbol in 0..2 {
            let mut minima = [0.0; 2];
            minima[symbol] = value;
            assert_eq!(
                validate_chronological_preparation_v1(&market, 2, 5, &local, &minima, 0.0),
                Err(ALIGNMENT_ERROR.to_owned())
            );
        }
    }
    assert_eq!(
        validate_chronological_preparation_v1(&market, 2, 5, &local, &[-0.0, f64::MAX], 0.0),
        Ok(())
    );
}

#[test]
fn chronology_preparation_preserves_exact_slippage_bounds() {
    let market = market();
    let local = profile().window(2, 5).unwrap();
    for slippage in [0.0, -0.0, 0.25, f64::from_bits(1.0_f64.to_bits() - 1)] {
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], slippage),
            Ok(())
        );
    }
    for slippage in [
        f64::NAN,
        f64::INFINITY,
        f64::NEG_INFINITY,
        -f64::MIN_POSITIVE,
    ] {
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], slippage),
            Err("execution cost model contains an invalid non-negative value".to_owned())
        );
    }
    for slippage in [1.0, f64::from_bits(1.0_f64.to_bits() + 1), f64::MAX] {
        assert_eq!(
            validate_chronological_preparation_v1(&market, 2, 5, &local, &[0.0; 2], slippage),
            Err(
                "chronology requires a pristine session and the declared full-quantity cost model"
                    .to_owned()
            )
        );
    }
}

#[test]
fn chronology_preparation_handle_retains_validated_immutable_sources() {
    let market = Arc::new(market());
    let profile = profile();
    let preparation = ChronologicalPreparationV1::new(
        Arc::clone(&market),
        0,
        6,
        profile.clone(),
        vec![0.0, 5.0],
        0.25,
    )
    .unwrap();
    assert!(Arc::ptr_eq(preparation.market(), &market));
    assert_eq!(preparation.market_range(), (0, 6));
    assert_eq!(preparation.profile(), &profile);
    assert!(std::ptr::eq(
        preparation.profile().opening_ns(),
        profile.opening_ns()
    ));
    assert_eq!(preparation.minimum_notionals(), &[0.0, 5.0]);
    assert_eq!(preparation.slippage(), 0.25);
    let cloned = preparation.clone();
    assert!(Arc::ptr_eq(preparation.market(), cloned.market()));
    assert!(std::ptr::eq(preparation.profile(), cloned.profile()));
    assert!(std::ptr::eq(
        preparation.minimum_notionals(),
        cloned.minimum_notionals()
    ));
    drop(market);
    drop(profile);
    drop(preparation);
    assert_eq!(cloned.profile().opening_ns(), &[0, 10, 20, 30, 40, 50]);
    assert_eq!(cloned.market().closes[0], 102.0);
}

#[test]
fn chronology_preparation_handle_windows_share_sources_and_keep_absolute_ranges() {
    let market = Arc::new(market());
    let preparation = ChronologicalPreparationV1::new(
        Arc::clone(&market),
        1,
        6,
        profile().window(1, 6).unwrap(),
        vec![0.0, 5.0],
        0.25,
    )
    .unwrap();
    let window = preparation.window(1, 5).unwrap();
    let nested = window.window(1, 3).unwrap();
    assert_eq!(preparation.market_range(), (1, 6));
    assert_eq!(window.market_range(), (2, 6));
    assert_eq!(nested.market_range(), (3, 5));
    assert_eq!(nested.profile().opening_ns(), &[30, 40]);
    assert_eq!(nested.profile().path(), ModeledPathV1::OHLC);
    assert_eq!(nested.slippage(), 0.25);
    assert!(Arc::ptr_eq(nested.market(), &market));
    assert!(std::ptr::eq(
        nested.profile().opening_ns(),
        &preparation.profile().opening_ns()[2..4]
    ));
    assert!(std::ptr::eq(
        nested.minimum_notionals(),
        preparation.minimum_notionals()
    ));
    assert_eq!(
        validate_chronological_preparation_v1(
            nested.market(),
            3,
            5,
            nested.profile(),
            nested.minimum_notionals(),
            nested.slippage(),
        ),
        Ok(())
    );
    for (start, end) in [
        (0, 0),
        (1, 1),
        (2, 1),
        (0, 3),
        (1, usize::MAX),
        (usize::MAX, 1),
    ] {
        assert!(nested.window(start, end).is_err(), "range {start}..{end}");
    }
    assert_eq!(nested.window(0, 2).unwrap().market_range(), (3, 5));
}

#[test]
fn chronology_preparation_handle_cannot_be_invalidated_by_source_copy_on_write() {
    let mut source = Arc::new(market());
    let preparation = ChronologicalPreparationV1::new(
        Arc::clone(&source),
        2,
        5,
        profile().window(2, 5).unwrap(),
        vec![0.0; 2],
        0.0,
    )
    .unwrap();
    assert!(Arc::get_mut(&mut source).is_none());
    let changed = Arc::make_mut(&mut source);
    changed.closes[7] = f64::NAN;
    changed.timestamps_ns[3] = i64::MIN;
    assert!(!Arc::ptr_eq(&source, preparation.market()));
    assert_eq!(preparation.market().closes[7], 109.0);
    assert_eq!(preparation.market().timestamps_ns[3], 40);
    let nested = preparation.window(1, 3).unwrap();
    assert_eq!(nested.market_range(), (3, 5));
    assert_eq!(nested.profile().opening_ns(), &[30, 40]);
    assert!(
        validate_chronological_preparation_v1(
            &source,
            2,
            5,
            preparation.profile(),
            preparation.minimum_notionals(),
            preparation.slippage(),
        )
        .is_err()
    );
    assert_eq!(
        validate_chronological_preparation_v1(
            nested.market(),
            3,
            5,
            nested.profile(),
            nested.minimum_notionals(),
            nested.slippage(),
        ),
        Ok(())
    );
}

#[test]
fn chronology_preparation_handle_constructor_rejects_unvalidated_inputs() {
    let local = profile().window(2, 5).unwrap();
    let market = Arc::new(market());
    assert!(
        ChronologicalPreparationV1::new(
            Arc::clone(&market),
            2,
            5,
            local.clone(),
            vec![f64::NAN; 2],
            0.0,
        )
        .is_err()
    );
    assert!(
        ChronologicalPreparationV1::new(
            Arc::clone(&market),
            2,
            5,
            local.clone(),
            vec![0.0; 2],
            1.0,
        )
        .is_err()
    );
    assert!(
        ChronologicalPreparationV1::new(
            Arc::clone(&market),
            2,
            usize::MAX,
            local.clone(),
            vec![0.0; 2],
            0.0,
        )
        .is_err()
    );
    assert!(
        ChronologicalPreparationV1::new(
            market,
            2,
            5,
            local.window(0, 2).unwrap(),
            vec![0.0; 2],
            0.0,
        )
        .is_err()
    );
}

fn session(market: Arc<FullMarketData>, start: usize, end: usize, slippage: f64) -> FullSession {
    FullSession::new_window(
        market,
        start,
        end,
        vec![1.0; 2],
        vec![2.0; 2],
        vec![0.0; 2],
        1000.0,
        0.005,
        slippage,
        true,
    )
    .unwrap()
}

#[test]
fn chronology_prepared_setter_rejects_owner_range_and_slippage_mismatches() {
    let market = Arc::new(market());
    let preparation = ChronologicalPreparationV1::new(
        Arc::clone(&market),
        2,
        5,
        profile().window(2, 5).unwrap(),
        vec![0.0; 2],
        0.25,
    )
    .unwrap();
    let other_owner = Arc::new((*market).clone());
    for mut owner in [
        session(other_owner, 2, 5, 0.25),
        session(Arc::clone(&market), 1, 4, 0.25),
        session(Arc::clone(&market), 2, 5, 0.125),
    ] {
        assert_eq!(
            owner.set_prepared_chronological_ohlc(&preparation),
            Err(
                "prepared chronology requires the same market owner, range, and slippage"
                    .to_owned()
            )
        );
        assert!(owner.chronological_profile().is_none());
        assert_eq!(owner.equity, 1000.0);
        assert_eq!(owner.positions.as_slice(), &[0.0; 2]);
        assert_eq!(
            owner.event_contract_code,
            super::CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE
        );
    }
    let zero_slippage = ChronologicalPreparationV1::new(
        Arc::clone(&market),
        2,
        5,
        profile().window(2, 5).unwrap(),
        vec![0.0; 2],
        0.0,
    )
    .unwrap();
    let mut negative_zero = session(market, 2, 5, -0.0);
    assert!(
        negative_zero
            .set_prepared_chronological_ohlc(&zero_slippage)
            .is_err()
    );
    assert!(negative_zero.chronological_profile().is_none());
}

#[test]
fn chronology_prepared_and_legacy_setters_preserve_pristine_guards() {
    let market = Arc::new(market());
    let preparation = ChronologicalPreparationV1::new(
        Arc::clone(&market),
        2,
        5,
        profile().window(2, 5).unwrap(),
        vec![0.0; 2],
        0.0,
    )
    .unwrap();
    for prepared in [false, true] {
        for condition in 0..4 {
            let mut owner = session(Arc::clone(&market), 2, 5, 0.0);
            match condition {
                0 => owner.last_bar = Some(0),
                1 => owner.positions[0] = 1.0,
                2 => owner.equity = 999.0,
                3 => {
                    owner.execution_model = super::ExecutionModelPlanV1::Cost(
                        crate::execution_model::CostModelV1::legacy(0.0).unwrap(),
                    );
                }
                _ => unreachable!(),
            }
            let result = if prepared {
                owner.set_prepared_chronological_ohlc(&preparation)
            } else {
                owner.set_chronological_ohlc(
                    preparation.profile().clone(),
                    preparation.minimum_notionals().to_vec(),
                )
            };
            assert_eq!(
                result,
                Err(
                    "chronology requires a pristine session and the declared full-quantity cost model"
                        .to_owned()
                )
            );
            assert!(owner.chronological_profile().is_none());
        }
    }
    let mut owner = session(market, 2, 5, 0.0);
    owner.set_prepared_chronological_ohlc(&preparation).unwrap();
    assert!(std::ptr::eq(
        owner.chronological_profile().unwrap(),
        preparation.profile()
    ));
    assert!(std::ptr::eq(
        owner.chronological_minimum_notionals().unwrap(),
        preparation.minimum_notionals()
    ));
    assert_eq!(owner.valuation_price(0, 0), 106.0);
    assert_eq!(owner.valuation_price(0, 1), 107.0);
    assert!(owner.set_prepared_chronological_ohlc(&preparation).is_err());
    assert_eq!(owner.chronological_profile(), Some(preparation.profile()));
}
