//! Ordered financial-fact replay, not matching or policy replay.
use super::{observations::*, transaction::*, types::*, valuation::*};

pub struct FinancialReplayRequestV1 {
    pub version: u32,
    pub plan: SharedFinancialPlanV1,
    pub opening: FinancialStateV1,
    pub operations: Vec<FinancialOperationV1>,
    pub admission: FinancialAdmissionV1,
    pub retention: FinancialRetentionV1,
    pub valuation: FinancialValuationFrameV1,
}
#[derive(Debug)]
pub struct FinancialReplayOutputV1 {
    pub account: FinancialAccountV1,
    pub valuation: FinancialValuationV1,
    pub accepted_operations: usize,
    pub duplicate_operations: usize,
    pub observations: Option<FinancialObservationHistoryV1>,
}

#[derive(Debug)]
pub struct FinancialReplayFailureV1 {
    pub error: FinancialErrorV1,
    pub account: Option<FinancialAccountV1>,
    pub failed_operation: Option<u64>,
    pub uncertain_operation: Option<u64>,
    pub observations: Option<FinancialObservationHistoryV1>,
}
impl std::fmt::Display for FinancialReplayFailureV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(
            f,
            "{}; failed_operation={:?}",
            self.error, self.failed_operation
        )
    }
}
impl std::error::Error for FinancialReplayFailureV1 {}

#[expect(
    clippy::result_large_err,
    reason = "The public failure returns the owned partial account and its retained evidence."
)]
pub fn run_financial_replay_v1(
    request: FinancialReplayRequestV1,
) -> Result<FinancialReplayOutputV1, FinancialReplayFailureV1> {
    run_observed_financial_replay_v1(request, None)
}

#[expect(
    clippy::result_large_err,
    reason = "The public failure returns the owned partial account and its retained evidence."
)]
pub fn run_observed_financial_replay_v1(
    request: FinancialReplayRequestV1,
    plan: Option<FinancialObservationPlanV1>,
) -> Result<FinancialReplayOutputV1, FinancialReplayFailureV1> {
    run_budgeted_financial_replay_v1(request, plan.map(FinancialObservationPlan::V1))
}

#[expect(
    clippy::result_large_err,
    reason = "The public failure returns the owned partial account and its retained evidence."
)]
pub fn run_budgeted_financial_replay_v1(
    request: FinancialReplayRequestV1,
    plan: Option<FinancialObservationPlan>,
) -> Result<FinancialReplayOutputV1, FinancialReplayFailureV1> {
    let early = |error| FinancialReplayFailureV1 {
        error,
        account: None,
        failed_operation: None,
        uncertain_operation: None,
        observations: None,
    };
    if request.version != 1 {
        return Err(early(FinancialErrorV1::InvalidInput(
            "financial replay version",
        )));
    }
    let mut history = plan
        .map(|p| FinancialObservationHistoryV1::new_budgeted(p, request.valuation.as_of))
        .transpose()
        .map_err(early)?;
    if let Some(history) = &history {
        let mut frontier = history.plan.opening_at;
        for op in &request.operations {
            if op.available_at < frontier || op.available_at > request.valuation.as_of {
                return Err(early(FinancialErrorV1::InvalidInput(
                    "observation operation frontier",
                )));
            }
            frontier = op.available_at;
        }
    }
    let mut account =
        FinancialAccountV1::new(request.plan, request.opening, request.retention).map_err(early)?;
    let mut failed = None;
    let mut uncertain = None;
    let mut accepted_operations = 0;
    let mut duplicate_operations = 0;
    let executed = (|| -> FinancialResult<FinancialValuationV1> {
        if let Some(h) = &mut history {
            h.capture(
                &account,
                &request.valuation,
                FinancialObservationClockV1::boundary(h.plan.opening_at, 0),
            )?;
        }
        for operation in request.operations {
            let id = operation.operation_id;
            failed = Some(id);
            if operation.available_at > request.valuation.as_of {
                return Err(FinancialErrorV1::InvalidInput(
                    "replay beyond requested frontier",
                ));
            }
            if let Some(h) = &mut history {
                flush_replay_grids(
                    h,
                    &account,
                    &request.valuation,
                    operation.available_at,
                    false,
                )?;
            }
            let mut clock = FinancialObservationClockV1 {
                sampled_at: operation.available_at,
                economic_at: operation.economic_at,
                available_at: operation.available_at,
                received_at: operation.available_at,
                event_id: id,
                source_id: operation.source_event_id,
                source_sequence: 0,
                kind: 1,
            };
            let flow = matches!(operation.kind, FinancialOperationKindV1::Capital { .. })
                && !account.applied.contains_key(&id);
            if flow && let Some(h) = &mut history {
                clock.kind = 2;
                h.capture(&account, &request.valuation, clock)?;
            }
            let result = match std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                account.apply(&[operation], request.admission, FinancialFaultV1::None)
            })) {
                Ok(result) => result?,
                Err(_) => {
                    account.poisoned = true;
                    uncertain = Some(id);
                    return Err(FinancialErrorV1::Poisoned);
                }
            };
            accepted_operations += result.applied_operations;
            duplicate_operations += usize::from(result.applied_operations == 0);
            if result.applied_operations != 0
                && let Some(h) = &mut history
                && (flow || h.plan.capture_events)
            {
                clock.kind = if flow { 3 } else { 1 };
                if h.capture(&account, &request.valuation, clock).is_err() {
                    account.poisoned = true;
                    return Err(FinancialErrorV1::CommittedOutputIncomplete);
                }
            }
        }
        failed = None;
        account.assert_reservations()?;
        account.assert_claims()?;
        if let Some(h) = &mut history {
            flush_replay_grids(
                h,
                &account,
                &request.valuation,
                request.valuation.as_of,
                true,
            )?;
            h.capture(
                &account,
                &request.valuation,
                FinancialObservationClockV1::boundary(request.valuation.as_of, 5),
            )?;
            h.complete = true;
        }
        account.full_valuation(&request.valuation)
    })();
    match executed {
        Ok(valuation) => Ok(FinancialReplayOutputV1 {
            account,
            valuation,
            accepted_operations,
            duplicate_operations,
            observations: history,
        }),
        Err(mut error) => {
            if error == FinancialErrorV1::Capacity
                && history.is_some()
                && account.operation_count() > 0
            {
                account.poisoned = true;
                error = FinancialErrorV1::CommittedOutputIncomplete;
            }
            Err(FinancialReplayFailureV1 {
                error,
                account: Some(account),
                failed_operation: failed,
                uncertain_operation: uncertain,
                observations: history,
            })
        }
    }
}

fn flush_replay_grids(
    h: &mut FinancialObservationHistoryV1,
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
    cutoff: i64,
    inclusive: bool,
) -> FinancialResult<()> {
    while let Some(at) = h.next_grid() {
        if at > cutoff || (!inclusive && at == cutoff) {
            break;
        }
        h.capture(account, frame, FinancialObservationClockV1::boundary(at, 4))?;
        h.grid_cursor += 1;
    }
    Ok(())
}
