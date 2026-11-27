//! Distinct stream lifetimes; literal money is checked cold after completion.
use super::fixture::*;
use super::*;
use crate::session::owned_execution::{
    OwnedCommandPolicyV1, OwnedOrderRoleV1, OwnedProtectionPolicyV1,
};

pub fn funded_root() -> (FullSession, BarInputStreamV1) {
    root(
        single(&[[100.; 4]; 2], &[0.; 2]),
        0,
        2,
        ModeledPathV1::OHLC,
        false,
        vec![1.],
        vec![0.01],
        vec![1.],
        Some(vec![0., 1.]),
        1000.,
        0.005,
        None,
    )
}
pub fn funded_inputs() -> ChronologicalPreparationV1 {
    preparation(
        single(
            &[[100.; 4], [100.; 4], [110.; 4], [90.; 4], [120.; 4]],
            &[0., 0., 0.01, 0., 0.],
        ),
        0,
        5,
        ModeledPathV1::OHLC,
        false,
    )
}
pub fn funded_prefix(owner: &mut FullSession, stream: &mut BarInputStreamV1) {
    plain(owner, 1);
    step(owner, stream, 0, &[], OUTPUT_ALL);
    step(
        owner,
        stream,
        1,
        &[command(1, 0, SIDE_BUY, 2., Some(100.))],
        OUTPUT_ALL,
    );
}
pub fn funded_suffix(owner: &mut FullSession, stream: &mut BarInputStreamV1) {
    let receipt = owner
        .append_bar_inputs_v1(
            stream,
            &funded_inputs(),
            Some(Arc::from(vec![0., 1., 0., 1., 2.])),
            0,
        )
        .unwrap();
    record("admission.bin", &receipt);
    checkpoint(owner, stream, "admitted", b"c", b"m");
    step(owner, stream, 2, &[], OUTPUT_ALL);
    // The native fill counter remains authoritative when detail is omitted.
    step(owner, stream, 3, &[], 0);
    plain(owner, 2);
    step(
        owner,
        stream,
        4,
        &[command(2, 0, SIDE_SELL, 2., None)],
        OUTPUT_ALL,
    );
    owner.finalize_bar_inputs_v1(stream).unwrap();
    checkpoint(owner, stream, "terminal", b"c", b"m");
}

#[test]
#[ignore = "requires the retained native financial control roster"]
fn pending_partial_and_funding_across_append() {
    let (mut owner, mut stream) = funded_root();
    funded_prefix(&mut owner, &mut stream);
    funded_suffix(&mut owner, &mut stream);
    complete(&owner, &stream, "pending_partial_and_funding_across_append");
}

