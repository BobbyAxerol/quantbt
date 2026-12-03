//! Accepted revisions on the ordinary cash-spot BAR1M path.

use super::{
    bar_path::{BarPath, BarPathBoundary, BarPathCrossing},
    modeled_path_execution::limit_touch_from,
    modeled_path_suffix::Source,
};
use crate::{
    account::{carry::*, native_currency::*},
    orders::{
        execution_v1::*,
        lifecycle_v1::{AcceptedRevisionV1, CommandKindV1, CommandOutcomeV1},
    },
};

const REVISION: FinancialErrorV1 =
    FinancialErrorV1::InvalidInput("MODELED_BAR_PATH_LIFECYCLE_REVISION");

fn standing_revision(order: &NativeOrderV1, open_at: i64) -> Option<AcceptedRevisionV1> {
    order
        .lifecycle
        .revision_history()
        .iter()
        .rev()
        .find(|revision| revision.effective_at.0 <= open_at)
        .copied()
}

fn accepted_place(
    order: &NativeOrderV1,
    revision: AcceptedRevisionV1,
) -> FinancialResult<OrderPlaceV1> {
    let mut place = order.place.clone();
    place.revision_id = revision.id.0;
    place.style = OrderStyleV1::Limit {
        price_ticks: revision.terms.price_count.ok_or(REVISION)?,
    };
    place.demand = OrderDemandV1::Lots(i64::try_from(revision.terms.total).map_err(|_| REVISION)?);
    Ok(place)
}

pub(super) fn revision_touch(
    place: &OrderPlaceV1,
    arrival_event: Option<u64>,
    crossing: BarPathCrossing,
) -> ModeledBarPathSuffixStepV1 {
    ModeledBarPathSuffixStepV1::RevisionTouch {
        order_id: place.order_id,
        revision_id: place.revision_id,
        arrival_event,
        segment: crossing.cursor.segment,
        distance_ticks: crossing.cursor.distance_ticks,
        price_ticks: crossing.price_ticks,
    }
}

struct TouchCandidate {
    place: OrderPlaceV1,
    arrival: Option<(u64, i64, u64)>,
}

impl CarrySessionV1 {
    pub(super) fn modeled_path_lifecycle_enabled(&self) -> bool {
        self.order_execution
            .as_ref()
            .and_then(|orders| orders.liquidity.as_ref())
            .is_some_and(|book| book.spec().fidelity.has_modeled_order_lifecycle())
    }

    /// Predict geometry, not admission. Only an actual accepted revision can
    /// use the predicted touch. The accepted order owns its existing rank.
    pub(super) fn lifecycle_arrival_place(
        &self,
        source: &Source,
        command: &OrderCommandV1,
    ) -> FinancialResult<Option<(OrderPlaceV1, Option<u64>)>> {
        match &command.kind {
            OrderCommandKindV1::Place(place) => Ok(Some((place.clone(), None))),
            OrderCommandKindV1::Cancel { .. } => Ok(None),
            OrderCommandKindV1::Amend {
                order_id,
                revision_id,
                total,
                price_ticks,
            } => {
                let (_, order) = self.order_snapshot(*order_id)?;
                let Some(revision) = standing_revision(&order, source.open_at) else {
                    return Ok(None);
                };
                let mut place = accepted_place(&order, revision)?;
                let OrderDemandV1::Lots(lots) = *total else {
                    return Err(REVISION);
                };
                let retained = price_ticks.or(revision.terms.price_count)
                    == revision.terms.price_count
                    && u64::try_from(lots).is_ok_and(|lots| lots <= revision.terms.total);
                place.revision_id = *revision_id;
                place.demand = *total;
                if let Some(price_ticks) = *price_ticks {
                    place.style = OrderStyleV1::Limit { price_ticks };
                }
                Ok(Some((place, retained.then_some(order.sequence))))
            }
        }
    }

    fn lifecycle_touch_candidate(
        &self,
        event: &CarryEventV1,
        symbol: u32,
        step: &ModeledBarPathSuffixStepV1,
    ) -> FinancialResult<TouchCandidate> {
        let ModeledBarPathSuffixStepV1::RevisionTouch {
            order_id,
            revision_id,
            arrival_event,
            segment,
            distance_ticks,
            price_ticks,
        } = *step
        else {
            return Err(REVISION);
        };
        if !self.modeled_path_lifecycle_enabled() {
            return Err(REVISION);
        }
        let source = self.modeled_suffix_source(event, symbol)?;
        let (place, boundary, arrival) = if let Some(id) = arrival_event {
            let (at, command) = self.modeled_suffix_arrival(id)?;
            let (place, _) = self
                .lifecycle_arrival_place(&source, command)?
                .ok_or(REVISION)?;
            (
                place,
                source.arrival_boundary(at)?,
                Some((id, at, command.command_id)),
            )
        } else {
            let (_, order) = self.order_snapshot(order_id)?;
            let revision = standing_revision(&order, source.open_at).ok_or(REVISION)?;
            (
                accepted_place(&order, revision)?,
                BarPathBoundary {
                    start: BarPath::open(),
                    include_start: true,
                },
                None,
            )
        };
        let crossing = limit_touch_from(&source.geometry, &place, boundary)?.ok_or(REVISION)?;
        if place.symbol != symbol
            || place.order_id != order_id
            || place.revision_id != revision_id
            || (
                crossing.cursor.segment,
                crossing.cursor.distance_ticks,
                crossing.price_ticks,
            ) != (segment, distance_ticks, price_ticks)
        {
            return Err(REVISION);
        }
        Ok(TouchCandidate { place, arrival })
    }

