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
