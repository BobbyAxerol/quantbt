use super::*;
use quantbt_engine::account::native_currency::FinancialAdmissionV1;

pub(super) fn policy(
    bundle: &Bound<'_, PyAny>,
    native: &FinancialReplayRequestV1,
    risk: Option<&RiskRequestV1>,
    carry: Option<&CarryBundleV1>,
    instruments: &[OrderInstrumentBindingV1],
) -> PyResult<Option<CampaignEntrySlotsV1>> {
    if optional_attr(bundle, "maximum_entry_slots")?.is_none() {
        return Ok(None);
    }
    let class = bundle
        .py()
        .import("quantbt.core.order_execution")?
        .getattr("CampaignEntryOrderBundleV1")?;
    if !bundle.get_type().is(&class) {
        return Err(error(
            "campaign slots require exact CampaignEntryOrderBundleV1",
        ));
    }
    bundle.call_method0("__post_init__")?;
    let [binding] = instruments else {
        return Err(error("campaign slots require one position symbol"));
    };
    if !matches!(binding.kind, OrderInstrumentKindV1::Position { .. })
        || native.admission != FinancialAdmissionV1::ModelProposal
        || native.plan.accounts.len() != 1
        || !native.opening.positions.is_empty()
        || !native.opening.reservations.is_empty()
        || !native.operations.is_empty()
        || carry.is_some_and(|bundle| !bundle.events.is_empty())
        || risk.is_some_and(|risk| !risk.commitments.is_empty() || risk.planner.is_some())
    {
        return Err(error(
            "campaign slots require one initially flat modeled account with exclusive orders",
        ));
    }
    Ok(Some(CampaignEntrySlotsV1 {
        account: *native
            .plan
            .accounts
            .iter()
            .next()
            .expect("one modeled account"),
        symbol: binding.symbol,
        maximum: bounded(bundle, "maximum_entry_slots", 1, 4096)? as usize,
        entry_side: signed(bundle, "entry_side")? as i8,
    }))
}
