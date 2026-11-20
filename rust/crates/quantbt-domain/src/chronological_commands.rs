use crate::cancel_creator_scope::CancelCreatorScopeV1;
use crate::commands::{CommandTapeV5, OrderCommandV5};
use crate::errors::DomainError;

/// Immutable bar-addressable commands with exact optional UTC-nanosecond expiry.
/// V5 supplies shape validation only; its bar-index expiry must be absent.
/// Every i64 timestamp is retained verbatim, including -1 and both bounds.
#[derive(Clone, Debug, PartialEq)]
pub struct ChronologicalCommandTapeV1 {
    shape_tape: CommandTapeV5,
    expiry_ns: Box<[Option<i64>]>,
    cancel_scopes: Option<CancelCreatorScopeV1>,
}

impl ChronologicalCommandTapeV1 {
    pub fn new(
        offsets: Vec<u32>,
        commands: Vec<OrderCommandV5>,
        expiry_ns: Vec<Option<i64>>,
    ) -> Result<Self, DomainError> {
        if expiry_ns.len() != commands.len() {
            return Err(DomainError::InvalidShape(
                "chronological expiry count must match command count",
            ));
        }
        for (command, record) in commands.iter().enumerate() {
            if record.expire_bar.is_some() {
                return Err(DomainError::InvalidCommand {
                    command,
                    reason: "chronological commands must not use bar-index expiry",
                });
            }
        }
        Ok(Self {
            shape_tape: CommandTapeV5::new(offsets, commands)?,
            expiry_ns: expiry_ns.into_boxed_slice(),
            cancel_scopes: None,
        })
    }

    pub fn with_cancel_scopes(mut self, scopes: CancelCreatorScopeV1) -> Result<Self, DomainError> {
        if self.cancel_scopes.is_some() {
            return Err(DomainError::InvalidShape(
                "cancel scopes are already installed on the immutable tape",
            ));
        }
        scopes.validate_tape((0..self.bars()).flat_map(|bar| self.commands_at(bar)))?;
        self.cancel_scopes = Some(scopes);
        Ok(self)
    }

    #[must_use]
    pub fn cancel_scopes(&self) -> Option<&CancelCreatorScopeV1> {
        self.cancel_scopes.as_ref()
    }

    #[must_use]
    pub fn bars(&self) -> usize {
        self.shape_tape.bars()
    }

    #[must_use]
    pub fn command_count(&self) -> usize {
        self.shape_tape.command_count()
    }

    #[must_use]
    pub fn commands_at(&self, bar: usize) -> &[OrderCommandV5] {
        self.shape_tape.commands_at(bar)
    }

    #[must_use]
    pub fn expiry_ns_at(&self, bar: usize) -> &[Option<i64>] {
        let offsets = self.shape_tape.offsets();
        let start = offsets[bar] as usize;
        let end = offsets[bar + 1] as usize;
        &self.expiry_ns[start..end]
    }

    #[must_use]
    pub fn shape_tape(&self) -> &CommandTapeV5 {
        &self.shape_tape
    }

