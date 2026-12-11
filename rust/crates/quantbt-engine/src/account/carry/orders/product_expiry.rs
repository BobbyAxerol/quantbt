//! Product expiry and order retirement share the same account transaction.
use super::{
    emission::empty_effects,
    metadata::{event_times, order_error},
};
use crate::{
    account::{carry::*, native_currency::*, products::ProductKindV1},
    orders::execution_v1::*,
};
use quantbt_domain::ids::{AccountId, InstrumentId};

const RETIREMENT: &str = "PRODUCT_EXPIRY_RETIREMENT";

impl CarrySessionV1 {
    pub(in crate::account::carry) fn commit_product_expiry_and_orders(
        &mut self,
        event: &CarryEventV1,
        account: AccountId,
        instrument: InstrumentId,
        operations: &mut Vec<FinancialOperationV1>,
    ) -> FinancialResult<()> {
        let invalid = || {
            FinancialErrorV1::InvalidInput(
                "product expiry retirement requires qualified ordinary orders",
            )
        };
        let owner = self.order_execution.as_ref().ok_or_else(invalid)?;
        let profile = self
            .state
            .products
            .profiles
            .get(&instrument)
            .ok_or_else(invalid)?;
        let recorded_linear = owner.risk_observations
            == Some(OrderRiskObservationSourceV1::RecordedCommittedCarryPricesV1)
            && profile.kind == ProductKindV1::LinearFuture;
        let modeled_option = self.mode == FinancialAdmissionV1::ModelProposal
            && owner.risk_observations
                == Some(OrderRiskObservationSourceV1::CommittedCarryPricesV2)
            && owner.risk.as_deref().is_some_and(|risk| {
                risk.profiles.len() == 1
                    && risk.profiles[0].account == account
                    && risk.profiles[0].method.is_okx_options()
            })
            && profile.kind.native_product() == FinancialProductV1::Premium
            && event.economic_at == profile.expires_at
            && event.fees.is_empty()
            && matches!(&event.action, CarryActionV1::Product(action) if action.supports_modeled_okx_expiry());
        if !(recorded_linear || modeled_option)
            || owner.liquidity.is_some()
            || owner.business_plan.is_some()
            || !owner.algorithms.is_empty()
            || !owner.packages.is_empty()
            || !owner.close_all.is_empty()
        {
            return Err(invalid());
        }
        let first_release = operations.len();
        let settlement = operations.first().filter(|operation| matches!(operation.kind,
            FinancialOperationKindV1::PositionSettlement { account: owner, instrument: product, close: true, .. }
            if (owner, product) == (account, instrument)))
            .ok_or_else(invalid)?.operation_id;
        let mut stages = Vec::new();
        for (handle, order) in owner.orders.iter() {
            if order.place.account == account
                && order.lifecycle.lifecycle().is_working()
                && matches!(self.order_binding(order)?.kind,
                    OrderInstrumentKindV1::Position { instrument: bound } if bound == instrument)
            {
                stages.push((handle, order.clone()));
            }
        }
        stages.sort_by_key(|(_, order)| order.place.order_id);
        let times = event_times(event);
        let boundary = CarryEventV1 {
            economic_at: event.available_at,
            ..event.clone()
        };
        let mut reports = Vec::with_capacity(stages.len());
        for (_, order) in &mut stages {
            if event.economic_at == event.available_at {
                order
                    .lifecycle
                    .expire_with_ordinal(times, self.order_ordinal()?)
            } else {
                order.lifecycle.expire(times)
            }
            .map_err(order_error)?;
            if let Some(id) = order.reservation_id.take() {
                if !self
                    .account
                    .state()
                    .reservations
                    .get(&id)
                    .is_some_and(|reservation| {
                        reservation.account == account
                            && reservation.parent_id == order.place.task_id
                    })
                {
                    return Err(FinancialErrorV1::InvalidReservation);
                }
                let offset = (operations.len() - first_release) as u64;
                let mut release = self.order_operation(
                    offset,
                    &boundary,
                    FinancialOperationKindV1::Release { id },
                )?;
                release.causation_id = Some(settlement);
                operations.push(release);
            }
            let mut report = self.terminal_report(event, order, true, RETIREMENT)?;
            report.received_at = event.received_at;
            reports.push(report);
        }
        let releases = operations.len() - first_release;
        let preview = self
            .account
            .preview_batch(operations, self.mode, FinancialFaultV1::None)?;
        let account_feedback = self.prepare_account_feedback(
            event.event_id,
            event.economic_at,
            event.available_at,
            Some(event.received_at),
            operations,
            &preview,
        )?;
        self.preflight_order_install(reports.len() * 2, releases)?;
        self.preflight_joined_receipts(
            event.event_id,
            &reports,
            account_feedback.as_ref().map(|plan| &plan.node),
        )?;
        self.account.commit(preview, FinancialFaultV1::None)?;
        if let Some(feedback) = account_feedback {
            self.publish_account_feedback(feedback)?;
        }
        self.consume_order_operations(releases)?;
        for ((handle, order), report) in stages.into_iter().zip(reports) {
            self.install_order(handle, order)?;
            self.publish_order_report(event.event_id, report, empty_effects())?;
        }
        Ok(())
    }
}
