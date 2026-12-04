//! Detached output columns, never a clone of mutable financial state.
use super::*;

#[derive(serde::Serialize, serde::Deserialize, Clone)]
pub(super) struct OwnedChronologyStep {
    identity: SnapshotIdentity,
    base: FullStepResultCore,
    buffers: full::StepBuffers,
    records: Vec<ChronologyRecordV1>,
    orders: OrderViewsSnapshot,
    journal: OrderJournalSnapshot,
    opening: i64,
    closing: i64,
    path: ModeledPathV1,
    symbols: usize,
}

impl OwnedChronologyStep {
    pub(super) fn capture(owner: &FullReactiveSessionCore) -> Result<Self, String> {
        let identity = owner
            .chronology_last_step
            .ok_or("missing committed step identity")?;
        let base = owner
            .chronology_last_base
            .as_ref()
            .ok_or("missing committed base")?;
        let profile = owner
            .inner
            .chronological_profile()
            .ok_or("missing chronology profile")?;
        let orders = owner
            .chronology_last_order_views
            .as_ref()
            .ok_or("missing committed order views")?;
        let journal = owner
            .chronology_last_order_journal
            .as_ref()
            .ok_or("missing committed order journal")?;
        if identity.bar != orders.bar || identity.bar != journal.bar {
            return Err("committed output frontiers disagree".to_owned());
        }
        Ok(Self {
            identity,
            base: base.clone(),
            buffers: owner.chronology_buffers.clone(),
            records: owner.chronology_last_records.clone(),
            orders: orders.clone(),
            journal: journal.clone(),
            opening: *profile
                .opening_ns()
                .get(identity.bar)
                .ok_or("opening clock outside profile")?,
            closing: owner.inner.timestamp_ns_at(identity.bar)?,
            path: profile.path(),
            symbols: owner.inner.market.n_symbols,
        })
    }

    pub(super) fn cells(&self) -> Option<usize> {
        let mut total = 3_usize
            .checked_add(43)?
            .checked_add(self.base.positions.as_ref().map_or(0, Vec::len))?;
        total = total.checked_add(self.buffers.fills.order_id.len().checked_mul(10)?)?;
        total = total.checked_add(self.buffers.events.kind.len().checked_mul(7)?)?;
        for record in &self.records {
            total = total.checked_add(match record {
                ChronologyRecordV1::PhaseSpan { .. } => 11,
                ChronologyRecordV1::Trigger { .. } => 10,
                ChronologyRecordV1::Funding {
                    positions, prices, ..
                } => 12_usize
                    .checked_add(positions.len())?
                    .checked_add(prices.len())?,
                ChronologyRecordV1::Liquidation(row) => 14_usize
                    .checked_add(row.positions.len())?
                    .checked_add(row.prices.len())?,
            })?;
        }
        total = total
            .checked_add(5)?
            .checked_add(self.orders.active.order_id.len().checked_mul(15)?)?;
        total = total.checked_add(
            self.orders
                .commands
                .as_ref()
                .map_or(0, Vec::len)
                .checked_mul(11)?,
        )?;
        total
            .checked_add(4)?
            .checked_add(self.journal.records.len().checked_mul(25)?)
    }

    pub(super) fn emit(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let payload = PyDict::new(py);
        payload.set_item(
            "step",
            super::emit(
                py,
                &self.base,
                &self.buffers,
                &self.records,
                self.identity,
                self.path,
                self.opening,
                self.closing,
                self.symbols,
            )?,
        )?;
        payload.set_item(
            "orders",
            emit_order_views(py, &self.orders, true, self.base.event_count, self.symbols)?,
        )?;
        payload.set_item(
            "journal",
            emit_order_journal(
                py,
                self.identity.bar,
                Some(&self.journal.records),
                self.base.event_count,
                self.base.fill_count,
                self.opening,
                self.closing,
                self.symbols,
            )?,
        )?;
        Ok(payload.unbind())
    }
}