    #[must_use]
    pub fn expiry_ns(&self) -> &[Option<i64>] {
        &self.expiry_ns
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::enums::{ActivationPolicy, CommandAction, OrderType, Side, TimeInForce};
    use crate::ids::{ExternalOrderId, SymbolId};

    fn command(command_index: u32) -> OrderCommandV5 {
        OrderCommandV5 {
            action: CommandAction::Place,
            symbol: Some(SymbolId(0)),
            side: Some(Side::Buy),
            order_type: Some(OrderType::Limit),
            tif: Some(TimeInForce::Gtd),
            reduce_only: false,
            external_id: ExternalOrderId(i64::from(command_index)),
            target_id: ExternalOrderId(-1),
            parent_id: ExternalOrderId(-1),
            group_id: -1,
            oco_id: -1,
            activation: Some(ActivationPolicy::Immediate),
            command_index,
            qty: 1.0,
            limit_price: 100.0,
            stop_price: 0.0,
            expire_bar: None,
        }
    }

    #[test]
    fn expiry_preserves_signed_bounds_and_integers_beyond_float_precision() {
        let expiry = vec![
            None,
            Some(i64::MIN),
            Some(i64::MIN + 1),
            Some(-9_007_199_254_740_993),
            Some(-2),
            Some(-1),
            Some(0),
            Some(1),
            Some(9_007_199_254_740_993),
            Some(i64::MAX - 1),
            Some(i64::MAX),
        ];
        let count = expiry.len() as u32;
        let commands = (0..count).map(command).collect();
        let tape =
            ChronologicalCommandTapeV1::new(vec![0, count], commands, expiry.clone()).unwrap();
        assert_eq!(tape.bars(), 1);
        assert_eq!(tape.command_count(), expiry.len());
        assert_eq!(tape.expiry_ns(), expiry.as_slice());
        assert_eq!(tape.expiry_ns_at(0), expiry.as_slice());
        assert!(
            tape.commands_at(0)
                .iter()
                .all(|record| record.expire_bar.is_none())
        );
    }

    #[test]
    fn negative_one_expiry_is_distinct_from_absence() {
        let absent =
            ChronologicalCommandTapeV1::new(vec![0, 1], vec![command(0)], vec![None]).unwrap();
        let negative_one =
            ChronologicalCommandTapeV1::new(vec![0, 1], vec![command(0)], vec![Some(-1)]).unwrap();
        assert_eq!(absent.shape_tape(), negative_one.shape_tape());
        assert_eq!(absent.expiry_ns_at(0), &[None]);
        assert_eq!(negative_one.expiry_ns_at(0), &[Some(-1)]);
        assert_ne!(absent, negative_one);
    }

    #[test]
    fn mixed_and_empty_bars_share_the_v5_shape_and_command_order() {
        let offsets = vec![0, 0, 2, 2, 3, 3];
        let commands = vec![command(42), command(7), command(99)];
        let expiry = vec![Some(-1), None, Some(i64::MAX)];
        let shape = CommandTapeV5::new(offsets.clone(), commands.clone()).unwrap();
        let tape =
            ChronologicalCommandTapeV1::new(offsets, commands.clone(), expiry.clone()).unwrap();
        assert_eq!(tape.shape_tape(), &shape);
        assert_eq!(tape.bars(), 5);
        assert_eq!(tape.command_count(), 3);
        for (bar, (start, end)) in [(0, 0), (0, 2), (2, 2), (2, 3), (3, 3)]
            .into_iter()
            .enumerate()
        {
            assert_eq!(tape.commands_at(bar), &commands[start..end]);
            assert_eq!(tape.expiry_ns_at(bar), &expiry[start..end]);
            assert!(std::ptr::eq(
                tape.commands_at(bar),
                tape.shape_tape().commands_at(bar)
            ));
        }
    }

    #[test]
    fn all_small_monotone_bar_ranges_keep_expiry_aligned() {
        let commands = vec![command(100), command(0), command(u32::MAX)];
        let expiry = vec![Some(i64::MIN), None, Some(-1)];
        for first in 0..=3 {
            for second in first..=3 {
                let offsets = vec![0, first, second, 3];
                let tape = ChronologicalCommandTapeV1::new(
                    offsets.clone(),
                    commands.clone(),
                    expiry.clone(),
                )
                .unwrap();
                for (bar, pair) in offsets.windows(2).enumerate() {
                    let range = pair[0] as usize..pair[1] as usize;
                    assert_eq!(tape.commands_at(bar), &commands[range.clone()]);
                    assert_eq!(tape.expiry_ns_at(bar), &expiry[range]);
                }
            }
        }
    }

    #[test]
    fn empty_command_tapes_retain_their_bar_count() {
        for bars in [1, 2, 5] {
            let tape = ChronologicalCommandTapeV1::new(vec![0; bars + 1], vec![], vec![]).unwrap();
            assert_eq!(tape.bars(), bars);
            assert_eq!(tape.command_count(), 0);
            assert!(tape.expiry_ns().is_empty());
            for bar in 0..bars {
                assert!(tape.commands_at(bar).is_empty());
                assert!(tape.expiry_ns_at(bar).is_empty());
            }
        }
    }

    #[test]
    fn mismatched_expiry_counts_reject_short_long_and_empty_inputs() {
        for (count, expiry) in [
            (1, vec![]),
            (2, vec![Some(-1)]),
            (1, vec![None, Some(0)]),
            (0, vec![None]),
        ] {
            let error = ChronologicalCommandTapeV1::new(
                vec![0, count],
                (0..count).map(command).collect(),
                expiry,
            )
            .unwrap_err();
            assert_eq!(
                error,
                DomainError::InvalidShape("chronological expiry count must match command count")
            );
        }
    }

    #[test]
    fn every_action_rejects_bar_expiry_including_zero_at_any_command_position() {
        let actions = [
            CommandAction::Place,
            CommandAction::Cancel,
            CommandAction::Replace,
            CommandAction::Amend,
            CommandAction::CancelAll,
        ];
        for (position, action) in actions.into_iter().enumerate() {
            for expire_bar in [0, 1, u32::MAX] {
                for expiry_ns in [None, Some(-1)] {
                    let mut commands: Vec<_> = (0..5).map(command).collect();
                    commands[position].action = action;
                    commands[position].command_index = u32::MAX;
                    commands[position].expire_bar = Some(expire_bar);
                    let error = ChronologicalCommandTapeV1::new(
                        vec![0, 2, 5],
                        commands,
                        vec![expiry_ns; 5],
                    )
                    .unwrap_err();
                    assert_eq!(
                        error,
                        DomainError::InvalidCommand {
                            command: position,
                            reason: "chronological commands must not use bar-index expiry",
                        }
                    );
                }
            }
        }
    }

    #[test]
    fn malformed_offsets_return_the_existing_v5_shape_errors() {
        for (offsets, count) in [
            (vec![], 0),
            (vec![0], 0),
            (vec![1, 1], 1),
            (vec![0, 0], 1),
            (vec![0, 2], 1),
            (vec![0, 2, 1], 1),
            (vec![0, 1, 0, 2], 2),
            (vec![0, u32::MAX, 1], 1),
        ] {
            let commands: Vec<_> = (0..count).map(command).collect();
            let expected = CommandTapeV5::new(offsets.clone(), commands.clone()).unwrap_err();
            let error =
                ChronologicalCommandTapeV1::new(offsets, commands, vec![None; count as usize])
                    .unwrap_err();
            assert_eq!(error, expected);
        }
    }

    #[test]
    fn shared_views_and_cloned_buffers_cannot_change_the_tape() {
        let tape =
            ChronologicalCommandTapeV1::new(vec![0, 1], vec![command(7)], vec![Some(-1)]).unwrap();
        let snapshot = tape.clone();
        let shape: &CommandTapeV5 = tape.shape_tape();
        let commands: &[OrderCommandV5] = tape.commands_at(0);
        let expiry: &[Option<i64>] = tape.expiry_ns();
        let mut copied_offsets = shape.offsets().to_vec();
        let mut copied_commands = commands.to_vec();
        let mut copied_expiry = expiry.to_vec();
        copied_offsets.insert(1, 0);
        copied_commands[0].qty = 2.0;
        copied_expiry[0] = None;
        let changed =
            ChronologicalCommandTapeV1::new(copied_offsets, copied_commands, copied_expiry)
                .unwrap();
        assert_ne!(changed, tape);
        assert_eq!(tape, snapshot);
        assert_eq!(tape.shape_tape().offsets(), &[0, 1]);
        assert_eq!(tape.commands_at(0), &[command(7)]);
        assert_eq!(tape.expiry_ns_at(0), &[Some(-1)]);
    }

    #[test]
    fn admission_adds_no_financial_or_clock_policy_validation() {
        for qty in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, -1.0, -0.0, 0.0] {
            let mut record = command(u32::MAX);
            record.symbol = Some(SymbolId(u32::MAX));
            record.side = None;
            record.order_type = None;
            record.tif = None;
            record.activation = None;
            record.qty = qty;
            record.limit_price = f64::NAN;
            record.stop_price = f64::NEG_INFINITY;
            let tape =
                ChronologicalCommandTapeV1::new(vec![0, 1], vec![record], vec![Some(i64::MIN)])
                    .unwrap();
            let retained = &tape.commands_at(0)[0];
            assert_eq!(retained.qty.to_bits(), qty.to_bits());
            assert_eq!(retained.limit_price.to_bits(), record.limit_price.to_bits());
            assert_eq!(retained.stop_price.to_bits(), record.stop_price.to_bits());
            assert_eq!(retained.symbol, record.symbol);
            assert_eq!(retained.command_index, u32::MAX);
            assert_eq!(tape.expiry_ns(), &[Some(i64::MIN)]);
        }
    }

