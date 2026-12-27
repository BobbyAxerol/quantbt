//! Stream lifecycle around the same CarrySession and received-only callbacks.
use super::*;
use crate::financial_stream::*;
use pyo3::types::{PyBytes, PyDict, PyTuple};
use quantbt_engine::{
    CallerStateV1,
    account::carry::{
        CarryBundleV1, FinancialInputClockV2, FxValidityV1,
        decode_financial_owner_metadata_v2 as decode, encode_financial_owner_metadata_v2 as encode,
        financial_checkpoint_sha256_v2 as digest,
    },
};

fn error(value: impl std::fmt::Display) -> PyErr {
    PyValueError::new_err(format!("financial stream: {value}"))
}
pub(super) fn configuration_hash<T: serde::Serialize>(value: &T) -> PyResult<[u8; 32]> {
    encode(value).map(|bytes| digest(&bytes)).map_err(error)
}
pub(super) fn observation_hash(plan: &Option<FinancialObservationPlan>) -> PyResult<[u8; 32]> {
    let values = plan.as_ref().map(|plan| match plan {
        FinancialObservationPlan::V1(value) => (1u32, value, 1_000_000usize),
        FinancialObservationPlan::V2(value) => (2u32, &value.plan, value.maximum_cells),
    });
    configuration_hash(&values)
}
pub(super) fn check_source(carry: Option<&CarryBundleV1>, source: &str) -> PyResult<()> {
    if !matches!(source, "native" | "recorded_reports") {
        return Err(error("unknown declared order execution source"));
    }
    if carry.is_some_and(|bundle| {
        bundle.events.iter().any(|row| match &row.action {
            CarryActionV1::Order(
                OrderActionV1::ObservedReport { .. }
                | OrderActionV1::ObservedCorrectionGroup(_)
                | OrderActionV1::ObservedCorrectionBatch(_),
            ) => source == "native",
            CarryActionV1::Order(OrderActionV1::Opportunity(_) | OrderActionV1::Liquidity(_)) => {
                source == "recorded_reports"
            }
            _ => false,
        })
    }) {
        return Err(error("recorded execution and native liquidity cannot mix"));
    }
    Ok(())
}
fn set_risk_report_horizon(risk: &mut RiskRequestV1, at: i64) {
    risk.frame.as_of = at;
    if risk.uses_joint_portfolio_margin() || risk.profiles.iter().any(|p| p.method.is_okx_options())
    {
        for scenario in &mut risk.scenarios {
            scenario.frame.as_of = at;
        }
    }
}

