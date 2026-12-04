use super::*;

fn session() -> FullReactiveSessionCore {
    let market = Arc::new(
        FullMarketData::new(
            vec![1, 2, 3, 4],
            vec![100.0; 4],
            vec![100.0; 4],
            vec![100.0; 4],
            vec![100.0; 4],
            vec![1.0; 4],
            vec![0.0; 4],
            vec![false; 4],
            1,
        )
        .unwrap(),
    );
    FullReactiveSessionCore::wrap(
        FullSession::new(
            market,
            vec![1.0],
            vec![2.0],
            vec![0.0004],
            1000.0,
            0.005,
            0.0,
            false,
        )
        .unwrap(),
    )
}

#[test]
fn callback_window_fresh_seek_preserves_market_account_and_absolute_clock() {
    let mut core = session();
    core.begin_fresh_at(2).unwrap();
    assert_eq!(core.inner.next_bar(), 2);
    assert_eq!(core.inner.equity, 1000.0);
    assert_eq!(core.inner.market.timestamps_ns.as_ref(), &[1, 2, 3, 4]);
    assert_eq!(core.fill_cursor, 0);
    assert_eq!(core.total_fee, 0.0);
    core.inner.step_with_mask(2, &[], &[], &[], 0, 0).unwrap();
    assert_eq!(core.inner.next_bar(), 3);
    assert!(core.begin_fresh_at(1).is_err());
    assert_eq!(core.inner.next_bar(), 3);
}

#[test]
fn callback_window_out_of_range_is_atomic_and_reset_allows_fresh_seek() {
    let mut core = session();
    assert!(core.begin_fresh_at(4).is_err());
    assert_eq!(core.inner.next_bar(), 0);
    core.begin_fresh_at(1).unwrap();
    core.inner.step_with_mask(1, &[], &[], &[], 0, 0).unwrap();
    core.reset();
    core.begin_fresh_at(3).unwrap();
    assert_eq!(core.inner.next_bar(), 3);
    assert_eq!(core.inner.equity, 1000.0);
    assert_eq!(core.total_fee, 0.0);
    assert_eq!(core.last_positions, vec![0.0]);
}

fn funded_chronological_session() -> FullReactiveSessionCore {
    let market = Arc::new(
        FullMarketData::new(
            vec![1, 2, 3, 4],
            vec![100.0; 4],
            vec![100.0; 4],
            vec![100.0; 4],
            vec![100.0; 4],
            vec![1.0; 4],
            vec![0.01; 4],
            vec![false, false, true, true],
            1,
        )
        .unwrap(),
    );
    let mut inner = FullSession::new(
        market,
        vec![1.0],
        vec![2.0],
        vec![0.0004],
        1000.0,
        0.005,
        0.0,
        true,
    )
    .unwrap();
    inner
        .set_chronological_ohlc(
            quantbt_engine::ChronologicalOHLCV1::new(
                vec![0, 1, 2, 3],
                quantbt_engine::ModeledPathV1::OHLC,
            ),
            vec![0.0],
        )
        .unwrap();
    FullReactiveSessionCore::wrap(inner)
}

#[test]
fn fresh_chronological_opening_observation_emits_no_settlement_but_later_bar_still_does() {
    let mut core = funded_chronological_session();
    core.begin_fresh_at(2).unwrap();
    let first = core
        .inner
        .step_with_mask(2, &[], &[], &[], 0, full::OUTPUT_ALL)
        .unwrap();
    assert_eq!(
        (first.equity, first.funding, first.event_count),
        (1000.0, 0.0, 0)
    );
    assert!(core.inner.chronological_records().is_empty());
    core.inner
        .step_with_mask(3, &[], &[], &[], 0, full::OUTPUT_ALL)
        .unwrap();
    assert!(
        core.inner
            .chronological_records()
            .iter()
            .any(|record| matches!(
                record,
                quantbt_engine::session::chronology::ChronologyRecordV1::Funding { .. }
            ))
    );
}

#[test]
fn fresh_chronological_reset_reseals_its_new_opening_observation() {
    let mut core = funded_chronological_session();
    core.begin_fresh_at(2).unwrap();
    core.inner
        .step_with_mask(2, &[], &[], &[], 0, full::OUTPUT_ALL)
        .unwrap();
    core.reset();
    core.begin_fresh_at(3).unwrap();
    core.inner
        .step_with_mask(3, &[], &[], &[], 0, full::OUTPUT_ALL)
        .unwrap();
    assert!(core.inner.chronological_records().is_empty());
    assert_eq!(core.inner.equity, 1000.0);
}
