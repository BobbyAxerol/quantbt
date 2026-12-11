//! Expose physical keys and a legacy signed net projection of received lots.

use pyo3::{exceptions::PyValueError, prelude::*};
use quantbt_engine::account::native_currency::{
    PositionKeyV1, PositionSideV1, split_position_key_v1,
};
use std::collections::BTreeMap;

pub(super) struct PositionProjection {
    pub(super) net: BTreeMap<(u32, u32), Option<i128>>,
    pub(super) sides: Vec<(u32, u32, PositionSideV1, i128)>,
}

impl PositionProjection {
    pub(super) fn adapt(positions: impl Iterator<Item = (PositionKeyV1, i128)>) -> PyResult<Self> {
        let mut output = Self {
            net: BTreeMap::new(),
            sides: Vec::new(),
        };
        for (key, lots) in positions {
            let (account, instrument, side) =
                split_position_key_v1(key).map_err(|err| PyValueError::new_err(err.to_string()))?;
            let net = output
                .net
                .entry((account.0, instrument.0))
                .or_insert(Some(0));
            *net = net.and_then(|previous| previous.checked_add(lots));
            output.sides.push((account.0, instrument.0, side, lots));
        }
        Ok(output)
    }
}

pub(super) fn side_name(side: PositionSideV1) -> &'static str {
    match side {
        PositionSideV1::Net => "net",
        PositionSideV1::Long => "long",
        PositionSideV1::Short => "short",
    }
}

pub(super) fn side_code(side: PositionSideV1) -> u8 {
    match side {
        PositionSideV1::Net => 0,
        PositionSideV1::Long => 1,
        PositionSideV1::Short => 2,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use quantbt_domain::ids::{AccountId, InstrumentId};
    use quantbt_engine::account::native_currency::position_key_v1;

    #[test]
    fn position_projection_uses_checked_wide_counts_and_physical_keys() {
        let key = |side| position_key_v1(AccountId(3), InstrumentId(5), side).unwrap();
        let long = key(PositionSideV1::Long);
        let short = key(PositionSideV1::Short);
        let net = key(PositionSideV1::Net);
        let positions =
            PositionProjection::adapt([(long, i128::MAX), (short, -i128::MAX + 4)].into_iter())
                .unwrap();
        assert_eq!(positions.net[&(3, 5)], Some(4));
        assert_eq!(positions.sides[0], (3, 5, PositionSideV1::Long, i128::MAX));
        let overflowing =
            PositionProjection::adapt([(long, i128::MAX), (net, 1)].into_iter()).unwrap();
        assert_eq!(overflowing.net[&(3, 5)], None);
    }
}
