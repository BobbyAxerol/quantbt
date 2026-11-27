//! Separate invocations use only the original two-bar root for restoration.
use super::fixture::*;
use super::producers::{funded_prefix, funded_root, funded_suffix};
use super::*;

fn stored_sha(relative: &str) -> [u8; 32] {
    let bytes = read(&original_path(relative));
    let text = std::str::from_utf8(&bytes).unwrap().trim();
    assert_eq!(text.len(), 64);
    let mut out = [0; 32];
    for i in 0..32 {
        out[i] = u8::from_str_radix(&text[2 * i..2 * i + 2], 16).unwrap();
    }
    out
}
#[test]
#[ignore = "requires the retained native financial control roster"]
fn process_prefix_unknown_suffix_and_full_caller() {
    let (mut owner, mut stream) = funded_root();
    funded_prefix(&mut owner, &mut stream);
    checkpoint(
        &owner,
        &stream,
        "prefix-final",
        &vec![b'C'; 1_048_576],
        b"fixture original root contains two bars only",
    );
    complete(
        &owner,
        &stream,
        "process_prefix_unknown_suffix_and_full_caller",
    );
}
#[test]
#[ignore = "requires the retained native financial control roster"]
fn process_suffix_restores_original_root_then_appends() {
    let bytes = read(&original_path(
        "unit-originals/process-prefix/prefix-final.checkpoint.bin",
    ));
    let expected = stored_sha("unit-originals/process-prefix/prefix-final.sha256");
    let (mut owner, root) = funded_root();
    let decoded = owner
        .decode_bar_input_stream_checkpoint_v1(&root, &bytes, expected, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap();
    let metadata = decoded.owner_metadata().to_vec();
    record(
        "decoded-caller-length.bin",
        &decoded.caller_state().bytes().len(),
    );
    let (caller, mut stream) = owner
        .restore_bar_input_stream_checkpoint_v1(&root, decoded, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap();
    checkpoint(
        &owner,
        &stream,
        "restored-prefix",
        caller.bytes(),
        &metadata,
    );
    assert_eq!(caller.bytes(), vec![b'C'; 1_048_576]);
    assert!(owner.validate_bar_input_stream_v1(&root).is_err());
    assert_eq!(
        stream.inherited_work().unwrap().original_nonzero_fills,
        Some(1)
    );
    assert_eq!(stream.physical_suffix_work(), BarStreamWorkV1::default());
    funded_suffix(&mut owner, &mut stream);
    checkpoint(
        &owner,
        &stream,
        "terminal-restored-caller",
        caller.bytes(),
        &metadata,
    );
    complete(
        &owner,
        &stream,
        "process_suffix_restores_original_root_then_appends",
    );
}

#[test]
#[ignore = "requires the retained native financial control roster"]
fn second_process_restores_partial_suffix_then_commits_only_remaining_bar() {
    let relative = "unit-originals/process-suffix/bar-3.checkpoint.bin";
    let bytes = read(&original_path(relative));
    let expected = stored_sha("unit-originals/process-suffix/bar-3.sha256");
    let (mut owner, root) = funded_root();
    let decoded = owner
        .decode_bar_input_stream_checkpoint_v1(&root, &bytes, expected, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap();
    let metadata = decoded.owner_metadata().to_vec();
    let (caller, mut stream) = owner
        .restore_bar_input_stream_checkpoint_v1(&root, decoded, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap();
    checkpoint(
        &owner,
        &stream,
        "restored-prefix",
        caller.bytes(),
        &metadata,
    );
    assert_eq!(stream.generation(), 1);
    assert_eq!(
        stream.inherited_work().unwrap().original_nonzero_fills,
        Some(2)
    );
    assert_eq!(stream.physical_suffix_work(), BarStreamWorkV1::default());
    assert_eq!(stream.state.parent_packet_sha256, Some(expected));
    assert!(owner.validate_bar_input_stream_v1(&root).is_err());
    plain(&mut owner, 2);
    step(
        &mut owner,
        &mut stream,
        4,
        &[command(2, 0, SIDE_SELL, 2., None)],
        OUTPUT_ALL,
    );
    owner.finalize_bar_inputs_v1(&mut stream).unwrap();
    checkpoint(&owner, &stream, "terminal", caller.bytes(), &metadata);
    complete(
        &owner,
        &stream,
        "second_process_restores_partial_suffix_then_commits_only_remaining_bar",
    );
}
