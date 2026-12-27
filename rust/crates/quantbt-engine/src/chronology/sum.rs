//! Reduce simultaneous binary64 legs before making a single account decision.
//! Sequential fills and other ordered events must never be netted this way.

#[derive(Default)]
pub(crate) struct SimultaneousSum {
    high: f64,
    // Non-overlapping remainders in increasing magnitude. Exact additions
    // (including the common one-symbol case) require no allocation.
    low: Vec<f64>,
}

fn split(mut a: f64, mut b: f64) -> (f64, f64) {
    if a.abs() < b.abs() {
        std::mem::swap(&mut a, &mut b);
    }
    let result = a + b;
    (result, b - (result - a))
}

impl SimultaneousSum {
    pub(crate) fn add(&mut self, mut value: f64) {
        if value == 0.0 {
            return;
        }
        let mut kept = 0;
        for index in 0..self.low.len() {
            let (total, remainder) = split(value, self.low[index]);
            if remainder != 0.0 {
                self.low[kept] = remainder;
                kept += 1;
            }
            value = total;
        }
        self.low.truncate(kept);
        let (total, remainder) = split(self.high, value);
        self.high = total;
        if remainder != 0.0 {
            self.low.push(remainder);
        }
    }

    pub(crate) fn total(mut self) -> f64 {
        while let Some(term) = self.low.pop() {
            let (rounded, tail) = split(self.high, term);
            self.high = rounded;
            if tail != 0.0 {
                // Resolve an exact halfway addition if smaller terms lie
                // beyond the midpoint in the same direction as the tail.
                if self
                    .low
                    .last()
                    .is_some_and(|v| v.is_sign_positive() == tail.is_sign_positive())
                {
                    let step = 2.0 * tail;
                    if (rounded + step) - rounded == step {
                        return rounded + step;
                    }
                }
                break;
            }
        }
        self.high
    }
}

#[test]
fn halfway_and_deep_cancellation() {
    let half = f64::EPSILON / 2.0;
    for sign in [-1., 1.] {
        for (terms, expected) in [
            ([1., half, 0., 0.], 1.),
            ([half, 1., 1e-60, 0.], 1. + f64::EPSILON),
            ([1., half, -1e-60, 0.], 1.),
            ([1e40, 1., -1e40, -1.], 0.),
            ([1., 1e-60, half, -1.], half),
        ] {
            let mut sum = SimultaneousSum::default();
            for term in terms {
                sum.add(term * sign);
            }
            assert_eq!(sum.total(), expected * sign);
        }
    }
}