pub(super) fn policy_identity(
    risk: &Option<RiskRequestV1>,
    audit: &Option<crate::financial_audit_request::FinancialAuditPlanV1>,
    observations: Option<[u8; 32]>,
    order_features: (bool, bool),
    source: &str,
    committed_risk: bool,
    feedback_delivery: OrderFeedbackDeliveryV1,
) -> PyResult<[u8; 32]> {
    let (orders, algorithms) = order_features;
    let mut risk = risk.clone();
    if let Some(risk) = &mut risk {
        set_risk_report_horizon(risk, 0);
    }
    let modeled_receipts = audit.is_some_and(|plan| plan.modeled_action_receipts);
    let modeled_handoff = audit.is_some_and(|plan| plan.modeled_terminal_handoff);
    let modeled_working = audit.is_some_and(|plan| plan.modeled_working_handoff);
    let audit = audit.map(|p| {
        (
            p.opening_at,
            p.profile_revision,
            p.budget.maximum_operations(),
            p.budget.maximum_cash_postings(),
            p.budget.maximum_position_postings(),
            p.budget.maximum_state_cells(),
            p.maximum_auxiliary_rows,
            p.page_rows,
            p.maximum_page_cells,
        )
    });
    let mut base = configuration_hash(&(risk, audit, observations, orders, algorithms, source))?;
    if modeled_receipts {
        base = configuration_hash(&(base, "financial_modeled_action_receipts_v1"))?;
    }
    if modeled_handoff {
        base = configuration_hash(&(base, crate::financial_transport::MODELED_TERMINAL_HANDOFF))?;
    }
    if modeled_working {
        base = configuration_hash(&(base, crate::financial_transport::MODELED_WORKING_HANDOFF))?;
    }
    if committed_risk {
        base = configuration_hash(&(base, "financial_stream_committed_risk_report_v1"))?;
    }
    match feedback_delivery {
        OrderFeedbackDeliveryV1::Legacy => Ok(base),
        OrderFeedbackDeliveryV1::Sequential => {
            configuration_hash(&(base, "financial_feedback_delivery_v1", SEQUENTIAL_FEEDBACK))
        }
        OrderFeedbackDeliveryV1::SealedBatch => configuration_hash(&(
            base,
            "financial_feedback_delivery_v1",
            SEALED_BATCH_FEEDBACK,
        )),
    }
}
pub(super) fn validate_receipt_only(
    audit: Option<&crate::financial_audit_request::FinancialAuditPlanV1>,
    carry: Option<&CarryBundleV1>,
    operations: &[quantbt_engine::account::native_currency::FinancialOperationV1],
    boundary: &ImportedFinancialBoundaryV1,
) -> PyResult<()> {
    if boundary.modeled_working_orders.is_some() {
        if !audit.is_some_and(|plan| plan.modeled_working_handoff)
            || !operations.is_empty()
            || carry.is_none_or(|bundle| {
                bundle.events.iter().any(|event| {
                    !matches!(
                        &event.action,
                        CarryActionV1::Order(
                            OrderActionV1::Configure { .. }
                                | OrderActionV1::ConfigureRiskObservationsV2(_)
                                | OrderActionV1::Submit(_)
                                | OrderActionV1::Opportunity(_)
                        ) | CarryActionV1::MarkObservation { .. }
                            | CarryActionV1::FxObservation { .. }
                            | CarryActionV1::FxInvalidation { .. }
                    )
                })
            })
        {
            return Err(error(
                "imported modeled working owner requires ordinary orders and price observations",
            ));
        }
        return Ok(());
    }
    if audit.is_some_and(|plan| plan.modeled_terminal_handoff)
        && (!operations.is_empty()
            || carry.is_none_or(|bundle| {
                bundle.events.iter().any(|event| {
                    !matches!(
                        &event.action,
                        CarryActionV1::Order(
                            OrderActionV1::Configure { .. }
                                | OrderActionV1::ConfigureRiskObservationsV2(_)
                        )
                    )
                })
            }))
    {
        return Err(error(
            "imported modeled terminal owner accepts only already-booked client receipts",
        ));
    }
    Ok(())
}
fn before_data(
    request: &Bound<'_, PyAny>,
    before: &Bound<'_, PyAny>,
    clocks: &Bound<'_, PyAny>,
    expected: Option<u64>,
    parent: Option<&AdmissionV2>,
    source: Option<&str>,
) -> PyResult<(String, String, Vec<FinancialInputClockV2>)> {
    let py = request.py();
    let prepared = py
        .import("quantbt.core.financial_stream_binding")?
        .getattr("_native_before_data")?
        .call1((
            before,
            request,
            clocks,
            expected,
            parent.map(|p| hex(&p.before_sha256)),
            parent.map(|p| hex(&p.input_identity)),
            source,
        ))?;
    let (text, mode, rows): (String, String, Vec<(u64, u64, u64)>) = prepared.extract()?;
    if text.len() > MAX_BEFORE_BYTES || !text.is_ascii() {
        return Err(error("before-admission witness byte bound"));
    }
    Ok((
        text,
        mode,
        rows.into_iter()
            .map(
                |(operation_id, source_id, source_sequence)| FinancialInputClockV2 {
                    operation_id,
                    source_id,
                    source_sequence,
                },
            )
            .collect(),
    ))
}

