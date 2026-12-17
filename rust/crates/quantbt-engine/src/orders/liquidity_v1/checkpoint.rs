//! Durable preview lifetime rotation over the same retained execution state.
use super::*;
use std::collections::BTreeMap;

pub(crate) fn rebind_durable_liquidity_v1(
    book: &mut LiquidityStateV1,
    queue: &mut QueueStateV1,
    prints: &mut BTreeMap<u64, QualifiedQueueTradeV1>,
) -> FinancialResult<()> {
    // Called only on detached validated state. Any failure discards the whole
    // staged owner; no source or restore target is published piecemeal.
    let (old, new) = book.rotate_checkpoint_authority()?;
    for print in prints.values_mut() {
        print.rebind_checkpoint_owner(old, new)?;
    }
    queue.rebind_checkpoint_owner(old, new)
}

impl LiquidityStateV1 {
    /// Rebind only client-visible reset cursors. No matching, clock advancement
    /// or account replay. Source order and receipt order can both differ from ID.
    pub(crate) fn rebind_received_resets<'a>(
        &mut self,
        receipts: impl Iterator<Item = (usize, usize, i64, &'a LiquidityBookEventV1)>,
    ) -> FinancialResult<()> {
        if !self
            .identities
            .values()
            .any(|row| matches!(row.kind, LiquidityEventKindV1::Snapshot { reset: true }))
        {
            return Ok(());
        }
        let mut rows: Vec<_> = receipts.collect();
        rows.sort_unstable_by_key(|row| row.0);
        // A reset flag alone does not certify recovery. An invalid
        // predecessor or an earlier availability leaves the old epoch in
        // force, advancing only the gap frontier.
        #[derive(Clone, Copy)]
        struct Frontier {
            epoch: u64,
            known_at: i64,
            reset: Option<usize>,
        }
        let mut cursors = BTreeMap::<u32, Frontier>::new();
        for (_, source, at, row) in rows {
            let key = (row.symbol, row.epoch, row.sequence);
            if self.identities.get(&key).map(AsRef::as_ref) != Some(row) {
                continue;
            }
            let previous = cursors.get(&row.symbol).copied();
            let mut cursor = previous.unwrap_or(Frontier {
                epoch: row.epoch,
                known_at: at,
                reset: None,
            });
            if row.epoch < cursor.epoch && cursor.reset.is_some_and(|reset| source < reset) {
                // Older runtimes retained these rows and invalidated a
                // recovered book. Never resume past a missed decision.
                return invalid(
                    "superseded depth receipt in checkpoint; replay from before receipt",
                );
            }
            if row.starts_epoch(previous.map(|v| (v.epoch, v.known_at)), at) {
                cursor.epoch = row.epoch;
                cursor.reset = Some(source);
            } else if matches!(row.kind, LiquidityEventKindV1::MarketHalt)
                && row.epoch > cursor.epoch
            {
                cursor = Frontier {
                    epoch: row.epoch,
                    known_at: at,
                    reset: None,
                };
            }
            cursor.known_at = cursor.known_at.max(at);
            cursors.insert(row.symbol, cursor);
        }
        for (symbol, cursor) in cursors {
            if let Some(book) = self.symbols.get_mut(&symbol)
                && book.epoch == cursor.epoch
            {
                book.reset_dispatch = cursor.reset;
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn a_fresh_process_counter_cannot_resurrect_the_persisted_nonce() {
        let spec = LiquiditySpecV1 {
            revision: 1,
            model_id: 1,
            fidelity: LiquidityFidelityV1::ObservedL1,
            maximum_levels: 1,
            maximum_age_ns: 100,
            participation_ppm: None,
        };
        let mut book = LiquidityStateV1::new(spec.clone()).unwrap();
        let probe = LiquidityStateV1::new(spec).unwrap();
        book.owner = probe.owner.checked_add(1).unwrap();
        let old = book.owner;
        let (_, new) = book.rotate_checkpoint_authority().unwrap();
        assert_ne!(old, new);
        assert_eq!(book.generation(), 1);
    }
    #[test]
    fn qualified_pending_print_and_active_cursor_preserve_budget_under_new_nonce() {
        let mut book = LiquidityStateV1::new(LiquiditySpecV1 {
            revision: 1,
            model_id: 1,
            fidelity: LiquidityFidelityV1::ObservedL1,
            maximum_levels: 1,
            maximum_age_ns: 100,
            participation_ppm: None,
        })
        .unwrap();
        let snapshot = LiquidityBookEventV1 {
            symbol: 0,
            epoch: 1,
            sequence: 1,
            previous_sequence: None,
            kind: LiquidityEventKindV1::Snapshot { reset: true },
            levels: vec![
                BookLevelV1 {
                    side: 1,
                    price_ticks: 10,
                    lots: 1,
                },
                BookLevelV1 {
                    side: -1,
                    price_ticks: 12,
                    lots: 1,
                },
            ],
        };
        book.apply(&snapshot, 0).unwrap();
        let print = LiquidityBookEventV1 {
            symbol: 0,
            epoch: 1,
            sequence: 2,
            previous_sequence: Some(1),
            kind: LiquidityEventKindV1::Trade {
                trade_id: 8,
                aggressor_side: -1,
                price_ticks: 10,
                lots: 2,
            },
            levels: vec![],
        };
        book.apply(&print, 2).unwrap();
        let mut queue = QueueStateV1::new();
        let token = queue.qualify_trade(&book, &print, 2).unwrap();
        let active = queue.begin_qualified_trade(&book, &token, 2).unwrap();
        let stale = queue.preview_step(&book, &active).unwrap();
        let mut prints = BTreeMap::from([(8, token.clone())]);
        let counters = book.counters();
        let levels = book.snapshots();
        rebind_durable_liquidity_v1(&mut book, &mut queue, &mut prints).unwrap();
        assert_eq!(book.counters(), counters);
        assert_eq!(book.snapshots(), levels);
        assert_eq!(queue.trade_cursor().unwrap().remaining_lots(), 2);
        assert_eq!(
            queue.commit_step(&book, stale, || Ok(())),
            Err(FinancialErrorV1::StalePreview)
        );
        let cursor = queue.trade_cursor().unwrap().clone();
        assert!(queue.preview_step(&book, &cursor).is_ok());
        let mut fresh_queue = QueueStateV1::new();
        assert_eq!(
            fresh_queue.begin_qualified_trade(&book, &token, 2),
            Err(FinancialErrorV1::StalePreview)
        );
        assert_eq!(
            fresh_queue
                .begin_qualified_trade(&book, &prints[&8], 2)
                .unwrap()
                .remaining_lots(),
            2
        );
    }
}
