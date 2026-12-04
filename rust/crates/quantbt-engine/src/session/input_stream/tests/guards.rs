//! Structural refusals retain complete before/after owner bytes.
use super::fixture::*;
use super::producers::{funded_root, window_market};
use super::*;

fn rejected(
    owner: &mut FullSession,
    stream: &mut BarInputStreamV1,
    name: &str,
    prepared: ChronologicalPreparationV1,
    capacity: Option<Arc<[f64]>>,
    expected: u64,
) {
    let before = checkpoint(owner, stream, &format!("{name}-before"), b"c", b"m");
    let result = owner.append_bar_inputs_v1(stream, &prepared, capacity, expected);
    record(&format!("{name}-result.bin"), &result);
    let after = checkpoint(owner, stream, &format!("{name}-after"), b"c", b"m");
    assert!(result.is_err(), "{name}");
    assert_eq!(before, after, "{name}");
}
#[test]
#[ignore = "requires the retained native financial control roster"]
fn complete_input_admission_refusals_and_retry_are_atomic() {
    let (mut owner, mut stream) = funded_root();
    let next = || {
        preparation(
            single(&[[100.; 4]; 3], &[0.; 3]),
            0,
            3,
            ModeledPathV1::OHLC,
            false,
        )
    };
    let cap = || Some(Arc::from(vec![0., 1., 1.]));
    rejected(
        &mut owner,
        &mut stream,
        "changed-market-prefix",
        preparation(
            single(&[[101.; 4], [100.; 4], [100.; 4]], &[0.; 3]),
            0,
            3,
            ModeledPathV1::OHLC,
            false,
        ),
        cap(),
        0,
    );
    let market = single(&[[100.; 4]; 3], &[0.; 3]);
    let calendar = ChronologicalOHLCV1::new(vec![0, 11, 20], ModeledPathV1::OHLC);
    rejected(
        &mut owner,
        &mut stream,
        "changed-calendar-prefix",
        ChronologicalPreparationV1::new(market, 0, 3, calendar, vec![0.], 0.).unwrap(),
        cap(),
        0,
    );
    rejected(
        &mut owner,
        &mut stream,
        "changed-path",
        preparation(
            single(&[[100.; 4]; 3], &[0.; 3]),
            0,
            3,
            ModeledPathV1::OLHC,
            false,
        ),
        cap(),
        0,
    );
    rejected(
        &mut owner,
        &mut stream,
        "changed-ingress",
        preparation(
            single(&[[100.; 4]; 3], &[0.; 3]),
            0,
            3,
            ModeledPathV1::OHLC,
            true,
        ),
        cap(),
        0,
    );
    rejected(
        &mut owner,
        &mut stream,
        "changed-capacity-prefix",
        next(),
        Some(Arc::from(vec![0., 2., 1.])),
        0,
    );
    rejected(
        &mut owner,
        &mut stream,
        "negative-capacity",
        next(),
        Some(Arc::from(vec![0., 1., -1.])),
        0,
    );
    rejected(&mut owner, &mut stream, "capacity-mode", next(), None, 0);
    rejected(
        &mut owner,
        &mut stream,
        "changed-symbols",
        preparation(window_market(3), 0, 3, ModeledPathV1::OHLC, false),
        cap(),
        0,
    );
    rejected(
        &mut owner,
        &mut stream,
        "changed-start",
        preparation(
            single(&[[100.; 4]; 3], &[0.; 3]),
            1,
            3,
            ModeledPathV1::OHLC,
            false,
        ),
        cap(),
        0,
    );
    rejected(
        &mut owner,
        &mut stream,
        "shrunk-prefix",
        preparation(
            single(&[[100.; 4]; 1], &[0.]),
            0,
            1,
            ModeledPathV1::OHLC,
            false,
        ),
        Some(Arc::from(vec![0.])),
        0,
    );
    let before = checkpoint(&owner, &stream, "nonfinite-preparation-before", b"c", b"m");
    let invalid_preparation = ChronologicalPreparationV1::new(
        single(&[[100.; 4]; 3], &[0., 0., f64::NAN]),
        0,
        3,
        ChronologicalOHLCV1::new(vec![0, 10, 20], ModeledPathV1::OHLC),
        vec![0.],
        0.,
    );
    record(
        "nonfinite-preparation-result.bin",
        &invalid_preparation
            .as_ref()
            .map(|_| ())
            .map_err(|v| v.to_string()),
    );
    let after = checkpoint(&owner, &stream, "nonfinite-preparation-after", b"c", b"m");
    assert!(invalid_preparation.is_err());
    assert_eq!(before, after);
    rejected(
        &mut owner,
        &mut stream,
        "wrong-generation",
        next(),
        cap(),
        9,
    );
    let identical = preparation(Arc::clone(&owner.market), 0, 2, ModeledPathV1::OHLC, false);
    rejected(
        &mut owner,
        &mut stream,
        "no-new-input",
        identical,
        Some(Arc::from(vec![0., 1.])),
        0,
    );
    let accepted = owner
        .append_bar_inputs_v1(&mut stream, &next(), cap(), 0)
        .unwrap();
    record("admission.bin", &accepted);
    let before = checkpoint(&owner, &stream, "retry-before", b"c", b"m");
    let retry = owner
        .append_bar_inputs_v1(&mut stream, &next(), cap(), 0)
        .unwrap();
    record("retry.bin", &retry);
    let after = checkpoint(&owner, &stream, "retry-after", b"c", b"m");
    assert_eq!(before, after);
    assert_eq!(accepted, retry);
    let before = checkpoint(
        &owner,
        &stream,
        "incomplete-finalization-before",
        b"c",
        b"m",
    );
    let result = owner.finalize_bar_inputs_v1(&mut stream);
    record("incomplete-finalization.bin", &result);
    let after = checkpoint(&owner, &stream, "incomplete-finalization-after", b"c", b"m");
    assert!(result.is_err());
    assert_eq!(before, after);
    for bar in 0..3 {
        step(&mut owner, &mut stream, bar, &[], OUTPUT_ALL);
    }
    owner.finalize_bar_inputs_v1(&mut stream).unwrap();
    checkpoint(&owner, &stream, "terminal", b"c", b"m");
    let before = checkpoint(&owner, &stream, "finalized-retry-before", b"c", b"m");
    assert_eq!(
        accepted,
        owner
            .append_bar_inputs_v1(&mut stream, &next(), cap(), 0)
            .unwrap()
    );
    let after = checkpoint(&owner, &stream, "finalized-retry-after", b"c", b"m");
    assert_eq!(before, after);
    rejected(
        &mut owner,
        &mut stream,
        "finalized-new-input",
        preparation(
            single(&[[100.; 4]; 4], &[0.; 4]),
            0,
            4,
            ModeledPathV1::OHLC,
            false,
        ),
        Some(Arc::from(vec![0., 1., 1., 1.])),
        1,
    );
    complete(
        &owner,
        &stream,
        "complete_input_admission_refusals_and_retry_are_atomic",
    );
}

