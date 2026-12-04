use super::EconomicOrdinalV1;
use quantbt_domain::ids::TimestampNs;
use std::cmp::Ordering;

/// None means an uncertified timestamp tie, not equality of economic facts.
pub(super) fn compare_economic(
    left: TimestampNs,
    left_ordinal: Option<EconomicOrdinalV1>,
    right: TimestampNs,
    right_ordinal: Option<EconomicOrdinalV1>,
) -> Option<Ordering> {
    match left.cmp(&right) {
        Ordering::Equal => match (left_ordinal, right_ordinal) {
            (Some(left), Some(right)) => Some(left.cmp(&right)),
            _ => None,
        },
        ordering => Some(ordering),
    }
}

/// Boundary-first is strict unless both tied facts certify a preceding edge.
pub(super) fn precedes(
    left: TimestampNs,
    left_ordinal: Option<EconomicOrdinalV1>,
    right: TimestampNs,
    right_ordinal: Option<EconomicOrdinalV1>,
) -> bool {
    compare_economic(left, left_ordinal, right, right_ordinal) == Some(Ordering::Less)
}
