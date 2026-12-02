//! Cold response lowering; no financial session is created by this module.
use super::{external, guards::SETUP_ID, internal, limits::Limits, parse::*};
use pyo3::prelude::*;
use quantbt_engine::{account::carry::*, orders::execution_v1::*};

pub(super) fn plan(bundle: &Bound<'_, PyAny>) -> PyResult<Option<OrderBusinessResponsePlanV1>> {
    let Some(value) = optional_attr(bundle, "business_response_plan")?.filter(|v| !v.is_none())
    else {
        return Ok(None);
    };
    if unsigned(&value, "schema_version")? != 1
        || text(&value, "fidelity")? != "declared_modeled_business_responses_v1"
    {
        return Err(error("unsupported business response schema/fidelity"));
    }
    let mut responses = Vec::new();
    for row in rows(&value, "responses", 4096)?.iter() {
        responses.push(OrderBusinessResponseV1 {
            event_id: bounded(&row, "event_id", 0, SETUP_ID - 1)?,
            source_id: bounded(&row, "source_id", 1, (1 << 63) - 1)?,
            source_sequence: unsigned(&row, "source_sequence")?,
            economic_at: signed(&row, "economic_at")?,
            effective_at: signed(&row, "effective_at")?,
            available_at: signed(&row, "available_at")?,
            received_at: signed(&row, "received_at")?,
            microstep: small(&row, "microstep")?,
            command_id: unsigned(&row, "command_id")?,
            order_id: bounded(&row, "order_id", 0, i64::MAX as u64)?,
            revision_id: unsigned(&row, "revision_id")?,
            outcome: match text(&row, "outcome")?.as_str() {
                "place_accepted" => OrderBusinessOutcomeV1::PlaceAccepted,
                "place_rejected" => OrderBusinessOutcomeV1::PlaceRejected,
                "place_rate_limited" => OrderBusinessOutcomeV1::PlaceRateLimited,
                "cancel_rejected" => OrderBusinessOutcomeV1::CancelRejected,
                "cancel_accepted" => OrderBusinessOutcomeV1::CancelAccepted,
                "amend_accepted" => OrderBusinessOutcomeV1::AmendAccepted,
                "amend_rejected" => OrderBusinessOutcomeV1::AmendRejected,
                _ => return Err(error("unsupported business response outcome")),
            },
        });
    }
    let plan = OrderBusinessResponsePlanV1 {
        responses,
        capture_frontiers: flag(&value, "capture_frontiers")?,
        maximum_frontiers: bounded(&value, "maximum_frontiers", 1, 4096)? as usize,
    };
    plan.validate()
        .map_err(|e| error(format!("business response plan: {e:?}")))?;
    Ok(Some(plan))
}

pub(super) fn merge(
    bundle: &Bound<'_, PyAny>,
    plan: OrderBusinessResponsePlanV1,
    started_at: i64,
    final_horizon: Option<i64>,
    limits: Limits,
    added: &mut Vec<CarryEventV1>,
) -> PyResult<()> {
    const BUSINESS_SETUP_ID: u64 = SETUP_ID + (1 << 51);
    let value = bundle.getattr("business_response_plan")?;
    for row in rows(&value, "responses", 4096)?.iter() {
        // A stream seals the whole authored plan with its root. The native
        // clock applies effects and releases feedback only at their own frontiers.
        let received = signed(&row, "received_at")?;
        if signed(&row, "effective_at")? < started_at
            || final_horizon.is_some_and(|end| received > end)
        {
            return Err(error("business response outside financial horizon"));
        }
        let mut event = external(
            &row,
            OrderActionV1::BusinessResponse {
                response_event_id: unsigned(&row, "event_id")?,
            },
            started_at,
            limits,
        )?;
        event.causes.push(BUSINESS_SETUP_ID);
        if optional_attr(&row, "maintenance_event_id")?.is_some() {
            event
                .causes
                .push(bounded(&row, "maintenance_event_id", 1, SETUP_ID - 1)?);
        }
        added.push(event);
    }
    for event in added.iter_mut().filter(|event| event.event_id != SETUP_ID) {
        if !event.causes.contains(&BUSINESS_SETUP_ID) {
            event.causes.push(BUSINESS_SETUP_ID);
        }
    }
    added.push(internal(
        BUSINESS_SETUP_ID,
        started_at,
        OrderActionV1::ConfigureBusinessResponses(plan),
    ));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn bundle<'py>(py: Python<'py>, outcome: &str) -> Bound<'py, PyAny> {
        let namespace = py
            .import("types")
            .unwrap()
            .getattr("SimpleNamespace")
            .unwrap();
        let row = namespace.call0().unwrap();
        for (name, value) in [
            ("event_id", 20),
            ("source_id", 20),
            ("source_sequence", 0),
            ("economic_at", 4),
            ("effective_at", 5),
            ("available_at", 5),
            ("received_at", 6),
            ("microstep", 0),
            ("command_id", 10),
            ("order_id", 11),
            ("revision_id", 1),
        ] {
            row.setattr(name, value).unwrap();
        }
        row.setattr("outcome", outcome).unwrap();
        let plan = namespace.call0().unwrap();
        plan.setattr("schema_version", 1).unwrap();
        plan.setattr("fidelity", "declared_modeled_business_responses_v1")
            .unwrap();
        plan.setattr("capture_frontiers", true).unwrap();
        plan.setattr("maximum_frontiers", 16).unwrap();
        plan.setattr("responses", pyo3::types::PyTuple::new(py, [row]).unwrap())
            .unwrap();
        let bundle = namespace.call0().unwrap();
        bundle.setattr("business_response_plan", plan).unwrap();
        bundle
    }

    #[test]
    fn all_declared_outcomes_lower_without_financial_quantities() {
        Python::initialize();
        Python::attach(|py| {
            for outcome in [
                "place_accepted",
                "place_rejected",
                "cancel_accepted",
                "cancel_rejected",
            ] {
                let value = plan(&bundle(py, outcome)).unwrap().unwrap();
                assert_eq!(value.responses[0].command_id, 10);
                assert_eq!(value.responses[0].effective_at, 5);
                assert_eq!(value.responses[0].received_at, 6);
            }
            assert!(plan(&bundle(py, "fill")).is_err());
        });
    }

    #[test]
    fn unknown_fidelity_schema_and_boolean_counts_are_rejected_cold() {
        Python::initialize();
        Python::attach(|py| {
            let value = bundle(py, "place_rejected");
            let input = value.getattr("business_response_plan").unwrap();
            input.setattr("maximum_frontiers", true).unwrap();
            assert!(plan(&value).is_err());
            input.setattr("maximum_frontiers", 16).unwrap();
            input.setattr("fidelity", "venue_observed").unwrap();
            assert!(plan(&value).is_err());
            input
                .setattr("fidelity", "declared_modeled_business_responses_v1")
                .unwrap();
            input.setattr("schema_version", 2).unwrap();
            assert!(plan(&value).is_err());
        });
    }
}