fn imported_boundary(
    request: &Bound<'_, PyAny>,
    before: &Bound<'_, PyAny>,
    prefix: Option<&Bound<'_, PyAny>>,
) -> PyResult<Option<ImportedFinancialBoundaryV1>> {
    if prefix.is_none() && before.call_method0("action_import_identity")?.is_none() {
        return Ok(None);
    }
    let py = request.py();
    let bridge = py.import("quantbt.core.financial_action_import")?;
    type FxRow = (i64, u64, u64, u64, i64, i64, i64, u32, Option<i64>);
    type ClaimRow = (u64, i64, i64, i64, i64, i64, i64, u32);
    type ReceiptRow = (
        u64,
        u64,
        u64,
        i64,
        i64,
        i64,
        i64,
        Vec<u64>,
        Vec<(i64, [i64; 7])>,
    );
    type CashRow = (
        u64,
        u64,
        u64,
        String,
        Option<i64>,
        Vec<i64>,
        i64,
        i64,
        i64,
        Vec<u64>,
        Vec<(i64, i64, [i64; 7])>,
    );
    type Position = (i64, f64, i64);
    type PositionRow = (u64, i64, i64, Position, Position);
    type LegacyBoundary<'py> = (
        i64,
        Bound<'py, PyTuple>,
        Vec<(i64, i64)>,
        Option<Vec<FxRow>>,
    );
    type WorkingBoundary<'py> = (
        i64,
        Bound<'py, PyTuple>,
        Vec<(i64, i64)>,
        Option<Vec<FxRow>>,
        Vec<ClaimRow>,
        Vec<ReceiptRow>,
        Vec<CashRow>,
        Option<Bound<'py, PyBytes>>,
        Option<Bound<'py, PyBytes>>,
    );
    let mut correction = None;
    let mut completed = false;
    let mut cumulative = false;
    let mut modeled_working = false;
    let mut position_rows = Vec::<PositionRow>::new();
    let position_boundary = if bridge.hasattr("_native_imported_owner_boundary_v13")? {
        Some("_native_imported_owner_boundary_v13")
    } else if bridge.hasattr("_native_imported_owner_boundary_v12")? {
        Some("_native_imported_owner_boundary_v12")
    } else if bridge.hasattr("_native_imported_owner_boundary_v11")? {
        Some("_native_imported_owner_boundary_v11")
    } else if bridge.hasattr("_native_imported_owner_boundary_v10")? {
        Some("_native_imported_owner_boundary_v10")
    } else {
        None
    };
    let has_v9 = bridge.hasattr("_native_imported_owner_boundary_v9")?;
    let (opening_at, profiles, closed, fx, claims, receipts, cash, orders, working) =
        if position_boundary.is_some()
            || has_v9
            || bridge.hasattr("_native_imported_owner_boundary_v8")?
        {
            let (boundary, body, complete, cumulative_history) = if position_boundary
                == Some("_native_imported_owner_boundary_v13")
            {
                let (boundary, body, complete, cumulative, rows, modeled) = bridge
                    .getattr("_native_imported_owner_boundary_v13")?
                    .call1((before, request, prefix))?
                    .extract::<(
                        WorkingBoundary<'_>,
                        Option<Bound<'_, PyBytes>>,
                        bool,
                        bool,
                        Vec<PositionRow>,
                        bool,
                    )>()?;
                position_rows = rows;
                modeled_working = modeled;
                (boundary, body, complete, cumulative)
            } else if let Some(method) = position_boundary {
                let (boundary, body, complete, cumulative, rows) = bridge
                    .getattr(method)?
                    .call1((before, request, prefix))?
                    .extract::<(
                        WorkingBoundary<'_>,
                        Option<Bound<'_, PyBytes>>,
                        bool,
                        bool,
                        Vec<PositionRow>,
                    )>()?;
                position_rows = rows;
                (boundary, body, complete, cumulative)
            } else if has_v9 {
                bridge
                    .getattr("_native_imported_owner_boundary_v9")?
                    .call1((before, request, prefix))?
                    .extract::<(WorkingBoundary<'_>, Option<Bound<'_, PyBytes>>, bool, bool)>()?
            } else {
                let (boundary, body, complete) = bridge
                    .getattr("_native_imported_owner_boundary_v8")?
                    .call1((before, request, prefix))?
                    .extract::<(WorkingBoundary<'_>, Option<Bound<'_, PyBytes>>, bool)>()?;
                (boundary, body, complete, false)
            };
            correction = body
                .map(|value| {
                    quantbt_engine::account::carry::ImportedCorrectionHandoffV1::decode(
                        value.as_bytes(),
                    )
                    .map_err(error)
                })
                .transpose()?;
            completed = complete;
            cumulative = cumulative_history;
            if completed && correction.is_none() {
                return Err(error("completed correction requires its native journal"));
            }
            boundary
        } else if bridge.hasattr("_native_imported_owner_boundary_v7")? {
            let result = bridge
                .getattr("_native_imported_owner_boundary_v7")?
                .call1((before, request, prefix))?;
            let (boundary, body) =
                result.extract::<(WorkingBoundary<'_>, Option<Bound<'_, PyBytes>>)>()?;
            correction = body
                .map(|value| {
                    quantbt_engine::account::carry::ImportedCorrectionHandoffV1::decode(
                        value.as_bytes(),
                    )
                    .map_err(error)
                })
                .transpose()?;
            boundary
        } else if bridge.hasattr("_native_imported_owner_boundary_v6")? {
            let result = bridge
                .getattr("_native_imported_owner_boundary_v6")?
                .call1((before, request, prefix))?;
            result.extract::<(
                i64,
                Bound<'_, PyTuple>,
                Vec<(i64, i64)>,
                Option<Vec<FxRow>>,
                Vec<ClaimRow>,
                Vec<ReceiptRow>,
                Vec<CashRow>,
                Option<Bound<'_, PyBytes>>,
                Option<Bound<'_, PyBytes>>,
            )>()?
        } else if bridge.hasattr("_native_imported_owner_boundary_v5")? {
            let result = bridge
                .getattr("_native_imported_owner_boundary_v5")?
                .call1((before, request, prefix))?;
            let (opening, profiles, closed, fx, claims, receipts, cash, orders) = result
                .extract::<(
                    i64,
                    Bound<'_, PyTuple>,
                    Vec<(i64, i64)>,
                    Option<Vec<FxRow>>,
                    Vec<ClaimRow>,
                    Vec<ReceiptRow>,
                    Vec<CashRow>,
                    Option<Bound<'_, PyBytes>>,
                )>()?;
            (
                opening, profiles, closed, fx, claims, receipts, cash, orders, None,
            )
        } else if bridge.hasattr("_native_imported_owner_boundary_v4")? {
            let result = bridge
                .getattr("_native_imported_owner_boundary_v4")?
                .call1((before, request, prefix))?;
            let (opening, profiles, closed, fx, claims, receipts, cash) = result.extract::<(
                i64,
                Bound<'_, PyTuple>,
                Vec<(i64, i64)>,
                Option<Vec<FxRow>>,
                Vec<ClaimRow>,
                Vec<ReceiptRow>,
                Vec<CashRow>,
            )>()?;
            (
                opening, profiles, closed, fx, claims, receipts, cash, None, None,
            )
        } else if bridge.hasattr("_native_imported_owner_boundary_v3")? {
            let result = bridge
                .getattr("_native_imported_owner_boundary_v3")?
                .call1((before, request, prefix))?;
            let (opening, profiles, closed, fx, claims, receipts) = result.extract::<(
                i64,
                Bound<'_, PyTuple>,
                Vec<(i64, i64)>,
                Option<Vec<FxRow>>,
                Vec<ClaimRow>,
                Vec<ReceiptRow>,
            )>()?;
            (
                opening,
                profiles,
                closed,
                fx,
                claims,
                receipts,
                Vec::new(),
                None,
                None,
            )
        } else if bridge.hasattr("_native_imported_owner_boundary_v2")? {
            let result = bridge
                .getattr("_native_imported_owner_boundary_v2")?
                .call1((before, request, prefix))?;
            let (opening, profiles, closed, fx, claims) = result.extract::<(
                i64,
                Bound<'_, PyTuple>,
                Vec<(i64, i64)>,
                Option<Vec<FxRow>>,
                Vec<ClaimRow>,
            )>()?;
            (
                opening,
                profiles,
                closed,
                fx,
                claims,
                Vec::new(),
                Vec::new(),
                None,
                None,
            )
        } else {
            let (opening_at, profiles, closed, fx): LegacyBoundary<'_> = bridge
                .getattr("_native_imported_owner_boundary")?
                .call1((before, request, prefix))?
                .extract()?;
            (
                opening_at,
                profiles,
                closed,
                fx,
                Vec::new(),
                Vec::new(),
                Vec::new(),
                None,
                None,
            )
        };
    let profiles = profiles
        .iter()
        .map(|profile| crate::product_request::profile(&profile))
        .collect::<PyResult<_>>()?;
    let closed = closed
        .into_iter()
        .map(|(account, instrument)| {
            Ok((
                crate::financial_request::physical(account)?,
                crate::financial_request::instrument(instrument)?,
            ))
        })
        .collect::<PyResult<_>>()?;
    let fx = if let Some(rows) = fx {
        let seeds = rows
            .into_iter()
            .map(
                |(
                    asset,
                    event_id,
                    source_id,
                    source_sequence,
                    economic_at,
                    available_at,
                    received_at,
                    revision,
                    invalid_reason,
                )| {
                    Ok(FxValidityV1 {
                        asset: crate::financial_request::currency(asset)?,
                        event_id,
                        source_id,
                        source_sequence,
                        economic_at,
                        available_at,
                        received_at,
                        revision,
                        invalid_reason: invalid_reason
                            .map(TryInto::try_into)
                            .transpose()
                            .map_err(error)?,
                    })
                },
            )
            .collect::<PyResult<_>>()?;
        Some(ImportedFxBoundaryV1::new(seeds).map_err(error)?)
    } else {
        None
    };
    let parse_claim = |(
        id,
        account,
        instrument,
        currency,
        remaining,
        amount,
        earliest_payment,
        revision,
    ): ClaimRow| {
        Ok::<_, PyErr>((
            id,
            quantbt_engine::account::products::ProductClaimV1 {
                account: crate::financial_request::physical(account)?,
                instrument: crate::financial_request::instrument(instrument)?,
                currency: crate::financial_request::currency(currency)?,
                remaining,
                amount,
                earliest_payment,
                revision,
            },
        ))
    };
    let dormant = if bridge.hasattr("_native_imported_dormant_product_claims_v1")? {
        bridge
            .getattr("_native_imported_dormant_product_claims_v1")?
            .call1((before, request, prefix))?
            .extract::<Vec<ClaimRow>>()?
            .into_iter()
            .map(parse_claim)
            .collect::<PyResult<_>>()?
    } else {
        Vec::new()
    };
    let claims = claims
        .into_iter()
        .map(parse_claim)
        .collect::<PyResult<_>>()?;
    let products = ImportedProductBoundaryV1::new(profiles, closed)
        .and_then(|boundary| {
            boundary.with_correction_claims(
                claims,
                opening_at,
                correction.as_ref().filter(|_| completed),
            )
        })
        .and_then(|boundary| {
            boundary.with_dormant_claims(
                dormant,
                opening_at,
                correction.as_ref().filter(|_| completed),
            )
        })
        .map_err(error)?;
    let receipts = receipts
        .into_iter()
        .map(
            |(
                predecessor_event,
                original_event,
                source_event,
                owner,
                economic_at,
                available_at,
                received_at,
                operation_ids,
                rows,
            )| {
                let account = crate::financial_request::physical(owner)?;
                let effects = rows
                    .into_iter()
                    .map(|(currency, fields)| receipt_effect(account, currency, fields))
                    .collect::<PyResult<_>>()?;
                Ok(
                    quantbt_engine::orders::execution_v1::ImportedProductReceiptV1 {
                        predecessor_event,
                        original_event,
                        source_event,
                        account,
                        economic_at,
                        available_at,
                        received_at,
                        operation_ids,
                        effects,
                    },
                )
            },
        )
        .collect::<PyResult<_>>()?;
    use quantbt_engine::orders::execution_v1::{
        ImportedCashReceiptKindV1 as Kind, ImportedCashReceiptV1,
    };
    let cash_receipts = cash
        .into_iter()
        .map(
            |(
                predecessor_event,
                original_event,
                source_event,
                kind,
                account,
                affected,
                economic_at,
                available_at,
                received_at,
                operation_ids,
                rows,
            )| {
                let kind = match kind.as_str() {
                    "product" => Kind::Product,
                    "funding" => Kind::Funding,
                    "transfer" => Kind::Transfer,
                    "position" => Kind::Position,
                    "position_correction" => Kind::PositionCorrection,
                    "position_claim_correction" => Kind::PositionClaimCorrection,
                    "product_expiry" => Kind::ProductExpiry,
                    _ => return Err(error("invalid imported cash receipt kind")),
                };
                Ok(ImportedCashReceiptV1 {
                    predecessor_event,
                    original_event,
                    source_event,
                    kind,
                    economic_at,
                    available_at,
                    received_at,
                    operation_ids,
                    account: account
                        .map(crate::financial_request::physical)
                        .transpose()?,
                    affected: affected
                        .into_iter()
                        .map(crate::financial_request::physical)
                        .collect::<PyResult<_>>()?,
                    effects: rows
                        .into_iter()
                        .map(|(owner, currency, fields)| {
                            receipt_effect(
                                crate::financial_request::physical(owner)?,
                                currency,
                                fields,
                            )
                        })
                        .collect::<PyResult<_>>()?,
                })
            },
        )
        .collect::<PyResult<_>>()?;
    use quantbt_engine::account::native_currency::{
        FinancialPositionEffectV1, FinancialPositionV1,
    };
    let mut position_receipts = std::collections::BTreeMap::new();
    let position = |(lots, average_entry, realized_native_count): Position| FinancialPositionV1 {
        lots,
        average_entry,
        realized_native_count,
    };
    for (event, owner, instrument, before, after) in position_rows {
        let key = (
            crate::financial_request::physical(owner)?,
            crate::financial_request::instrument(instrument)?,
        );
        let effect = FinancialPositionEffectV1 {
            key,
            before: position(before),
            after: position(after),
        };
        if position_receipts.insert(event, effect).is_some() {
            return Err(error("duplicate imported position receipt"));
        }
    }
    let terminal_orders = orders
        .map(|body| {
            quantbt_engine::orders::execution_v1::TerminalOrderFeedbackV1::decode(body.as_bytes())
                .map_err(error)
        })
        .transpose()?;
    let modeled_working_orders = if modeled_working {
        if completed || cumulative || correction.is_some() {
            return Err(error(
                "modeled working handoff requires its own native book",
            ));
        }
        let body = working
            .as_ref()
            .ok_or_else(|| error("missing modeled working handoff"))?;
        Some(
            quantbt_engine::orders::execution_v1::ModeledWorkingOrderHandoffV1::decode(
                body.as_bytes(),
            )
            .map_err(error)?,
        )
    } else {
        None
    };
    let working_orders = working
        .filter(|_| !modeled_working)
        .map(|body| {
            quantbt_engine::orders::execution_v1::WorkingOrderHandoffV1::decode_history(
                body.as_bytes(),
                completed,
            )
            .map_err(error)
        })
        .transpose()?;
    use quantbt_engine::orders::lifecycle_v1::ReportModeV1;
    if cumulative
        != working_orders
            .as_ref()
            .is_some_and(|body| body.report_mode() == Some(ReportModeV1::Cumulative))
        || cumulative && correction.is_none()
    {
        return Err(error(
            "imported cumulative order history requires its sealed native journal",
        ));
    }
    let funding = if bridge.hasattr("_native_imported_funding_boundary_v1")? {
        let body = bridge
            .getattr("_native_imported_funding_boundary_v1")?
            .call1((before, prefix))?
            .extract::<Option<Bound<'_, PyBytes>>>()?;
        body.map(|value| {
            quantbt_engine::account::carry::ImportedFundingBoundaryV3::decode(value.as_bytes())
                .map_err(error)
        })
        .transpose()?
    } else {
        None
    };
    let product_lifecycle = if bridge.hasattr("_native_imported_product_lifecycle_boundary_v1")? {
        let body = bridge
            .getattr("_native_imported_product_lifecycle_boundary_v1")?
            .call1((before, prefix))?
            .extract::<Option<Bound<'_, PyBytes>>>()?;
        body.map(|value| {
            quantbt_engine::account::carry::ImportedProductLifecycleV1::decode(value.as_bytes())
                .map_err(error)
        })
        .transpose()?
    } else {
        None
    };
    let spent = bridge
        .getattr("_native_imported_spent_identities_v1")?
        .call1((before, prefix))?
        .extract::<Vec<(u64, u64, u32)>>()?;
    Ok(Some(ImportedFinancialBoundaryV1 {
        opening_at,
        products,
        fx,
        receipts,
        cash_receipts,
        position_receipts,
        terminal_orders,
        working_orders,
        modeled_working_orders,
        correction,
        funding,
        product_lifecycle,
        spent: std::sync::Arc::new(
            quantbt_engine::account::native_currency::SpentIdentitiesV1::new(spent),
        ),
    }))
}

