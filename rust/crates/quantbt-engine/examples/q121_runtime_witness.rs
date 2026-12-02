//! Tiny independently asserted clock/account outputs for phase evidence.
use quantbt_domain::ids::TimestampNs;
use quantbt_engine::session::causal_clock::{
    ActorV1, CausalClock, ClockConfigV1, ClockEventV1, ClockInstantV1, ClockPhaseV1, EventIdV1,
    EventTimesV1, PhasePolicyIdV1, SourceIdV1,
};
use quantbt_engine::{CODE_WIDTH, CallerStateV1, FullMarketData, FullSession};
use std::sync::Arc;

fn event(id: u64, source: u64, phase: ClockPhaseV1, causes: Vec<u64>) -> ClockEventV1 {
    ClockEventV1 {
        id: EventIdV1(id),
        source: SourceIdV1(source),
        source_sequence: id,
        actor: if matches!(phase, ClockPhaseV1::Feedback | ClockPhaseV1::Decision) {
            ActorV1::Native
        } else {
            ActorV1::Exchange
        },
        times: EventTimesV1 {
            economic: TimestampNs(10),
            available: TimestampNs(10),
            received: TimestampNs(12),
        },
        at: ClockInstantV1 {
            ts: TimestampNs(10),
            microstep: 0,
        },
        phase,
        causes: causes.into_iter().map(EventIdV1).collect(),
    }
}
fn trace(events: Vec<ClockEventV1>) -> (Vec<u64>, String) {
    let mut clock = CausalClock::new(ClockConfigV1 {
        phase_policy: PhasePolicyIdV1::BoundaryFirstV1,
        max_events: 64,
        max_causes_per_event: 8,
        max_events_per_timestamp: 32,
        max_microstep: 16,
    })
    .unwrap();
    clock.admit_batch(&events).unwrap();
    clock.seal_through(TimestampNs(20)).unwrap();
    let mut ids = vec![];
    let mut rows = vec![];
    while let Some(event) = clock.pop_next().unwrap() {
        ids.push(event.id.0);
        rows.push(format!("{{\"id\":{},\"actor\":\"{:?}\",\"economic_ns\":{},\"available_ns\":{},\"received_ns\":{},\"dispatch_ns\":{},\"microstep\":{},\"phase\":\"{:?}\"}}",
            event.id.0,event.actor,event.times.economic.0,event.times.available.0,event.times.received.0,event.at.ts.0,event.at.microstep,event.phase));
    }
    (ids, format!("[{}]", rows.join(",")))
}
fn main() {
    let (boundaries, boundary_rows) = trace(vec![
        event(1, 1, ClockPhaseV1::Execution, vec![]),
        event(22, 10, ClockPhaseV1::CancelEffective, vec![]),
        event(21, 20, ClockPhaseV1::ExpiryBoundary, vec![]),
        event(20, 30, ClockPhaseV1::FundingBoundary, vec![]),
    ]);
    assert_eq!(boundaries, vec![20, 21, 22, 1]);
    let (hedge, hedge_rows) = trace(vec![
        event(5, 1, ClockPhaseV1::Execution, vec![4]),
        event(4, 2, ClockPhaseV1::CommandArrival, vec![3]),
        event(3, 3, ClockPhaseV1::Decision, vec![2]),
        event(2, 4, ClockPhaseV1::Feedback, vec![1]),
        event(1, 99, ClockPhaseV1::Execution, vec![]),
    ]);
    assert_eq!(hedge, vec![1, 2, 3, 4, 5]);
    let tape = Arc::new(
        FullMarketData::new(
            vec![0, 1, 2],
            vec![100.; 3],
            vec![100.; 3],
            vec![100.; 3],
            vec![100.; 3],
            vec![100.; 3],
            vec![0., 0., 0.001],
            vec![false, false, true],
            1,
        )
        .unwrap(),
    );
    let make = || {
        FullSession::new(
            tape.clone(),
            vec![1.],
            vec![5.],
            vec![0.0004],
            20_000.,
            0.005,
            0.,
            true,
        )
        .unwrap()
    };
    let mut original = make();
    original.step(0, &[], &[], &[], 0).unwrap();
    let mut command = [0; CODE_WIDTH];
    command[2] = 1;
    command[6] = 123;
    command[7..11].fill(-1);
    let entry = original.step(1, &command, &[2., 0., 0.], &[-1], 1).unwrap();
    assert_eq!(entry.fee, 0.08);
    assert_eq!(entry.positions, vec![2.]);
    assert_eq!(entry.equity, 19_999.92);
    let snapshot = original
        .checkpoint_session(CallerStateV1::new("synthetic.driver.v1".into(), vec![17, 99]).unwrap())
        .unwrap();
    let mut restored = make();
    assert_eq!(
        restored
            .restore_session(&snapshot, "synthetic.driver.v1")
            .unwrap()
            .bytes(),
        &[17, 99]
    );
    let a = original.step(2, &[], &[], &[], 0).unwrap();
    let b = restored.step(2, &[], &[], &[], 0).unwrap();
    assert_eq!(a.equity, b.equity);
    assert_eq!(a.funding, 0.2);
    assert_eq!(a.positions, vec![2.]);
    let error = restored.mark_output_incomplete("synthetic required sink failure".into());
    assert_eq!(error.committed_bar, Some(2));
    assert!(!restored.runtime_status().ready);
    println!(
        "Q121_WITNESS={{\"schema\":\"quantbt.q12103.runtime_witness.v1\",\"status\":\"PASS\",\"boundary_ids\":{:?},\"boundary_trace\":{},\"hedge_ids\":{:?},\"hedge_trace\":{},\"account\":{{\"entry_contracts\":2,\"price_quote_per_contract\":100,\"entry_fee_quote\":{},\"entry_equity_quote\":{},\"funding_paid_quote\":{},\"final_equity_quote\":{},\"resumed_equity_quote\":{},\"committed_bar_after_output_failure\":2,\"output_complete\":false}},\"limits\":\"modeled ordering and existing linear account; no new financial domain or durable resume\"}}",
        boundaries,
        boundary_rows,
        hedge,
        hedge_rows,
        entry.fee,
        entry.equity,
        a.funding,
        a.equity,
        b.equity
    );
}