    #[test]
    fn legacy_v5_still_accepts_and_retains_bar_expiry() {
        for expire_bar in [0, 1, u32::MAX] {
            let mut record = command(7);
            record.expire_bar = Some(expire_bar);
            let legacy = CommandTapeV5::new(vec![0, 1, 1], vec![record]).unwrap();
            let snapshot = legacy.clone();
            assert_eq!(legacy.commands_at(0), &[record]);
            assert!(legacy.commands_at(1).is_empty());
            assert!(
                ChronologicalCommandTapeV1::new(
                    legacy.offsets().to_vec(),
                    legacy.commands_at(0).to_vec(),
                    vec![None],
                )
                .is_err()
            );
            assert_eq!(legacy, snapshot);
            assert_eq!(legacy.commands_at(0)[0].expire_bar, Some(expire_bar));
        }
    }

    #[test]
    #[should_panic]
    fn command_bar_access_keeps_v5_bounds() {
        let tape = ChronologicalCommandTapeV1::new(vec![0, 0], vec![], vec![]).unwrap();
        let _ = tape.commands_at(tape.bars());
    }

    #[test]
    fn scoped_tape_requires_cancel_and_real_unique_source_creators() {
        let creator = command(1);
        let mut cancel = command(9);
        cancel.action = CommandAction::CancelAll;
        let tape =
            ChronologicalCommandTapeV1::new(vec![0, 0, 2], vec![creator, cancel], vec![None; 2])
                .unwrap();
        let scopes = CancelCreatorScopeV1::new(vec![9], vec![0, 1], vec![1]).unwrap();
        assert!(tape.cancel_scopes().is_none());
        let scoped = tape.clone().with_cancel_scopes(scopes.clone()).unwrap();
        assert_eq!(scoped.cancel_scopes(), Some(&scopes));
        assert!(scoped.with_cancel_scopes(scopes).is_err());
        for (id, creator) in [(1, 1), (9, 42), (42, 1)] {
            let scopes = CancelCreatorScopeV1::new(vec![id], vec![0, 1], vec![creator]).unwrap();
            assert!(tape.clone().with_cancel_scopes(scopes).is_err());
        }
    }

    #[test]
    #[should_panic]
    fn expiry_bar_access_keeps_v5_bounds() {
        let tape = ChronologicalCommandTapeV1::new(vec![0, 0], vec![], vec![]).unwrap();
        let _ = tape.expiry_ns_at(tape.bars());
    }
}