fn receipt_effect(
    account: quantbt_domain::ids::AccountId,
    currency: i64,
    [
        available,
        reserved,
        locked,
        principal,
        interest,
        receivable,
        payable,
    ]: [i64; 7],
) -> PyResult<FinancialBalanceEffectV1> {
    Ok(FinancialBalanceEffectV1 {
        key: (account, crate::financial_request::currency(currency)?),
        before: NativeBalanceV1::default(),
        after: NativeBalanceV1 {
            available,
            reserved,
            locked,
            principal,
            interest,
            receivable,
            payable,
        },
    })
}
#[derive(serde::Serialize, serde::Deserialize)]
struct SavedDriverV2 {
    metadata: StreamMetadataV2,
    done: bool,
    callback_submissions: Option<u64>,
}
impl FinancialFeedbackOwner {
    pub(crate) fn new_stream_v2(
        request: &Bound<'_, PyAny>,
        before: &Bound<'_, PyAny>,
        prefix: Option<&Bound<'_, PyAny>>,
        feedback_delivery: OrderFeedbackDeliveryV1,
    ) -> PyResult<Self> {
        let clocks = PyTuple::empty(request.py());
        let (text, source, _) = before_data(request, before, clocks.as_any(), None, None, None)?;
        let imported = imported_boundary(request, before, prefix)?;
        let mut owner =
            Self::new_owner(request, Some(&source), imported.as_ref(), feedback_delivery)?;
        let input = owner
            .session
            .begin_financial_input_stream_v2()
            .map_err(error)?;
        let row = AdmissionV2 {
            before_sha256: digest(text.as_bytes()),
            before_json: text,
            generation: 0,
            input_identity: input.current_input_identity(),
            horizon: input.horizon(),
            sealed_through: None,
            financial_events: None,
            carry_events: None,
            duplicate_inputs: None,
        };
        let metadata = StreamMetadataV2 {
            root_identity: input.root_identity(),
            root_driver_policy: owner.root_driver_policy.unwrap(),
            execution_source: source,
            admissions: vec![row],
            finalized: false,
        };
        encode(&SavedDriverV2 {
            metadata: metadata.clone(),
            done: false,
            callback_submissions: Some(0),
        })
        .map_err(error)?;
        owner.stream = Some(FinancialStreamDriverV2 {
            input,
            metadata,
            imported,
        });
        Ok(owner)
    }

