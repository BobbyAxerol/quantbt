//! Literal money controls for new input generations and fresh authority.
use super::super::stream::tests::*;
use super::*;
use crate::orders::execution_v1::*;
use crate::orders::liquidity_v1::{LiquidityBookEventV1, LiquidityEventKindV1};
use quantbt_domain::ids::{AccountId, CurrencyId};

#[path = "stream_checkpoint_modeled_suffix_tests.rs"]
mod modeled_suffix_tests;

const OWNER_SCHEMA: &str = "test.financial.owner.v2";
const CALLER_SCHEMA: &str = "test.financial.caller.v2";
fn caller(bytes: Vec<u8>) -> CallerStateV1 {
    CallerStateV1::new(CALLER_SCHEMA.into(), bytes).unwrap()
}
fn persist(name: &str, bytes: &[u8]) {
    let Some(root) = std::env::var_os("Q121_STREAM_UNIT_PACKETS") else {
        return;
    };
    let root = std::path::PathBuf::from(root);
    std::fs::create_dir_all(&root).unwrap();
    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(root.join(format!("{name}.checkpoint.bin")))
        .unwrap();
    std::io::Write::write_all(&mut file, bytes).unwrap();
}
fn restore(
    target: &mut CarrySessionV1,
    root: &FinancialInputStreamV2,
    bytes: &[u8],
) -> (CallerStateV1, FinancialInputStreamV2) {
    let packet = target
        .decode_financial_stream_checkpoint_v2(
            root,
            bytes,
            codec::digest(bytes),
            OWNER_SCHEMA,
            CALLER_SCHEMA,
        )
        .unwrap();
    target
        .restore_financial_stream_checkpoint_v2(root, packet, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap()
}

fn close_bar(sequence: u64, open_at: i64, close_at: i64, received_at: i64) -> CarryEventV1 {
    let mut row = event(
        18 + sequence,
        close_at,
        CarryActionV1::Order(OrderActionV1::Liquidity(LiquidityBookEventV1 {
            symbol: 0,
            epoch: 1,
            sequence,
            previous_sequence: (sequence > 1).then_some(sequence - 1),
            kind: LiquidityEventKindV1::Bar {
                price_ticks: 100,
                volume_lots: 7,
                open_at,
            },
            levels: vec![],
        })),
    );
    row.received_at = received_at;
    row
}

#[test]
fn native_bar_clock_rejects_delayed_source_on_root_and_append() {
    let root = close_bar(1, 4, 10, 14);
    let valid = close_bar(2, 10, 20, 25);
    let mut delayed = valid.clone();
    delayed.available_at = 21;
    let refused = FinancialErrorV1::InvalidInput("UNSUPPORTED_BAR_CLOSE_AVAILABILITY");
    assert_eq!(
        CarrySessionV1::new(request(vec![], 30), bundle(vec![delayed.clone()])).err(),
        Some(refused.clone())
    );

    let (mut session, mut stream) = start(vec![root.clone()], vec![]);
    assert_eq!(
        session
            .append_financial_inputs_v2(
                &mut stream,
                request(vec![], 30),
                bundle(vec![root.clone(), delayed]),
                &[],
                0,
            )
            .err(),
        Some(refused)
    );
    assert_eq!(stream.generation(), 0);
    assert!(!session.economic.contains_key(&valid.event_id));
    let id = valid.event_id;
    let receipt = session
        .append_financial_inputs_v2(
            &mut stream,
            request(vec![], 30),
            bundle(vec![root, valid]),
            &[],
            0,
        )
        .unwrap();
    assert_eq!((receipt.generation, receipt.carry_events), (1, 1));
    assert_eq!(session.economic[&id].received_at, 25);
}

#[test]
fn native_bar_publication_witness_cannot_enter_as_source_input() {
    let source = close_bar(1, 4, 10, 14);
    let mut witness = event(
        24,
        10,
        CarryActionV1::Order(OrderActionV1::BarLiquidityFeedback {
            source_event_id: source.event_id,
            exposed_accounts: vec![AccountId(0)],
        }),
    );
    witness.received_at = source.received_at;
    witness.causes = vec![source.event_id];
    let error =
        FinancialErrorV1::InvalidInput("modeled bar publication witness is owner-generated");
    assert_eq!(
        CarrySessionV1::new(
            request(vec![], 30),
            bundle(vec![source.clone(), witness.clone()]),
        )
        .err(),
        Some(error.clone())
    );
    let (mut session, mut stream) = start(vec![source.clone()], vec![]);
    let witness_id = witness.event_id;
    assert_eq!(
        session
            .append_financial_inputs_v2(
                &mut stream,
                request(vec![], 30),
                bundle(vec![source, witness]),
                &[],
                0,
            )
            .err(),
        Some(error)
    );
    assert_eq!(stream.generation(), 0);
    assert!(!session.economic.contains_key(&witness_id));
}

#[test]
fn durable_validation_uses_retained_bar_source_clocks() {
    let valid = close_bar(1, 10, 20, 25);
    let mut session =
        CarrySessionV1::new(request(vec![], 30), bundle(vec![valid.clone()])).unwrap();
    session.validate_durable_state().unwrap();
    session
        .economic
        .get_mut(&valid.event_id)
        .unwrap()
        .available_at = 21;
    assert_eq!(
        session.validate_durable_state(),
        Err(FinancialErrorV1::InvalidInput(
            "UNSUPPORTED_BAR_CLOSE_AVAILABILITY"
        ))
    );
}

#[test]
fn repeated_root_restore_appends_without_replaying_fills_and_rotates_authority() {
    let (mut first, mut stream) = start(vec![], vec![fill(1, 10, 2, "100")]);
    advance(&mut first, 15);
    capture("repeat-v2", "original-prefix", &first, &stream);
    first
        .append_financial_inputs_v2(
            &mut stream,
            request(vec![fill(1, 10, 2, "100"), fill(2, 20, -2, "110")], 30),
            bundle(vec![]),
            &[clock(2, 0)],
            0,
        )
        .unwrap();
    let user = caller(vec![7; 1_048_576]);
    let bytes = first
        .durable_financial_stream_checkpoint_v2(&stream, OWNER_SCHEMA, &[4; 64], user.clone())
        .unwrap();
    persist("repeat-v2-first", &bytes);
    let (mut second, old_root) = start(vec![], vec![fill(1, 10, 2, "100")]);
    let preview = second
        .account
        .preview_batch(&[], second.mode, FinancialFaultV1::None)
        .unwrap();
    let (restored_user, mut stream2) = restore(&mut second, &old_root, &bytes);
    capture("repeat-v2", "first-restored", &second, &stream2);
    assert_eq!(restored_user, user);
    assert_ne!(first.account.owner, second.account.owner);
    assert_eq!(
        second.account.commit(preview, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    );
    assert!(
        second
            .validate_financial_input_stream_v2(&old_root)
            .is_err()
    );
    assert_eq!(cash(&second), 999);
    assert_eq!(stream2.generation(), 1);
    advance(&mut second, 30);
    capture("repeat-v2", "closed", &second, &stream2);
    assert_eq!(cash(&second), 1018);
    assert_eq!(
        second
            .suffix_actual_work_snapshot_v1()
            .original_nonzero_fills,
        Some(1)
    );
    second
        .append_financial_inputs_v2(
            &mut stream2,
            request(
                vec![
                    fill(1, 10, 2, "100"),
                    fill(2, 20, -2, "110"),
                    correction(3, 40, fill(2, 20, -2, "110"), -2, "111"),
                ],
                50,
            ),
            bundle(vec![]),
            &[clock(3, 1)],
            1,
        )
        .unwrap();
    let bytes2 = second
        .durable_financial_stream_checkpoint_v2(
            &stream2,
            OWNER_SCHEMA,
            b"second",
            caller(vec![8, 2]),
        )
        .unwrap();
    persist("repeat-v2-second", &bytes2);
    let (mut third, root3) = start(vec![], vec![fill(1, 10, 2, "100")]);
    let (user3, stream3) = restore(&mut third, &root3, &bytes2);
    capture("repeat-v2", "second-restored", &third, &stream3);
    assert_eq!(user3.bytes(), &[8, 2]);
    assert_eq!(cash(&third), 1018);
    assert_eq!(
        third
            .inherited_continuation_work_v1()
            .unwrap()
            .nonzero_fills,
        Some(2)
    );
    advance(&mut third, 50);
    capture("repeat-v2", "terminal", &third, &stream3);
    assert_eq!(cash(&third), 1020);
    assert_eq!(stream3.generation(), 2);
    assert_eq!(third.account.original_nonzero_fill_count(), Some(2));
    assert_eq!(
        third
            .suffix_actual_work_snapshot_v1()
            .original_nonzero_fills,
        Some(0)
    );
    assert_eq!(
        third.account.operation_count()
            - third.inherited_continuation_work_v1().unwrap().operations,
        1
    );
}

#[test]
fn pending_partial_reports_restore_before_new_cancel_and_keep_received_knowledge() {
    let mut first = super::super::checkpoint_tests::order_fixture();
    let request2 = pristine_request(&first, 301);
    let mut inputs = original_bundle(&first);
    let stream = first.begin_financial_input_stream_v2().unwrap();
    assert_eq!(advance_order(&mut first, 3).unwrap().decision_id, 1);
    first
        .submit_order_commands(&[super::super::checkpoint_tests::place()])
        .unwrap();
    let view = advance_order(&mut first, 3).unwrap();
    capture("partial-restore-v2", "prefix", &first, &stream);
    let bytes = first
        .durable_financial_stream_checkpoint_v2(&stream, OWNER_SCHEMA, b"pending", caller(vec![3]))
        .unwrap();
    persist("partial-restore-v2", &bytes);
    let mut next = super::super::checkpoint_tests::order_fixture();
    let root = next.begin_financial_input_stream_v2().unwrap();
    let (_, mut resumed) = restore(&mut next, &root, &bytes);
    capture("partial-restore-v2", "restored", &next, &resumed);
    let current = next.pending_order_decision_v1().unwrap().unwrap();
    assert_eq!(
        (view.event_id, view.received_at, view.known_balances.clone()),
        (
            current.event_id,
            current.received_at,
            current.known_balances
        )
    );
    inputs.events.push(event(
        109,
        5,
        CarryActionV1::Order(OrderActionV1::Submit(OrderCommandV1 {
            command_id: 2,
            kind: OrderCommandKindV1::Cancel { order_id: 7 },
        })),
    ));
    next.append_financial_inputs_v2(&mut resumed, request2, inputs, &[], 0)
        .unwrap();
    capture("partial-restore-v2", "appended", &next, &resumed);
    assert_eq!(cash(&next), 978);
    assert_eq!(
        next.account.state().balances[&(AccountId(0), CurrencyId(0))].reserved,
        11
    );
    next.submit_order_commands(&[]).unwrap();
    while advance_order(&mut next, 301).is_some() {
        next.submit_order_commands(&[]).unwrap();
    }
    capture("partial-restore-v2", "terminal", &next, &resumed);
    assert_eq!(cash(&next), 989);
    assert_eq!(
        next.account.state().balances[&(AccountId(0), CurrencyId(1))].available,
        51
    );
    assert!(next.account.state().reservations.is_empty());
    assert_eq!(next.account.original_nonzero_fill_count(), Some(1));
    assert_eq!(
        next.suffix_actual_work_snapshot_v1().original_nonzero_fills,
        Some(0)
    );
}

#[test]
fn digest_schema_and_original_root_checks_leave_the_target_pristine() {
    let (mut source, stream) = start(vec![], vec![fill(1, 10, 2, "100")]);
    advance(&mut source, 15);
    capture("reject-restore-v2", "source", &source, &stream);
    let bytes = source
        .durable_financial_stream_checkpoint_v2(&stream, OWNER_SCHEMA, b"owner", caller(vec![1]))
        .unwrap();
    persist("reject-restore-v2", &bytes);
    let (mut target, root) = start(vec![], vec![fill(1, 10, 2, "100")]);
    let before = codec::encode(&target).unwrap();
    assert!(
        target
            .decode_financial_stream_checkpoint_v2(
                &root,
                &bytes,
                [0; 32],
                OWNER_SCHEMA,
                CALLER_SCHEMA
            )
            .is_err()
    );
    assert!(
        target
            .decode_financial_stream_checkpoint_v2(
                &root,
                &bytes,
                codec::digest(&bytes),
                "other.owner",
                CALLER_SCHEMA
            )
            .is_err()
    );
    assert!(
        target
            .decode_financial_stream_checkpoint_v2(
                &root,
                &bytes,
                codec::digest(&bytes),
                OWNER_SCHEMA,
                "other.caller"
            )
            .is_err()
    );
    let mut corrupt = bytes.clone();
    corrupt[80] ^= 1;
    assert!(
        target
            .decode_financial_stream_checkpoint_v2(
                &root,
                &corrupt,
                codec::digest(&corrupt),
                OWNER_SCHEMA,
                CALLER_SCHEMA
            )
            .is_err()
    );
    capture("reject-restore-v2", "target-pristine", &target, &root);
    assert_eq!(codec::encode(&target).unwrap(), before);
    let (wrong, wrong_root) = start(vec![], vec![fill(1, 10, 2, "101")]);
    assert!(
        wrong
            .decode_financial_stream_checkpoint_v2(
                &wrong_root,
                &bytes,
                codec::digest(&bytes),
                OWNER_SCHEMA,
                CALLER_SCHEMA
            )
            .is_err()
    );
    capture(
        "reject-restore-v2",
        "wrong-root-pristine",
        &wrong,
        &wrong_root,
    );
    // The valid packet still restores after all atomic decoding refusals.
    let (_, resumed) = restore(&mut target, &root, &bytes);
    capture("reject-restore-v2", "valid-restored", &target, &resumed);
    assert_eq!(cash(&target), 999);
}

#[test]
fn full_caller_budget_is_separate_from_owner_metadata_and_old_wire_stays_v1() {
    let (owner, stream) = start(vec![], vec![]);
    assert!(CallerStateV1::new(CALLER_SCHEMA.into(), vec![0; 1_048_577]).is_err());
    assert!(
        owner
            .durable_financial_stream_checkpoint_v2(
                &stream,
                OWNER_SCHEMA,
                &vec![0; MAX_OWNER_METADATA + 1],
                caller(vec![])
            )
            .is_err()
    );
    assert!(
        owner
            .durable_financial_stream_checkpoint_v2(&stream, "", b"", caller(vec![]))
            .is_err()
    );
    let v2 = owner
        .durable_financial_stream_checkpoint_v2(
            &stream,
            OWNER_SCHEMA,
            &vec![1; 1_048_576],
            caller(vec![2; 1_048_576]),
        )
        .unwrap();
    persist("caller-budget-v2", &v2);
    capture("caller-budget-v2", "pristine", &owner, &stream);
    let packet = owner
        .decode_financial_stream_checkpoint_v2(
            &stream,
            &v2,
            codec::digest(&v2),
            OWNER_SCHEMA,
            CALLER_SCHEMA,
        )
        .unwrap();
    assert_eq!(packet.owner_metadata().len(), 1_048_576);
    assert_eq!(packet.caller_state().bytes().len(), 1_048_576);
    // Existing V1 callers retain their magic and immutable-root restore law.
    let v1 = owner.durable_checkpoint_v1(caller(vec![9])).unwrap();
    persist("old-v1-unchanged", &v1);
    assert_eq!(&v1[..8], b"QBTFC001");
    assert_eq!(&v2[..8], b"QBTFC002");
    let (mut old_target, _) = start(vec![], vec![]);
    assert!(
        old_target
            .decode_durable_checkpoint_v1(&v2, CALLER_SCHEMA)
            .is_err()
    );
    assert_eq!(
        old_target
            .restore_durable_checkpoint_v1(&v1, CALLER_SCHEMA)
            .unwrap()
            .bytes(),
        &[9]
    );
    assert_eq!(old_target.account.original_nonzero_fill_count(), Some(0));
    assert_eq!(owner.account.original_nonzero_fill_count(), Some(0));
}

#[test]
fn retained_v2_packets_and_money_read_cold_without_financial_dispatch() {
    let Some(root) = std::env::var_os("Q121_STREAM_V2_COLD_ROOT") else {
        return;
    };
    let root = std::path::PathBuf::from(root);
    let output = std::path::PathBuf::from(std::env::var_os("Q121_STREAM_COLD_OUTPUT").unwrap());
    std::fs::create_dir_all(&output).unwrap();
    let mut snapshots = 0;
    let mut packets = 0;
    for entry in std::fs::read_dir(root).unwrap() {
        let path = entry.unwrap().path();
        let name = path.file_name().unwrap().to_str().unwrap();
        if name.ends_with(".native.bin") {
            let (case, stage, owner, stream): (
                String,
                String,
                CarrySessionV1,
                Option<FinancialInputStreamV2>,
            ) = codec::decode(&std::fs::read(&path).unwrap()).unwrap();
            let text = money_json(&case, &stage, &owner, stream.as_ref());
            assert_eq!(
                text,
                std::fs::read_to_string(
                    path.with_file_name(name.replace(".native.bin", ".money.json"))
                )
                .unwrap()
            );
            if let Some(stream) = &stream {
                owner.validate_financial_input_stream_v2(stream).unwrap();
            }
            if case == "repeat-v2" && stage == "terminal" {
                assert_eq!(cash(&owner), 1020);
            }
            if case == "partial-restore-v2" && stage == "terminal" {
                assert_eq!(cash(&owner), 989);
                assert_eq!(owner.frontier, Some(301));
                assert_eq!(owner.account.original_nonzero_fill_count(), Some(1));
                assert!(owner.account.state().reservations.is_empty());
            }
            let mut f = std::fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(output.join(name.replace(".native.bin", ".money.json")))
                .unwrap();
            std::io::Write::write_all(&mut f, text.as_bytes()).unwrap();
            snapshots += 1;
        } else if name.ends_with(".checkpoint.bin") {
            let bytes = std::fs::read(&path).unwrap();
            assert_eq!(&bytes[..8], MAGIC);
            assert_eq!(
                codec::digest(&bytes[..bytes.len() - 32]).as_slice(),
                &bytes[bytes.len() - 32..]
            );
            let packet: Packet = codec::decode(&bytes[HEADER..bytes.len() - 32]).unwrap();
            assert_eq!(packet.stream.root_identity(), bytes[16..48]);
            assert_eq!(packet.owner_schema, OWNER_SCHEMA);
            assert_eq!(packet.caller.schema(), CALLER_SCHEMA);
            packet
                .session
                .validate_financial_input_stream_v2(&packet.stream)
                .unwrap();
            if name == "caller-budget-v2.checkpoint.bin" {
                assert_eq!(packet.caller.bytes(), &vec![2; 1_048_576]);
                assert_eq!(packet.owner_metadata, vec![1; 1_048_576]);
            }
            packets += 1;
        }
    }
    assert_eq!((snapshots, packets), (24, 5));
    let receipt=b"{\"status\":\"PASS_COLD_ORIGINAL_V2_MONEY_AND_CALLER_BYTES\",\"snapshots\":24,\"packets\":5,\"financial_dispatches\":0,\"account_constructors\":0,\"original_budget_failure_retained\":true,\"original_partial_cancel_missing_boundary_retained\":true}\n";
    let mut f = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output.join("receipt.json"))
        .unwrap();
    std::io::Write::write_all(&mut f, receipt).unwrap();
}

#[test]
fn four_mib_owner_bytes_restore_without_spending_the_caller_budget() {
    let (owner, stream) = start(vec![], vec![]);
    let bytes = owner
        .durable_financial_stream_checkpoint_v2(
            &stream,
            OWNER_SCHEMA,
            &vec![3; MAX_OWNER_METADATA],
            caller(vec![4; 1_048_576]),
        )
        .unwrap();
    persist("four-mib-v2", &bytes);
    let (mut target, root) = start(vec![], vec![]);
    let checkpoint = target
        .decode_financial_stream_checkpoint_v2(
            &root,
            &bytes,
            codec::digest(&bytes),
            OWNER_SCHEMA,
            CALLER_SCHEMA,
        )
        .unwrap();
    assert_eq!(checkpoint.owner_metadata(), &vec![3; MAX_OWNER_METADATA]);
    let (caller, resumed) = target
        .restore_financial_stream_checkpoint_v2(&root, checkpoint, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap();
    capture("four-mib-v2", "restored", &target, &resumed);
    assert_eq!(caller.bytes(), &vec![4; 1_048_576]);
    assert_eq!(cash(&target), 1000);
}

#[test]
fn finalized_observations_refuse_new_inputs_before_any_mutation() {
    let mut owner = CarrySessionV1::new(request(vec![], 15), bundle(vec![])).unwrap();
    owner
        .enable_observations(FinancialObservationPlanV1 {
            opening_at: 0,
            grid_times: vec![5, 15],
            capture_events: true,
            maximum_snapshots: 16,
        })
        .unwrap();
    let mut stream = owner.begin_financial_input_stream_v2().unwrap();
    advance(&mut owner, 15);
    owner.finish_observations(15).unwrap();
    capture("finalized-v2", "before", &owner, &stream);
    let before = codec::encode(&owner).unwrap();
    assert!(
        owner
            .append_financial_inputs_v2(
                &mut stream,
                request(vec![fill(1, 20, 2, "100")], 30),
                bundle(vec![]),
                &[clock(1, 0)],
                0
            )
            .is_err()
    );
    capture("finalized-v2", "refused", &owner, &stream);
    assert_eq!(codec::encode(&owner).unwrap(), before);
    assert_eq!(stream.generation(), 0);
    assert_eq!(cash(&owner), 1000);
    assert_eq!(owner.account.original_nonzero_fill_count(), Some(0));
}

fn process_inputs() -> Vec<CarryEventV1> {
    use quantbt_domain::ids::InstrumentId;
    vec![
        event(
            101,
            12,
            CarryActionV1::FundingEntitlement {
                account: AccountId(0),
                instrument: InstrumentId(0),
                requested_lots: 99,
                reference: "120".parse().unwrap(),
            },
        ),
        event(
            102,
            13,
            CarryActionV1::FundingPayment {
                entitlement: 101,
                rate: "0.1".parse().unwrap(),
            },
        ),
    ]
}
#[test]
fn cross_process_prefix_retains_only_known_inputs_and_observed_funding() {
    if std::env::var("Q121_STREAM_PROCESS_ROLE").as_deref() != Ok("prefix") {
        return;
    }
    let (mut owner, stream) = start(process_inputs(), vec![fill(1, 10, 3, "120")]);
    advance(&mut owner, 15);
    capture("process-v2", "prefix", &owner, &stream);
    assert_eq!(cash(&owner), 963);
    assert_eq!(owner.account.original_nonzero_fill_count(), Some(1));
    let bytes = owner
        .durable_financial_stream_checkpoint_v2(
            &stream,
            OWNER_SCHEMA,
            b"observed3",
            caller(vec![1]),
        )
        .unwrap();
    persist("process-v2-prefix", &bytes);
    persist("process-v2-prefix-sha256", &codec::digest(&bytes));
}
#[test]
fn cross_process_suffix_appends_correction_funding_and_exit_once() {
    if std::env::var("Q121_STREAM_PROCESS_ROLE").as_deref() != Ok("suffix") {
        return;
    }
    let root = std::path::PathBuf::from(std::env::var_os("Q121_STREAM_PROCESS_PREFIX").unwrap());
    let bytes = std::fs::read(root.join("process-v2-prefix.checkpoint.bin")).unwrap();
    let sha: [u8; 32] = std::fs::read(root.join("process-v2-prefix-sha256.checkpoint.bin"))
        .unwrap()
        .try_into()
        .unwrap();
    let (mut owner, root) = start(process_inputs(), vec![fill(1, 10, 3, "120")]);
    let packet = owner
        .decode_financial_stream_checkpoint_v2(&root, &bytes, sha, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap();
    let (caller, mut stream) = owner
        .restore_financial_stream_checkpoint_v2(&root, packet, OWNER_SCHEMA, CALLER_SCHEMA)
        .unwrap();
    capture("process-v2", "restored", &owner, &stream);
    assert_eq!(caller.bytes(), &[1]);
    assert_eq!(cash(&owner), 963);
    let mut events = process_inputs();
    let mut revised = event(
        103,
        20,
        CarryActionV1::FundingCorrection {
            payment: 102,
            rate: "0.2".parse().unwrap(),
        },
    );
    revised.revision = 1;
    events.push(revised);
    owner
        .append_financial_inputs_v2(
            &mut stream,
            request(
                vec![
                    fill(1, 10, 3, "120"),
                    correction(2, 21, fill(1, 10, 3, "120"), 1, "110"),
                    fill(3, 25, -1, "125"),
                ],
                30,
            ),
            bundle(events),
            &[clock(2, 0), clock(3, 1)],
            0,
        )
        .unwrap();
    capture("process-v2", "appended", &owner, &stream);
    assert_eq!(cash(&owner), 963);
    advance(&mut owner, 30);
    capture("process-v2", "terminal", &owner, &stream);
    assert_eq!(cash(&owner), 941);
    assert_eq!(owner.state.funding_payments[&102].amount, -72);
    assert_eq!(owner.account.original_nonzero_fill_count(), Some(2));
    assert_eq!(
        owner
            .suffix_actual_work_snapshot_v1()
            .original_nonzero_fills,
        Some(1)
    );
    assert_eq!(
        owner.account.state().positions[&(AccountId(0), quantbt_domain::ids::InstrumentId(0))].lots,
        0
    );
}

#[test]
fn all_original_stream_books_and_packets_read_cold_without_execution() {
    let Some(root) = std::env::var_os("Q121_STREAM_ALL_COLD_ROOT") else {
        return;
    };
    let root = std::path::PathBuf::from(root);
    let output = std::path::PathBuf::from(std::env::var_os("Q121_STREAM_COLD_OUTPUT").unwrap());
    std::fs::create_dir_all(&output).unwrap();
    let expected_snapshots: usize = std::env::var("Q121_STREAM_ALL_COLD_SNAPSHOTS")
        .unwrap()
        .parse()
        .unwrap();
    let expected_packets: usize = std::env::var("Q121_STREAM_ALL_COLD_PACKETS")
        .unwrap()
        .parse()
        .unwrap();
    let mut snapshots = 0;
    let mut packets = 0;
    let mut process_terminal = false;
    for directory in std::fs::read_dir(&root).unwrap() {
        let directory = directory.unwrap().path();
        assert!(directory.is_dir());
        let destination = output.join(directory.file_name().unwrap());
        std::fs::create_dir(&destination).unwrap();
        for entry in std::fs::read_dir(&directory).unwrap() {
            let path = entry.unwrap().path();
            let name = path.file_name().unwrap().to_str().unwrap();
            if name.ends_with(".native.bin") {
                let (case, stage, owner, stream): (
                    String,
                    String,
                    CarrySessionV1,
                    Option<FinancialInputStreamV2>,
                ) = codec::decode(&std::fs::read(&path).unwrap()).unwrap();
                let text = money_json(&case, &stage, &owner, stream.as_ref());
                assert_eq!(
                    text,
                    std::fs::read_to_string(
                        path.with_file_name(name.replace(".native.bin", ".money.json"))
                    )
                    .unwrap()
                );
                if let Some(stream) = &stream {
                    owner.validate_financial_input_stream_v2(stream).unwrap();
                }
                if case == "process-v2" && stage == "terminal" {
                    assert_eq!(cash(&owner), 941);
                    assert_eq!(owner.state.funding_payments[&102].amount, -72);
                    assert_eq!(owner.account.original_nonzero_fill_count(), Some(2));
                    assert_eq!(
                        owner
                            .suffix_actual_work_snapshot_v1()
                            .original_nonzero_fills,
                        Some(1)
                    );
                    process_terminal = true;
                }
                let mut f = std::fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(destination.join(name.replace(".native.bin", ".money.json")))
                    .unwrap();
                std::io::Write::write_all(&mut f, text.as_bytes()).unwrap();
                snapshots += 1;
            } else if name.ends_with(".checkpoint.bin") {
                let bytes = std::fs::read(&path).unwrap();
                if name.ends_with("-sha256.checkpoint.bin") {
                    let original =
                        std::fs::read(path.with_file_name(
                            name.replace("-sha256.checkpoint.bin", ".checkpoint.bin"),
                        ))
                        .unwrap();
                    assert_eq!(bytes, codec::digest(&original));
                    continue;
                }
                assert_eq!(
                    codec::digest(&bytes[..bytes.len() - 32]).as_slice(),
                    &bytes[bytes.len() - 32..]
                );
                if &bytes[..8] == MAGIC {
                    let packet: Packet = codec::decode(&bytes[HEADER..bytes.len() - 32]).unwrap();
                    assert_eq!(packet.stream.root_identity(), bytes[16..48]);
                    assert!(metadata_valid(&packet.owner_schema, &packet.owner_metadata));
                    validated_caller(&packet.caller, CALLER_SCHEMA).unwrap();
                    packet
                        .session
                        .validate_financial_input_stream_v2(&packet.stream)
                        .unwrap();
                } else {
                    #[derive(serde::Deserialize)]
                    struct OldPacket {
                        session: CarrySessionV1,
                        caller: CallerStateV1,
                    }
                    assert_eq!(&bytes[..8], b"QBTFC001");
                    let packet: OldPacket =
                        codec::decode(&bytes[HEADER..bytes.len() - 32]).unwrap();
                    assert_eq!(
                        packet.session.account.original_nonzero_fill_count(),
                        Some(0)
                    );
                    assert_eq!(packet.caller.bytes(), &[9]);
                }
                packets += 1;
            }
        }
    }
    assert_eq!((snapshots, packets), (expected_snapshots, expected_packets));
    assert!(process_terminal);
    let receipt = format!(
        "{{\"status\":\"PASS_ALL_ORIGINAL_STREAM_BOOKS_AND_PACKETS_COLD\",\"snapshots\":{snapshots},\"packets\":{packets},\"financial_dispatches\":0,\"account_constructors\":0,\"process_terminal_cash\":941,\"all_original_failures_retained\":true,\"old_partial_cancel_terminal_boundary_missing\":true}}\n"
    );
    let mut f = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(output.join("receipt.json"))
        .unwrap();
    std::io::Write::write_all(&mut f, receipt.as_bytes()).unwrap();
}
