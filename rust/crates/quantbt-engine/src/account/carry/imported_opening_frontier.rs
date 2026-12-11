//! The predecessor owns the inclusive closing timestamp of a detached V6 book.
use super::{CarryActionV1, CarryEventV1};
use crate::account::{native_currency::*, products::ProductActionV1};
use crate::orders::execution_v1::OrderActionV1;

pub fn validate_imported_opening_frontier<'a>(
    opening_at: i64,
    funding_history_start: Option<i64>,
    financial: impl Iterator<Item = &'a FinancialOperationV1>,
    events: impl Iterator<Item = &'a CarryEventV1>,
) -> FinancialResult<()> {
    for operation in financial {
        validate_owned_timestamp(opening_at, operation.available_at)?;
    }
    for event in events {
        match &event.action {
            CarryActionV1::FxObservation { .. }
            | CarryActionV1::FxInvalidation { .. }
            | CarryActionV1::MarkObservation { .. }
            | CarryActionV1::Product(
                ProductActionV1::Define(_)
                | ProductActionV1::Fixing { .. }
                | ProductActionV1::Halt { .. }
                | ProductActionV1::Risk(_)
                | ProductActionV1::AuthorizeFillRestatementV3 { .. },
            )
            | CarryActionV1::Order(
                OrderActionV1::Configure { .. }
                | OrderActionV1::ConfigureRiskObservations(_)
                | OrderActionV1::ImportProductReceiptsV1(_)
                | OrderActionV1::ImportCashReceiptsV1(_)
                | OrderActionV1::ImportTerminalOrderReceiptsV1 { .. }
                | OrderActionV1::ImportWorkingOrdersV1 { .. }
                | OrderActionV1::ImportAccountReceiptsV2 { .. }
                | OrderActionV1::ImportModeledWorkingOrdersV1 { .. }
                | OrderActionV1::ImportCorrectionHistoryV1(_),
            ) => {}
            CarryActionV1::Order(OrderActionV1::ConfigureRiskObservationsV2(valuation))
                if event.economic_at == opening_at
                    && event.available_at == opening_at
                    && event.received_at == opening_at
                    && valuation.as_of == opening_at => {}
            CarryActionV1::ImportFundingV1(_)
            | CarryActionV1::ImportFundingWithHistoryV2(_)
            | CarryActionV1::ImportFundingWithProofV3(_)
                if event.event_id == super::IMPORTED_FUNDING_SETUP_ID
                    && event.available_at == opening_at => {}
            CarryActionV1::ImportProductLifecycleV1(_)
                if event.event_id == super::IMPORTED_PRODUCT_LIFECYCLE_ID
                    && event.available_at == opening_at => {}
            CarryActionV1::ImportDormantProductClaimsV1(_)
                if event.event_id
                    == super::imported_product_boundary::IMPORTED_DORMANT_PRODUCT_CLAIMS_ID
                    && event.available_at == opening_at => {}
            CarryActionV1::FundingEntitlement { .. }
                if event.economic_at <= opening_at
                    && funding_history_start.is_none_or(|start| event.economic_at <= start) =>
            {
                return Err(FinancialErrorV1::InvalidInput(
                    "late funding entitlement requires original position history",
                ));
            }
            CarryActionV1::Order(OrderActionV1::ObservedReport {
                operation: Some(operation),
                ..
            }) => {
                validate_owned_timestamp(opening_at, event.available_at)?;
                validate_owned_timestamp(opening_at, operation.available_at)?;
            }
            CarryActionV1::Order(OrderActionV1::Submit(_) | OrderActionV1::Decision { .. }) => {
                validate_owned_timestamp(opening_at, event.received_at)?;
            }
            _ => validate_owned_timestamp(opening_at, event.available_at)?,
        }
    }
    Ok(())
}

fn validate_owned_timestamp(opening_at: i64, available_at: i64) -> FinancialResult<()> {
    if available_at <= opening_at {
        return Err(FinancialErrorV1::InvalidInput(
            "imported V6 financial activity must follow its sealed predecessor frontier",
        ));
    }
    Ok(())
}