    pub(crate) fn append_stream_v2<'py>(
        &mut self,
        py: Python<'py>,
        request: &Bound<'_, PyAny>,
        before: &Bound<'_, PyAny>,
        clocks: &Bound<'_, PyAny>,
        expected: u64,
    ) -> PyResult<Bound<'py, PyDict>> {
        if self.failed {
            return Err(error("failed stream cannot append"));
        }
        let stream = self
            .stream
            .as_ref()
            .ok_or_else(|| error("owner is not a V2 stream"))?;
        stream.metadata.validate(&stream.input)?;
        let current = stream.input.generation();
        let retry = expected.checked_add(1) == Some(current);
        if expected != current && !retry {
            return Err(error("stale stream generation"));
        }
        if !retry
            && (stream.metadata.finalized || stream.metadata.admissions.len() >= MAX_ADMISSIONS)
        {
            return Err(error("stream is finalized or admission history is full"));
        }
        let parent = stream
            .metadata
            .admissions
            .get(expected as usize)
            .ok_or_else(|| error("missing admission parent"))?;
        let (text, source, clocks) = before_data(
            request,
            before,
            clocks,
            Some(expected),
            Some(parent),
            Some(&stream.metadata.execution_source),
        )?;
        if retry && stream.metadata.admissions.last().unwrap().before_json != text {
            return Err(error("conflicting admission retry witness"));
        }
        let crate::financial_replay::LoweredFinancialRequestV1 {
            financial,
            carry,
            risk,
            committed_stream_risk,
            recorded_order_risk,
            joint_order_risk,
            has_orders,
            observations,
            audit,
        } = crate::financial_replay::lower_request(
            request,
            stream
                .imported
                .as_ref()
                .and_then(|boundary| boundary.working_book()),
            true,
        )?;
        if self.feedback_delivery == OrderFeedbackDeliveryV1::Legacy
            && crate::financial_replay::has_modeled_bar_lifecycle(carry.as_ref())
        {
            return Err(error(
                "modeled BAR path lifecycle requires explicit causal feedback delivery",
            ));
        }
        check_source(carry.as_ref(), &source)?;
        let algorithms = source == "recorded_reports"
            && carry.as_ref().is_some_and(|b| {
                b.events.iter().any(|row| {
                    matches!(
                        &row.action,
                        CarryActionV1::Order(OrderActionV1::ConfigureAlgorithms(_))
                    )
                })
            });
        if recorded_order_risk != self.recorded_order_risk
            || joint_order_risk != self.joint_order_risk
            || policy_identity(
                &risk,
                &audit,
                Some(observation_hash(&observations)?),
                (has_orders, algorithms),
                &source,
                committed_stream_risk,
                self.feedback_delivery,
            )? != stream.metadata.root_driver_policy
        {
            return Err(error(
                "changed immutable observation/risk/audit/execution policy",
            ));
        }
        let horizon = financial.valuation.as_of;
        let mut staged = stream.metadata.clone();
        if !retry {
            let generation = expected
                .checked_add(1)
                .ok_or_else(|| error("generation overflow"))?;
            staged.admissions.push(AdmissionV2 {
                before_sha256: digest(text.as_bytes()),
                before_json: text,
                generation,
                input_identity: [0; 32],
                horizon,
                sealed_through: Some(i64::MAX),
                financial_events: Some(usize::MAX),
                carry_events: Some(usize::MAX),
                duplicate_inputs: Some(usize::MAX),
            });
            // Worst-size receipt and full driver state must fit before native
            // admission. No financial work or target mutation has occurred.
            encode(&SavedDriverV2 {
                metadata: staged.clone(),
                done: false,
                callback_submissions: self.callback_submissions,
            })
            .map_err(error)?;
        }
        let mut carry =
            carry.ok_or_else(|| error("stream requires an explicit causal clock budget"))?;
        if let Some(boundary) = &stream.imported {
            validate_receipt_only(
                audit.as_ref(),
                Some(&carry),
                &financial.operations,
                boundary,
            )?;
            boundary
                .attach_receipts(&mut carry, &financial.operations)
                .map_err(error)?;
            boundary
                .validate_inputs(&financial.operations, &carry.events)
                .map_err(error)?;
        }
        let stream = self.stream.as_mut().unwrap();
        let products = stream.imported.as_ref().map(|boundary| &boundary.products);
        let receipt = self
            .session
            .append_financial_inputs_with_product_boundary_v2(
                &mut stream.input,
                financial,
                carry,
                &clocks,
                expected,
                products,
            )
            .map_err(error)?;
        if !retry {
            staged.admissions.last_mut().unwrap().complete(&receipt);
            stream.metadata = staged;
            self.horizon = horizon;
            self.final_risk = risk;
            self.audit = audit;
            self.done = false;
            self.audit_observation.take();
        }
        self.stream
            .as_ref()
            .unwrap()
            .metadata
            .admissions
            .last()
            .unwrap()
            .dictionary(py)
    }

    pub(crate) fn stream_metadata_v2<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let stream = self
            .stream
            .as_ref()
            .ok_or_else(|| error("owner is not a V2 stream"))?;
        stream.metadata.validate(&stream.input)?;
        stream.metadata.dictionary(py)
    }
    pub(crate) fn stream_state_v2<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let stream = self
            .stream
            .as_ref()
            .ok_or_else(|| error("owner is not a V2 stream"))?;
        let out = PyDict::new(py);
        out.set_item("schema", "quantbt.financial_input_stream_state.v2")?;
        out.set_item("root_identity", hex(&stream.input.root_identity()))?;
        out.set_item("generation", stream.input.generation())?;
        out.set_item("horizon", stream.input.horizon())?;
        out.set_item(
            "input_identity",
            hex(&stream.input.current_input_identity()),
        )?;
        out.set_item("execution_source", &stream.metadata.execution_source)?;
        out.set_item("finalized", stream.metadata.finalized)?;
        Ok(out)
    }
    pub(crate) fn stream_admission_v2<'py>(
        &self,
        py: Python<'py>,
        generation: u64,
    ) -> PyResult<Bound<'py, PyDict>> {
        let stream = self
            .stream
            .as_ref()
            .ok_or_else(|| error("owner is not a V2 stream"))?;
        let index =
            usize::try_from(generation).map_err(|_| error("invalid admission generation"))?;
        stream
            .metadata
            .admissions
            .get(index)
            .ok_or_else(|| error("unknown admission generation"))?
            .dictionary(py)
    }
    pub(super) fn stream_observation_v2(&self) -> Option<FinancialStreamObservationV2> {
        self.stream.as_ref().map(|stream| {
            let work = self.session.actual_work_snapshot();
            FinancialStreamObservationV2 {
                metadata: stream.metadata.clone(),
                account_owner: work.account_owner,
                account_generation: work.account_generation,
                frontier: self.done.then_some(self.horizon),
                chunk_complete: self.done && !self.failed,
            }
        })
    }
    pub(crate) fn finalize_stream_v2(&mut self, py: Python<'_>) -> PyResult<()> {
        if !self.done || self.failed {
            return Err(error("finalization requires a healthy completed chunk"));
        }
        let stream = self
            .stream
            .as_ref()
            .ok_or_else(|| error("owner is not a V2 stream"))?;
        if stream.metadata.finalized {
            return Ok(());
        }
        // A bounded chunk can still append to the common public horizon.
        // This admission error must not terminate either comparison arm.
        self.check_bar_finalization()?;
        if let Err(failure) = self.session.finish_observations(self.horizon) {
            self.failed = true;
            return Err(self.error_with_partial(py, failure));
        }
        self.stream.as_mut().unwrap().metadata.finalized = true;
        self.audit_observation.take();
        Ok(())
    }
    pub(crate) fn durable_stream_v2<'py>(
        &self,
        py: Python<'py>,
        caller: CallerStateV1,
    ) -> PyResult<Bound<'py, PyBytes>> {
        if self.failed {
            return Err(error("failed stream cannot resume"));
        }
        let stream = self
            .stream
            .as_ref()
            .ok_or_else(|| error("owner is not a V2 stream"))?;
        stream.metadata.validate(&stream.input)?;
        let metadata = encode(&SavedDriverV2 {
            metadata: stream.metadata.clone(),
            done: self.done,
            callback_submissions: self.callback_submissions,
        })
        .map_err(error)?;
        let bytes = self
            .session
            .durable_financial_stream_checkpoint_v2(&stream.input, DRIVER_SCHEMA, &metadata, caller)
            .map_err(error)?;
        Ok(PyBytes::new(py, &bytes))
    }
    pub(crate) fn restore_stream_v2<'py>(
        &mut self,
        py: Python<'py>,
        bytes: &[u8],
        expected_sha: &[u8],
        schema: &str,
    ) -> PyResult<Bound<'py, PyBytes>> {
        if self.done
            || self.failed
            || self.callback_submissions != Some(0)
            || self.audit_observation.get().is_some()
        {
            return Err(error("restore target driver is not pristine"));
        }
        let root = self
            .stream
            .as_ref()
            .ok_or_else(|| error("restore target is not a V2 stream"))?;
        let sha: [u8; 32] = expected_sha
            .try_into()
            .map_err(|_| error("expected full packet SHA256 bytes required"))?;
        let checkpoint = self
            .session
            .decode_financial_stream_checkpoint_v2(&root.input, bytes, sha, DRIVER_SCHEMA, schema)
            .map_err(error)?;
        let state: SavedDriverV2 = decode(checkpoint.owner_metadata()).map_err(error)?;
        state.metadata.validate(checkpoint.stream())?;
        if state.metadata.root_driver_policy != root.metadata.root_driver_policy
            || state.metadata.execution_source != root.metadata.execution_source
            || state.metadata.admissions[0].before_sha256
                != root.metadata.admissions[0].before_sha256
            || state.done && checkpoint.frontier() != Some(checkpoint.stream().horizon())
            || state.metadata.finalized && !state.done
        {
            return Err(error(
                "restored driver/root provenance or completion mismatch",
            ));
        }
        if let Some(boundary) = &root.imported {
            checkpoint
                .validate_imported_opening_frontier(boundary.opening_at)
                .map_err(error)?;
            checkpoint
                .validate_imported_product_boundary(&boundary.products)
                .map_err(error)?;
            if let Some(fx) = &boundary.fx {
                checkpoint
                    .validate_imported_fx_boundary(fx, &self.session)
                    .map_err(error)?;
            }
        }
        let spent = root
            .imported
            .as_ref()
            .map(|boundary| std::sync::Arc::clone(&boundary.spent));
        if let Some(spent) = &spent {
            checkpoint
                .validate_imported_spent_identities(spent)
                .map_err(error)?;
        }
        let horizon = checkpoint.stream().horizon();
        let mut risk = self.final_risk.clone();
        if let Some(risk) = &mut risk {
            set_risk_report_horizon(risk, horizon);
        }
        let mut audit = self.audit;
        if let Some(audit) = &mut audit {
            audit.as_of = horizon;
        }
        let (caller, input) = self
            .session
            .restore_financial_stream_checkpoint_v2(&root.input, checkpoint, DRIVER_SCHEMA, schema)
            .map_err(error)?;
        if let Some(spent) = spent {
            self.session.bind_spent_identities(spent).map_err(error)?;
        }
        let imported = self.stream.as_mut().unwrap().imported.take();
        self.stream = Some(FinancialStreamDriverV2 {
            input,
            metadata: state.metadata,
            imported,
        });
        self.done = state.done;
        self.horizon = horizon;
        self.final_risk = risk;
        self.audit = audit;
        self.callback_submissions = state.callback_submissions;
        self.callback_work_baseline = state.callback_submissions;
        Ok(PyBytes::new(py, caller.bytes()))
    }
}