fn bracket(owner: &mut FullSession) -> Vec<Command> {
    let policy = OwnedProtectionPolicyV1 {
        take_profit_pct: Some(0.1),
        stop_loss_pct: None,
        adopt_inventory: false,
        allow_reversal: false,
        refill_after_partial_tp: false,
    };
    let entry = command(1, 0, SIDE_BUY, 1., Some(95.));
    let mut tp = command(2, 0, SIDE_SELL, 1., Some(1.));
    tp.0[5] = 1;
    tp.0[8] = 1;
    tp.0[9] = 1;
    tp.0[10] = 1;
    tp.0[11] = ACTIVATION_ON_PARENT_FIRST_FILL;
    owner
        .register_owned_commands_v1(
            2,
            vec![
                OwnedCommandPolicyV1 {
                    source_index: 1,
                    owner: 1,
                    role: OwnedOrderRoleV1::Entry,
                    close_group_on_flat: false,
                    exclusive_symbol: false,
                    protection: Some(policy.clone()),
                    target: None,
                },
                OwnedCommandPolicyV1 {
                    source_index: 2,
                    owner: 1,
                    role: OwnedOrderRoleV1::TakeProfit,
                    close_group_on_flat: true,
                    exclusive_symbol: false,
                    protection: Some(policy),
                    target: None,
                },
            ],
        )
        .unwrap();
    vec![entry, tp]
}
fn limit_tp(path: ModeledPathV1, label: &str) {
    let (mut owner, mut stream) = root(
        single(&[[100.; 4]; 2], &[0.; 2]),
        0,
        2,
        path,
        false,
        vec![1.],
        vec![0.01],
        vec![1.],
        Some(vec![0., 0.]),
        1000.,
        0.005,
        None,
    );
    let rows = bracket(&mut owner);
    step(&mut owner, &mut stream, 0, &[], OUTPUT_ALL);
    step(&mut owner, &mut stream, 1, &rows, OUTPUT_ALL);
    let preparation = preparation(
        single(
            &[[100.; 4], [100.; 4], [100., 110., 90., 100.], [105.; 4]],
            &[0.; 4],
        ),
        0,
        4,
        path,
        false,
    );
    let receipt = owner
        .append_bar_inputs_v1(
            &mut stream,
            &preparation,
            Some(Arc::from(vec![0., 0., 2., 2.])),
            0,
        )
        .unwrap();
    record("admission.bin", &receipt);
    checkpoint(&owner, &stream, "admitted", b"c", b"m");
    step(&mut owner, &mut stream, 2, &[], OUTPUT_ALL);
    step(&mut owner, &mut stream, 3, &[], OUTPUT_ALL);
    owner.finalize_bar_inputs_v1(&mut stream).unwrap();
    checkpoint(&owner, &stream, "terminal", b"c", b"m");
    complete(&owner, &stream, label);
}
#[test]
#[ignore = "requires the retained native financial control roster"]
fn ohlc_limit_entry_cannot_use_pre_entry_tp_extreme() {
    limit_tp(
        ModeledPathV1::OHLC,
        "ohlc_limit_entry_cannot_use_pre_entry_tp_extreme",
    );
}
#[test]
#[ignore = "requires the retained native financial control roster"]
fn olhc_limit_entry_then_tp_in_the_same_appended_bar() {
    limit_tp(
        ModeledPathV1::OLHC,
        "olhc_limit_entry_then_tp_in_the_same_appended_bar",
    );
}

#[test]
#[ignore = "requires the retained native financial control roster"]
fn residual_liquidation_and_funding_survive_append() {
    residual_liquidation(0.5);
}

#[test]
#[ignore = "requires the retained native financial control roster"]
fn first_crossing_liquidation_and_funding_survive_append() {
    residual_liquidation(0.05);
}

fn residual_liquidation(maintenance: f64) {
    let market = single(
        &[[100.; 4], [100.; 4], [100., 100., 80., 80.]],
        &[0., 0., 0.02],
    );
    let (mut owner, mut stream) = root(
        market,
        0,
        3,
        ModeledPathV1::OHLC,
        false,
        vec![1.],
        vec![0.01],
        vec![1.],
        Some(vec![0., 4., 1.]),
        80.,
        maintenance,
        Some(0.02),
    );
    plain(&mut owner, 1);
    step(&mut owner, &mut stream, 0, &[], OUTPUT_ALL);
    step(
        &mut owner,
        &mut stream,
        1,
        &[command(1, 0, SIDE_BUY, 4., None)],
        OUTPUT_ALL,
    );
    step(&mut owner, &mut stream, 2, &[], OUTPUT_ALL);
    let next = preparation(
        single(
            &[
                [100.; 4],
                [100.; 4],
                [100., 100., 80., 80.],
                [70.; 4],
                [60.; 4],
            ],
            &[0., 0., 0.02, 0.01, 0.],
        ),
        0,
        5,
        ModeledPathV1::OHLC,
        false,
    );
    let receipt = owner
        .append_bar_inputs_v1(
            &mut stream,
            &next,
            Some(Arc::from(vec![0., 4., 1., 1., 2.])),
            0,
        )
        .unwrap();
    record("admission.bin", &receipt);
    checkpoint(&owner, &stream, "admitted", b"c", b"m");
    step(&mut owner, &mut stream, 3, &[], OUTPUT_ALL);
    step(&mut owner, &mut stream, 4, &[], OUTPUT_ALL);
    owner.finalize_bar_inputs_v1(&mut stream).unwrap();
    checkpoint(&owner, &stream, "terminal", b"c", b"m");
    complete(
        &owner,
        &stream,
        "residual_liquidation_and_funding_survive_append",
    );
}

