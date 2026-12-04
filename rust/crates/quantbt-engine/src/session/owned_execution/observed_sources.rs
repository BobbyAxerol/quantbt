//! Compact exact source coverage; ordinary dense tapes do not retain each row.
#[derive(Clone, Debug, Default, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct ObservedSourcesV1 {
    ranges: Vec<(i64, i64)>,
}
impl ObservedSourcesV1 {
    pub fn contains(&self, value: i64) -> bool {
        if value < 0 {
            return false;
        }
        let i = self.ranges.partition_point(|r| r.1 < value);
        self.ranges.get(i).is_some_and(|r| r.0 <= value)
    }
    pub fn observe(&mut self, value: i64, limit: usize) -> Result<(), String> {
        if value < 0 {
            return Ok(());
        }
        let i = self.ranges.partition_point(|r| r.1 < value);
        if self.ranges.get(i).is_some_and(|r| r.0 <= value) {
            return Ok(());
        }
        let left = i > 0 && self.ranges[i - 1].1.checked_add(1) == Some(value);
        let right = i < self.ranges.len() && value.checked_add(1) == Some(self.ranges[i].0);
        match (left, right) {
            (true, true) => {
                self.ranges[i - 1].1 = self.ranges[i].1;
                self.ranges.remove(i);
            }
            (true, false) => self.ranges[i - 1].1 = value,
            (false, true) => self.ranges[i].0 = value,
            (false, false) => {
                if self.ranges.len() >= limit {
                    return Err("native sparse source-coverage capacity exceeded".to_owned());
                }
                self.ranges.insert(i, (value, value));
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn dense_ordinary_sources_exceed_policy_row_limit_without_history_growth() {
        let mut seen = ObservedSourcesV1::default();
        for source in 0..20_000 {
            seen.observe(source, 2).unwrap();
        }
        assert_eq!(seen.ranges, vec![(0, 19_999)]);
        assert!(seen.contains(10_000));
        assert!(!seen.contains(20_000));
    }
    #[test]
    fn sparse_gaps_coalesce_exactly_and_capacity_failure_does_not_mutate() {
        let mut seen = ObservedSourcesV1::default();
        seen.observe(1, 2).unwrap();
        seen.observe(3, 2).unwrap();
        let original = seen.clone();
        assert!(seen.observe(5, 2).is_err());
        assert_eq!(seen, original);
        seen.observe(2, 2).unwrap();
        assert_eq!(seen.ranges, vec![(1, 3)]);
        assert!(!seen.contains(0));
        seen.observe(i64::MAX, 2).unwrap();
        assert!(seen.contains(i64::MAX));
        assert!(!seen.contains(4));
    }
}
