//! Ordered financial-fact replay, not matching or policy replay.
use super::{transaction::*, types::*, valuation::*};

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
}

#[derive(Debug)]
pub struct FinancialReplayFailureV1 {
    pub error: FinancialErrorV1,
    pub account: Option<FinancialAccountV1>,
    pub failed_operation: Option<u64>,
    pub uncertain_operation: Option<u64>,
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

pub fn run_financial_replay_v1(
    request: FinancialReplayRequestV1,
) -> Result<FinancialReplayOutputV1, FinancialReplayFailureV1> {
    let early = |error| FinancialReplayFailureV1 {
        error,
        account: None,
        failed_operation: None,
        uncertain_operation: None,
    };
    if request.version != 1 {
        return Err(early(FinancialErrorV1::InvalidInput(
            "financial replay version",
        )));
    }
    let mut account =
        FinancialAccountV1::new(request.plan, request.opening, request.retention).map_err(early)?;
    let mut accepted_operations = 0;
    let mut duplicate_operations = 0;
    for operation in request.operations {
        let id = operation.operation_id;
        if operation.available_at > request.valuation.as_of {
            return Err(FinancialReplayFailureV1 {
                error: FinancialErrorV1::InvalidInput("replay beyond requested frontier"),
                account: Some(account),
                failed_operation: Some(id),
                uncertain_operation: None,
            });
        }
        let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
            account.apply(&[operation], request.admission, FinancialFaultV1::None)
        }));
        let result = match result {
            Ok(Ok(result)) => result,
            Ok(Err(error)) => {
                return Err(FinancialReplayFailureV1 {
                    error,
                    account: Some(account),
                    failed_operation: Some(id),
                    uncertain_operation: None,
                });
            }
            Err(_) => {
                account.poisoned = true;
                return Err(FinancialReplayFailureV1 {
                    error: FinancialErrorV1::Poisoned,
                    account: Some(account),
                    failed_operation: Some(id),
                    uncertain_operation: Some(id),
                });
            }
        };
        accepted_operations += result.applied_operations;
        duplicate_operations += usize::from(result.applied_operations == 0);
    }
    if let Err(error) = account.assert_reservations() {
        return Err(FinancialReplayFailureV1 {
            error,
            account: Some(account),
            failed_operation: None,
            uncertain_operation: None,
        });
    }
    if let Err(error) = account.assert_claims() {
        return Err(FinancialReplayFailureV1 {
            error,
            account: Some(account),
            failed_operation: None,
            uncertain_operation: None,
        });
    }
    let valuation = match account.full_valuation(&request.valuation) {
        Ok(value) => value,
        Err(error) => {
            return Err(FinancialReplayFailureV1 {
                error,
                account: Some(account),
                failed_operation: None,
                uncertain_operation: None,
            });
        }
    };
    Ok(FinancialReplayOutputV1 {
        account,
        valuation,
        accepted_operations,
        duplicate_operations,
    })
}