pub fn window_market(bars: usize) -> Arc<FullMarketData> {
    let all = [[999., 888.], [10., 50.], [10., 50.], [20., 40.], [20., 30.]];
    let flat = all[..bars].iter().flatten().copied().collect::<Vec<_>>();
    let mut rates = vec![0.; bars * 2];
    let mut mask = vec![false; bars];
    if bars > 3 {
        rates[6] = 0.5;
        rates[7] = 0.01;
        mask[3] = true;
    }
    Arc::new(
        FullMarketData::new(
            (1..=bars as i64).map(|v| v * 10).collect(),
            flat.clone(),
            flat.clone(),
            flat.clone(),
            flat,
            vec![0.; bars * 2],
            rates,
            mask,
            2,
        )
        .unwrap(),
    )
}
#[test]
#[ignore = "requires the retained native financial control roster"]
fn windowed_two_symbol_close_ingress_and_funding() {
    let (mut owner, mut stream) = root(
        window_market(3),
        1,
        3,
        ModeledPathV1::OLHC,
        true,
        vec![1., 2.],
        vec![0.01, 0.02],
        vec![1., 2.],
        Some(vec![0., 0., 0., 2.]),
        1000.,
        0.005,
        None,
    );
    plain(&mut owner, 1);
    step(&mut owner, &mut stream, 0, &[], OUTPUT_ALL);
    step(
        &mut owner,
        &mut stream,
        1,
        &[command(1, 1, SIDE_SELL, 2., None)],
        OUTPUT_ALL,
    );
    let next = preparation(window_market(5), 1, 5, ModeledPathV1::OLHC, true);
    let receipt = owner
        .append_bar_inputs_v1(
            &mut stream,
            &next,
            Some(Arc::from(vec![0., 0., 0., 2., 0., 0., 0., 2.])),
            0,
        )
        .unwrap();
    record("admission.bin", &receipt);
    checkpoint(&owner, &stream, "admitted", b"c", b"m");
    step(&mut owner, &mut stream, 2, &[], OUTPUT_ALL);
    plain(&mut owner, 2);
    step(
        &mut owner,
        &mut stream,
        3,
        &[command(2, 1, SIDE_BUY, 2., None)],
        OUTPUT_ALL,
    );
    owner.finalize_bar_inputs_v1(&mut stream).unwrap();
    checkpoint(&owner, &stream, "terminal", b"c", b"m");
    complete(
        &owner,
        &stream,
        "windowed_two_symbol_close_ingress_and_funding",
    );
}

#[test]
#[ignore = "requires the retained native financial control roster"]
fn finalized_inputs_preserve_open_inventory() {
    let (mut owner, mut stream) = root(
        single(&[[100.; 4]; 2], &[0.; 2]),
        0,
        2,
        ModeledPathV1::OLHC,
        false,
        vec![1.],
        vec![0.01],
        vec![1.],
        Some(vec![0., 1.]),
        1000.,
        0.005,
        None,
    );
    plain(&mut owner, 1);
    step(&mut owner, &mut stream, 0, &[], OUTPUT_ALL);
    step(
        &mut owner,
        &mut stream,
        1,
        &[command(1, 0, SIDE_BUY, 1., None)],
        OUTPUT_ALL,
    );
    owner.finalize_bar_inputs_v1(&mut stream).unwrap();
    checkpoint(&owner, &stream, "terminal", b"c", b"m");
    complete(&owner, &stream, "finalized_inputs_preserve_open_inventory");
}
