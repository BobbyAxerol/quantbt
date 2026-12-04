use crate::errors::DomainError;

#[must_use]
pub fn quantize_to_ticks(price: f64, tick_size: f64) -> Option<i64> {
    if !price.is_finite() || !tick_size.is_finite() || price <= 0.0 || tick_size < 0.0 {
        return None;
    }
    if tick_size == 0.0 {
        return Some(0);
    }
    let ticks = (price / tick_size).round();
    // i64::MAX as f64 is 2^63, so the upper bound must be exclusive.
    if !ticks.is_finite() || ticks >= 9_223_372_036_854_775_808.0 {
        return None;
    }
    Some(ticks as i64)
}

pub fn validate_finite_positive(value: f64, name: &'static str) -> Result<(), DomainError> {
    if value.is_finite() && value > 0.0 {
        Ok(())
    } else {
        Err(DomainError::InvalidShape(name))
    }
}

#[cfg(test)]
mod tests {
    use super::quantize_to_ticks;

    #[test]
    fn q121_02_w03_legacy_conversion_rejects_saturation() {
        assert_eq!(quantize_to_ticks(9_223_372_036_854_775_808.0, 1.0), None);
        assert_eq!(quantize_to_ticks(f64::MAX, f64::MIN_POSITIVE), None);
        assert_eq!(
            quantize_to_ticks(9_223_372_036_854_774_784.0, 1.0),
            Some(9_223_372_036_854_774_784)
        );
        assert_eq!(quantize_to_ticks(1.25, 0.5), Some(3));
        assert_eq!(quantize_to_ticks(1.0, 0.0), Some(0));
        assert_eq!(quantize_to_ticks(-1.0, 0.1), None);
    }
}
