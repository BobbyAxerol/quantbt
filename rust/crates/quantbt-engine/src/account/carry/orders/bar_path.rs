//! Ordered integer geometry for a completed, modeled BAR price path.

pub(super) use crate::orders::execution_v1::ModeledBarCursorV1 as BarPathCursor;
use crate::session::ModeledPathV1;

pub(super) struct BarPath {
    vertices: [i64; 4],
}

#[derive(Clone, Copy)]
pub(super) struct BarPathBoundary {
    pub(super) start: BarPathCursor,
    pub(super) include_start: bool,
}

#[derive(Clone, Copy)]
pub(super) enum BarPathCondition {
    AtOrBelow(i64),
    AtOrAbove(i64),
}

impl BarPathCondition {
    fn threshold(self) -> i64 {
        match self {
            Self::AtOrBelow(ticks) | Self::AtOrAbove(ticks) => ticks,
        }
    }

    fn contains(self, ticks: i64) -> bool {
        match self {
            Self::AtOrBelow(threshold) => ticks <= threshold,
            Self::AtOrAbove(threshold) => ticks >= threshold,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct BarPathCrossing {
    pub(super) cursor: BarPathCursor,
    pub(super) price_ticks: i64,
}

impl BarPath {
    pub(super) fn new(
        path: ModeledPathV1,
        open_ticks: i64,
        high_ticks: i64,
        low_ticks: i64,
        close_ticks: i64,
    ) -> Option<Self> {
        if low_ticks <= 0
            || low_ticks > open_ticks.min(close_ticks)
            || high_ticks < open_ticks.max(close_ticks)
        {
            return None;
        }
        let vertices = match path {
            ModeledPathV1::OHLC => [open_ticks, high_ticks, low_ticks, close_ticks],
            ModeledPathV1::OLHC => [open_ticks, low_ticks, high_ticks, close_ticks],
        };
        Some(Self { vertices })
    }

    pub(super) const fn open() -> BarPathCursor {
        BarPathCursor {
            segment: 0,
            distance_ticks: 0,
        }
    }

    pub(super) fn ticks_at(&self, cursor: BarPathCursor) -> Option<i64> {
        let segment = usize::from(cursor.segment);
        let (&start, &end) = (self.vertices.get(segment)?, self.vertices.get(segment + 1)?);
        (cursor.distance_ticks <= start.abs_diff(end)).then(|| {
            if start <= end {
                start + cursor.distance_ticks as i64
            } else {
                start - cursor.distance_ticks as i64
            }
        })
    }

    /// First integer nanosecond at or after this tick on the equal-thirds
    /// path. The same tick remains ordered before point arrivals in its cell.
    pub(super) fn cursor_at(
        &self,
        open_at: i64,
        close_at: i64,
        cursor: BarPathCursor,
    ) -> Option<i64> {
        let segment = usize::from(cursor.segment);
        let span = self
            .vertices
            .get(segment)?
            .abs_diff(*self.vertices.get(segment + 1)?);
        if close_at <= open_at || cursor.distance_ticks > span {
            return None;
        }
        let span = i128::from(span.max(1));
        let duration = i128::from(close_at) - i128::from(open_at);
        let denom = 3 * span;
        let elapsed = duration
            .checked_mul(i128::from(cursor.segment) * span + i128::from(cursor.distance_ticks))?;
        let elapsed_ceil = elapsed / denom + i128::from(elapsed % denom != 0);
        i64::try_from(i128::from(open_at) + elapsed_ceil).ok()
    }

    /// Give each segment one third of the modeled time, including flat
    /// segments. The last whole tick at or before arrival is excluded from
    /// the suffix. At a knot the next segment's start excludes the shared
    /// waypoint. An arrival at close belongs to a different bar.
    pub(super) fn arrival_boundary(
        &self,
        open_at: i64,
        close_at: i64,
        arrival_at: i64,
    ) -> Option<BarPathBoundary> {
        if arrival_at < open_at || arrival_at >= close_at {
            return None;
        }
        let start = i128::from(open_at);
        let duration = i128::from(close_at).checked_sub(start)?;
        let elapsed = i128::from(arrival_at).checked_sub(start)?.checked_mul(3)?;
        // The half-open interval bounds the quotient to the three segments.
        let segment = u8::try_from(elapsed / duration).ok()?;
        let index = usize::from(segment);
        let segment_ticks = self.vertices[index].abs_diff(self.vertices[index + 1]);
        let traveled = (elapsed % duration).checked_mul(i128::from(segment_ticks))?;
        Some(BarPathBoundary {
            start: BarPathCursor {
                segment,
                distance_ticks: u64::try_from(traveled / duration).ok()?,
            },
            include_start: false,
        })
    }

    /// Scan at most three monotone segments. Each segment contributes its
    /// later integer ticks. Its starting point belongs to the prior segment,
    /// except at open. A flat segment contributes no additional touch.
    /// The caller can order ties by its accepted native rank after the cursor.
    pub(super) fn first_crossing(
        &self,
        boundary: BarPathBoundary,
        condition: BarPathCondition,
    ) -> Option<BarPathCrossing> {
        let threshold = condition.threshold();
        if threshold <= 0 {
            return None;
        }
        let BarPathBoundary {
            start: cursor,
            include_start,
        } = boundary;
        let first_segment = usize::from(cursor.segment);
        for (segment, pair) in self.vertices.windows(2).enumerate().skip(first_segment) {
            let start = pair[0];
            let end = pair[1];
            let distance = if segment == first_segment {
                cursor
                    .distance_ticks
                    .checked_add(u64::from(!include_start))?
            } else {
                1
            };
            if distance > start.abs_diff(end) {
                continue;
            }
            // Distance between positive i64 prices fits i64.
            let first_ticks = if start <= end {
                start + distance as i64
            } else {
                start - distance as i64
            };
            let price_ticks = if condition.contains(first_ticks) {
                first_ticks
            } else if condition.contains(end) {
                threshold
            } else {
                continue;
            };
            return Some(BarPathCrossing {
                cursor: BarPathCursor {
                    segment: segment as u8,
                    distance_ticks: start.abs_diff(price_ticks),
                },
                price_ticks,
            });
        }
        None
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use BarPathCondition::{AtOrAbove, AtOrBelow};
    use ModeledPathV1::{OHLC, OLHC};

    fn at_or_after(start: BarPathCursor) -> BarPathBoundary {
        BarPathBoundary {
            start,
            include_start: true,
        }
    }

    fn after(start: BarPathCursor) -> BarPathBoundary {
        BarPathBoundary {
            start,
            include_start: false,
        }
    }

    fn path(model: ModeledPathV1) -> BarPath {
        BarPath::new(model, 100, 110, 90, 100).unwrap()
    }

    #[test]
    fn modeled_paths_choose_different_first_limit_crossings() {
        for (model, expected) in [(OHLC, (105, 95)), (OLHC, (95, 105))] {
            let path = path(model);
            let boundary = at_or_after(BarPath::open());
            let buy = path.first_crossing(boundary, AtOrBelow(95)).unwrap();
            let sell = path.first_crossing(boundary, AtOrAbove(105)).unwrap();
            let mut hits = [buy, sell];
            hits.sort_by_key(|hit| hit.cursor);
            assert_eq!((hits[0].price_ticks, hits[1].price_ticks), expected);
            assert_eq!(hits[0].cursor.segment, 0);
            assert_eq!(hits[0].cursor.distance_ticks, 5);
            assert_eq!(hits[1].cursor.segment, 1);
            assert_eq!(hits[1].cursor.distance_ticks, 15);
        }
    }

    #[test]
    fn crossing_within_a_segment_precedes_native_rank_tie_breaks() {
        let path = path(OLHC);
        let boundary = at_or_after(BarPath::open());
        let mut hits = [(95, 1), (97, 3), (97, 2)].map(|(ticks, rank)| {
            (
                path.first_crossing(boundary, AtOrBelow(ticks)).unwrap(),
                rank,
            )
        });
        hits.sort_by_key(|(hit, rank)| (hit.cursor, *rank));
        assert_eq!(
            hits.map(|(hit, rank)| (hit.price_ticks, rank)),
            [(97, 2), (97, 3), (95, 1)]
        );
    }

    #[test]
    fn marketable_limit_uses_the_open_gapped_price() {
        let path = path(OHLC);
        let hit = path
            .first_crossing(at_or_after(BarPath::open()), AtOrBelow(105))
            .unwrap();
        assert_eq!(hit.cursor, BarPath::open());
        assert_eq!(hit.price_ticks, 100);
    }

    #[test]
    fn cursor_clock_rounds_up_to_the_first_nanosecond_at_the_tick() {
        let path = BarPath::new(OHLC, 100, 115, 100, 100).unwrap();
        let open = 180_000_000_000;
        let seal = 240_000_000_000;
        let preceding = BarPathCursor {
            segment: 0,
            distance_ticks: 11,
        };
        let at = path.cursor_at(open, seal, preceding).unwrap();
        assert_eq!(at, 194_666_666_667);
        assert_eq!(
            path.arrival_boundary(open, seal, at).unwrap().start,
            preceding
        );
        assert_eq!(
            path.arrival_boundary(open, seal, at - 1)
                .unwrap()
                .start
                .distance_ticks,
            10
        );
        assert_eq!(
            path.cursor_at(
                open,
                seal,
                BarPathCursor {
                    segment: 2,
                    distance_ticks: 0
                }
            ),
            Some(220_000_000_000)
        );
    }

    #[test]
    fn strict_suffix_excludes_the_current_touch_and_previous_extreme() {
        let path = path(OHLC);
        let entry = path
            .first_crossing(at_or_after(BarPath::open()), AtOrBelow(95))
            .unwrap();
        assert_eq!(
            path.first_crossing(at_or_after(entry.cursor), AtOrBelow(95)),
            Some(entry)
        );
        let next = path
            .first_crossing(after(entry.cursor), AtOrBelow(95))
            .unwrap();
        assert_eq!(next.price_ticks, 94);
        assert!(next.cursor > entry.cursor);
        assert_eq!(
            path.first_crossing(after(entry.cursor), AtOrAbove(105)),
            None
        );
    }

    #[test]
    fn modeled_arrival_starts_after_the_last_whole_tick_in_either_direction() {
        for (model, condition, first, after_five) in [
            (OHLC, AtOrAbove(100), 101, 106),
            (OLHC, AtOrBelow(100), 99, 94),
        ] {
            let path = path(model);
            for (at, last, next) in [(100, 0, first), (110, 5, after_five), (111, 5, after_five)] {
                let boundary = path.arrival_boundary(100, 160, at).unwrap();
                assert_eq!(
                    boundary.start,
                    BarPathCursor {
                        segment: 0,
                        distance_ticks: last,
                    }
                );
                assert!(!boundary.include_start);
                let crossing = path.first_crossing(boundary, condition).unwrap();
                assert_eq!(crossing.cursor.distance_ticks, last + 1);
                assert_eq!(crossing.price_ticks, next);
            }
        }
    }

    #[test]
    fn a_late_sell_cannot_reuse_the_high_already_traversed() {
        let path = path(OHLC);
        let early = path.arrival_boundary(0, 60, 10).unwrap();
        let late = path.arrival_boundary(0, 60, 25).unwrap();
        let hit = path.first_crossing(early, AtOrAbove(108)).unwrap();
        assert_eq!(hit.price_ticks, 108);
        assert_eq!(path.first_crossing(late, AtOrAbove(108)), None);
        assert_eq!(
            path.first_crossing(late, AtOrBelow(104))
                .unwrap()
                .price_ticks,
            104
        );
    }

    #[test]
    fn modeled_knots_exclude_the_shared_waypoint_and_keep_a_later_revisit() {
        let path = BarPath::new(OHLC, 100, 110, 90, 110).unwrap();
        let high = path.arrival_boundary(0, 60, 20).unwrap();
        let low = path.arrival_boundary(0, 60, 40).unwrap();
        assert_eq!(
            high.start,
            BarPathCursor {
                segment: 1,
                distance_ticks: 0,
            }
        );
        assert_eq!(
            low.start,
            BarPathCursor {
                segment: 2,
                distance_ticks: 0,
            }
        );
        assert_eq!(
            path.first_crossing(high, AtOrBelow(110))
                .unwrap()
                .price_ticks,
            109
        );
        assert_eq!(
            path.first_crossing(low, AtOrAbove(90)).unwrap().price_ticks,
            91
        );
        assert_eq!(path.first_crossing(low, AtOrBelow(90)), None);
        let revisit = path.first_crossing(high, AtOrAbove(110)).unwrap();
        assert_eq!(
            revisit.cursor,
            BarPathCursor {
                segment: 2,
                distance_ticks: 20,
            }
        );
    }

    #[test]
    fn time_knots_are_not_rounded_when_duration_is_not_divisible_by_three() {
        let path = path(OHLC);
        let before_high = path.arrival_boundary(0, 61, 20).unwrap();
        let after_high = path.arrival_boundary(0, 61, 21).unwrap();
        assert_eq!(
            path.first_crossing(before_high, AtOrAbove(110))
                .unwrap()
                .price_ticks,
            110
        );
        assert_eq!(path.first_crossing(after_high, AtOrAbove(110)), None);
    }

    #[test]
    fn flat_time_segments_and_the_excluded_close_do_not_invent_ticks() {
        let path = BarPath::new(OHLC, 100, 100, 90, 90).unwrap();
        let flat = path.arrival_boundary(0, 60, 10).unwrap();
        let hit = path.first_crossing(flat, AtOrBelow(100)).unwrap();
        assert_eq!(
            hit.cursor,
            BarPathCursor {
                segment: 1,
                distance_ticks: 1,
            }
        );
        assert_eq!(hit.price_ticks, 99);
        assert_eq!(path.first_crossing(flat, AtOrAbove(100)), None);
        let last_flat = path.arrival_boundary(0, 60, 40).unwrap();
        assert_eq!(path.first_crossing(last_flat, AtOrBelow(100)), None);
        assert!(path.arrival_boundary(0, 60, -1).is_none());
        assert!(path.arrival_boundary(0, 60, 60).is_none());
        assert!(path.arrival_boundary(0, 60, 61).is_none());
        assert!(path.arrival_boundary(0, 0, 0).is_none());
        assert!(path.arrival_boundary(1, 0, 0).is_none());
    }

    #[test]
    fn modeled_time_uses_exact_integer_math_across_signed_clock_extremes() {
        let path = BarPath::new(OHLC, i64::MAX, i64::MAX, 1, 2).unwrap();
        let middle = path.arrival_boundary(i64::MIN, i64::MAX, 0).unwrap();
        let floor = i64::MAX / 2;
        assert_eq!(
            middle.start,
            BarPathCursor {
                segment: 1,
                distance_ticks: floor as u64,
            }
        );
        assert_eq!(
            path.first_crossing(middle, AtOrBelow(i64::MAX))
                .unwrap()
                .price_ticks,
            floor
        );

        let end = path
            .arrival_boundary(i64::MIN, i64::MAX, i64::MAX - 1)
            .unwrap();
        let hit = path.first_crossing(end, AtOrAbove(1)).unwrap();
        assert_eq!(
            hit.cursor,
            BarPathCursor {
                segment: 2,
                distance_ticks: 1,
            }
        );
        assert_eq!(hit.price_ticks, 2);
    }

    #[test]
    fn a_shared_waypoint_is_one_touch_but_a_price_revisit_is_distinct() {
        let path = BarPath::new(OHLC, 100, 110, 90, 110).unwrap();
        let first = path
            .first_crossing(at_or_after(BarPath::open()), AtOrAbove(110))
            .unwrap();
        let revisit = path
            .first_crossing(after(first.cursor), AtOrAbove(110))
            .unwrap();
        assert_eq!((first.cursor.segment, revisit.cursor.segment), (0, 2));
        assert_eq!((first.price_ticks, revisit.price_ticks), (110, 110));
        assert_eq!(
            path.first_crossing(after(revisit.cursor), AtOrAbove(110)),
            None
        );
    }

    #[test]
    fn flat_segments_do_not_make_fresh_touches() {
        let path = BarPath::new(OHLC, 100, 100, 100, 100).unwrap();
        assert!(
            path.first_crossing(at_or_after(BarPath::open()), AtOrBelow(100))
                .is_some()
        );
        assert_eq!(
            path.first_crossing(after(BarPath::open()), AtOrBelow(100)),
            None
        );
    }

    #[test]
    fn exact_extreme_ticks_and_invalid_envelopes() {
        let path = BarPath::new(OHLC, i64::MAX, i64::MAX, 1, 2).unwrap();
        let boundary = at_or_after(BarPath::open());
        let low = path.first_crossing(boundary, AtOrBelow(1)).unwrap();
        assert_eq!(low.cursor.distance_ticks, i64::MAX as u64 - 1);
        assert_eq!(low.price_ticks, 1);
        assert_eq!(path.first_crossing(boundary, AtOrAbove(0)), None);
        assert!(BarPath::new(OHLC, 100, 110, 0, 100).is_none());
        assert!(BarPath::new(OHLC, 100, 110, 101, 100).is_none());
        assert!(BarPath::new(OLHC, 100, 110, 90, 111).is_none());
    }
}