    pub(super) fn validate_lifecycle_touch_candidate(
        &self,
        event: &CarryEventV1,
        symbol: u32,
        step: &ModeledBarPathSuffixStepV1,
    ) -> FinancialResult<()> {
        self.lifecycle_touch_candidate(event, symbol, step)
            .map(|_| ())
    }

    /// Check the accepted revision from its immutable history, including any
    /// prior revisions that are no longer current after a subsequent amend.
    pub(super) fn verify_lifecycle_touch(
        &self,
        event: &CarryEventV1,
        symbol: u32,
        order: &NativeOrderV1,
        step: &ModeledBarPathSuffixStepV1,
    ) -> FinancialResult<Option<i64>> {
        let candidate = self.lifecycle_touch_candidate(event, symbol, step)?;
        let serial = |id| {
            self.clock
                .registered_dispatch_v1(id)
                .and_then(|(_, serial)| serial)
        };
        let touch_serial = serial(event.event_id).ok_or(REVISION)?;
        let touch_ordinal = self.order_ordinal_at_dispatch(touch_serial)?.0;
        let prior =
            |effective_at, ordinal: Option<crate::orders::lifecycle_v1::EconomicOrdinalV1>| {
                effective_at <= event.economic_at
                    && ordinal.is_some_and(|row| row.0 < touch_ordinal)
            };
        let revision = order
            .lifecycle
            .revision_history()
            .iter()
            .rfind(|row| prior(row.effective_at.0, row.economic_ordinal))
            .copied()
            .ok_or(REVISION)?;
        let canceled = order.lifecycle.command_history().iter().any(|row| {
            matches!(row.request.kind, CommandKindV1::Cancel)
                && row.resolution.is_some_and(|record| {
                    record.outcome == CommandOutcomeV1::Accepted
                        && prior(
                            record.resolution.times.economic.0,
                            record.resolution.economic_ordinal,
                        )
                })
        });
        if canceled || accepted_place(order, revision)? != candidate.place {
            return Err(REVISION);
        }
        if let Some((arrival_event, at, command_id)) = candidate.arrival {
            if revision.effective_at.0 != event.available_at || revision.command.0 != command_id {
                return Err(REVISION);
            }
            let order_state = self.order_execution.as_ref().ok_or(REVISION)?;
            let accepted = order_state
                .reports
                .values()
                .find(|row| {
                    row.report.order_id == candidate.place.order_id
                        && row.report.command_id == command_id
                        && row.report.revision_id == candidate.place.revision_id
                        && row.report.economic_at == event.available_at
                        && matches!(
                            row.report.kind,
                            OrderReportKindV1::Accepted | OrderReportKindV1::Amended
                        )
                })
                .ok_or(REVISION)?;
            let admit = self.economic.get(&accepted.cause).ok_or(REVISION)?;
            if admit.causes != event.causes
                || !matches!(admit.action, CarryActionV1::Order(
                    OrderActionV1::ModeledBarPathSuffixStepV1 {
                        symbol: admitted_symbol,
                        step: ModeledBarPathSuffixStepV1::Admit { arrival_event: admitted },
                        failed: false,
                    }
                    | OrderActionV1::ModeledBarProtectionVisitV1 {
                        symbol: admitted_symbol,
                        action: ModeledBarProtectionActionV1::Plain(
                            ModeledBarPathSuffixStepV1::Admit { arrival_event: admitted },
                        ),
                        failed: false,
                        ..
                    }
                ) if admitted_symbol == symbol && admitted == arrival_event)
                || serial(admit.event_id).is_none_or(|admitted| admitted >= touch_serial)
            {
                return Err(REVISION);
            }
            return Ok(Some(at));
        }
        Ok(None)
    }

    pub(super) fn execute_lifecycle_touch(
        &mut self,
        event: &CarryEventV1,
        symbol: u32,
        source: &Source,
        step: &ModeledBarPathSuffixStepV1,
    ) -> FinancialResult<()> {
        let candidate = self.lifecycle_touch_candidate(event, symbol, step)?;
        let (handle, order) = self.order_snapshot(candidate.place.order_id)?;
        if !order.lifecycle.lifecycle().is_working()
            || !order.lifecycle.current_revision().is_some_and(|revision| {
                revision.id.0 == candidate.place.revision_id
                    && candidate
                        .arrival
                        .is_none_or(|(_, _, command_id)| revision.command.0 == command_id)
            })
        {
            // A later revision, rejected amendment or successful cancellation
            // can invalidate a precomputed candidate without consuming capacity.
            return Ok(());
        }
        self.verify_lifecycle_touch(event, symbol, &order, step)?;
        let ModeledBarPathSuffixStepV1::RevisionTouch { price_ticks, .. } = *step else {
            return Err(REVISION);
        };
        self.fill_modeled_suffix_touch(event, source, handle, order, price_ticks)
    }
}
