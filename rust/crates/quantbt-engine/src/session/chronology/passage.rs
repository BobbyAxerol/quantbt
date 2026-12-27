//! First contact on one synchronous, monotone OHLC segment.
use super::OrderCrossing;
use std::cmp::Ordering;

// A positive binary64 value is an integer of at most 2098 bits in
// units of 2^-1074. Four products fit in 4198 bits. Only use this
// exact fallback for indistinguishable or nearly equal fractions.
fn product_sum(products: [(f64, f64); 4]) -> [u64; 66] {
    fn parts(x: f64) -> (u128, usize) {
        let bits = x.to_bits();
        let exponent = (bits >> 52) as usize;
        let implicit = u64::from(exponent != 0) << 52;
        let mantissa = (bits & ((1 << 52) - 1)) | implicit;
        (u128::from(mantissa), exponent.saturating_sub(1))
    }
    let mut sum = [0u64; 66];
    for (x, y) in products {
        let (a, i) = parts(x);
        let (b, j) = parts(y);
        let shift = (i + j) % 64;
        let product = a * b;
        // Store high words first for lexicographic comparison.
        for (word, limb) in [product as u64, (product >> 64) as u64]
            .into_iter()
            .enumerate()
        {
            let mut carry = u128::from(limb) << shift;
            let mut index = 65 - (i + j) / 64 - word;
            while carry != 0 {
                carry += u128::from(sum[index]);
                sum[index] = carry as u64;
                carry >>= 64;
                if carry != 0 {
                    index -= 1;
                }
            }
        }
    }
    sum
}

fn compare(left: OrderCrossing, right: OrderCrossing, start: &[f64], end: &[f64]) -> Ordering {
    let (_, i, p) = left;
    let (_, j, q) = right;
    if i == j || (start[i] == start[j] && end[i] == end[j]) {
        return if start[i] < end[i] {
            p.total_cmp(&q)
        } else {
            q.total_cmp(&p)
        };
    }
    // Two rounded differences and one division on each side. Include
    // adjacent bins so rounding cannot reverse a near tie.
    let l = (p - start[i]) / (end[i] - start[i]);
    let r = (q - start[j]) / (end[j] - start[j]);
    if l.to_bits().abs_diff(r.to_bits()) > 8 {
        return l.total_cmp(&r);
    }
    let terms = |k: usize, level| {
        if start[k] < end[k] {
            (level, start[k], end[k], start[k])
        } else {
            (start[k], level, start[k], end[k])
        }
    };
    let (a, b, c, d) = terms(i, p);
    let (e, f, g, h) = terms(j, q);
    // (a-b)/(c-d) vs (e-f)/(g-h), both denominators positive.
    product_sum([(a, g), (b, h), (e, d), (f, c)]).cmp(&product_sum([
        (a, h),
        (b, g),
        (e, c),
        (f, d),
    ]))
}

pub(super) fn constrain(prices: &mut [f64], start: &[f64], end: &[f64], rows: &[OrderCrossing]) {
    let Some(&first) = rows.iter().min_by(|a, b| compare(**a, **b, start, end)) else {
        return;
    };
    // A rounded mark on another book must not make its later limit or
    // trigger executable. A genuinely simultaneous touch stays simultaneous.
    for &(fraction, symbol, level) in rows {
        let price = &mut prices[symbol];
        if compare((fraction, symbol, level), first, start, end) == Ordering::Equal {
            *price = level;
        } else if start[symbol] < end[symbol] {
            *price = price.min(level.next_down());
        } else {
            *price = price.max(level.next_up());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn equal_and_adjacent_crossings_in_both_directions() {
        for unit in [f64::from_bits(1), 0.125, 2f64.powi(1020)] {
            let start = [unit, 7.0 * unit];
            let end = [5.0 * unit, unit];
            let a = (0.5, 0, 3.0 * unit);
            let b = (0.5, 1, 4.0 * unit);
            assert_eq!(compare(a, b, &start, &end), Ordering::Equal);
            for (q, expected) in [
                (b.2.next_up(), Ordering::Greater),
                (b.2.next_down(), Ordering::Less),
            ] {
                assert_eq!(compare(a, (0.5, 1, q), &start, &end), expected);
            }
        }
    }
}