#[test]
#[ignore = "requires the retained native financial control roster"]
fn full_caller_metadata_bounds_and_fresh_authority_without_fills() {
    let (mut source, source_stream) = funded_root();
    let caller = vec![b'C'; 1_048_576];
    let metadata = vec![b'M'; 4_194_304];
    let bytes = checkpoint(&source, &source_stream, "full-budgets", &caller, &metadata);
    assert!(CallerStateV1::new(CALLER_SCHEMA.into(), vec![0; 1_048_577]).is_err());
    let before = checkpoint(
        &source,
        &source_stream,
        "metadata-rejection-before",
        b"c",
        b"m",
    );
    let rejected = source.checkpoint_bar_input_stream_v1(
        &source_stream,
        OWNER_SCHEMA,
        &vec![0; 4_194_305],
        CallerStateV1::new(CALLER_SCHEMA.into(), b"c".to_vec()).unwrap(),
    );
    record(
        "metadata-rejection.bin",
        &rejected.as_ref().map(|_| ()).map_err(|v| v.to_string()),
    );
    let after = checkpoint(
        &source,
        &source_stream,
        "metadata-rejection-after",
        b"c",
        b"m",
    );
    assert!(rejected.is_err());
    assert_eq!(before, after);
    assert!(
        source
            .checkpoint_session(CallerStateV1::new(CALLER_SCHEMA.into(), vec![]).unwrap())
            .is_err()
    );
    assert!(source.decode_durable_checkpoint(&bytes).is_err());
    let (mut target, root) = funded_root();
    let before = checkpoint(&target, &root, "bad-packet-before", b"c", b"m");
    let mut broken = bytes.clone();
    broken[60] ^= 1;
    assert!(
        target
            .decode_bar_input_stream_checkpoint_v1(
                &root,
                &broken,
                digest(&bytes),
                OWNER_SCHEMA,
                CALLER_SCHEMA
            )
            .is_err()
    );
    let after = checkpoint(&target, &root, "bad-packet-after", b"c", b"m");
    assert_eq!(before, after);
    let decoded = target
        .decode_bar_input_stream_checkpoint_v1(
            &root,
            &bytes,
            digest(&bytes),
            OWNER_SCHEMA,
            CALLER_SCHEMA,
        )
        .unwrap();
    record(
        "decoded-budget-lengths.bin",
        &(
            decoded.owner_metadata().len(),
            decoded.caller_state().bytes().len(),
        ),
    );
    assert_eq!(decoded.owner_metadata(), metadata);
    assert_eq!(decoded.caller_state().bytes(), caller);
    let (restored, stream) = target
        .restore_bar_input_stream_checkpoint_v1(&root, decoded, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap();
    checkpoint(&target, &stream, "restored", restored.bytes(), &metadata);
    assert_eq!(restored.bytes(), caller);
    assert!(target.validate_bar_input_stream_v1(&root).is_err());
    assert!(target.validate_bar_input_stream_v1(&source_stream).is_err());
    source.reset();
    assert!(source.validate_bar_input_stream_v1(&source_stream).is_err());
    complete(
        &target,
        &stream,
        "full_caller_metadata_bounds_and_fresh_authority_without_fills",
    );
}
