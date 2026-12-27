//! Actual execution-price basis only; never account PnL or requested demand.

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct ParentFillBasisV1 {
    pub quantity: f64,
    pub first_price: Option<f64>,
    pub price_quantity_sum: f64,
    pub fill_count: u64,
}

impl ParentFillBasisV1 {
    #[must_use]
    pub fn average_fill_price(self) -> Option<f64> {
        if self.fill_count == 0 {
            None
        } else {
            Some(self.price_quantity_sum / self.quantity)
        }
    }
}

/// Bitwise equality makes committed snapshot identity independent of float Eq.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub(super) struct BasisBitsV1 {
    quantity: u64,
    first_price: u64,
    price_quantity_sum: u64,
    fill_count: u64,
}

impl BasisBitsV1 {
    pub(super) fn view(self) -> ParentFillBasisV1 {
        ParentFillBasisV1 {
            quantity: f64::from_bits(self.quantity),
            first_price: (self.fill_count != 0).then(|| f64::from_bits(self.first_price)),
            price_quantity_sum: f64::from_bits(self.price_quantity_sum),
            fill_count: self.fill_count,
        }
    }

    pub(super) fn with_fill(self, quantity: f64, price: f64) -> Result<Self, String> {
        if !quantity.is_finite() || quantity <= 0.0 || !price.is_finite() || price <= 0.0 {
            return Err(
                "parent basis requires positive finite actual quantity and execution price"
                    .to_owned(),
            );
        }
        let previous = self.view();
        let quantity_sum = previous.quantity + quantity;
        let price_quantity_sum = previous.price_quantity_sum + quantity * price;
        let fill_count = self
            .fill_count
            .checked_add(1)
            .ok_or("parent basis fill count overflow")?;
        if !quantity_sum.is_finite()
            || !price_quantity_sum.is_finite()
            || quantity_sum <= 0.0
            || price_quantity_sum <= 0.0
            || !(price_quantity_sum / quantity_sum).is_finite()
        {
            return Err("parent actual-fill basis arithmetic overflow".to_owned());
        }
        Ok(Self {
            quantity: quantity_sum.to_bits(),
            first_price: if self.fill_count == 0 {
                price.to_bits()
            } else {
                self.first_price
            },
            price_quantity_sum: price_quantity_sum.to_bits(),
            fill_count,
        })
    }

    pub(super) fn valid(self, ever_filled: bool) -> bool {
        if !ever_filled {
            return self == Self::default();
        }
        let basis = self.view();
        basis.fill_count > 0
            && basis.quantity.is_finite()
            && basis.quantity > 0.0
            && basis
                .first_price
                .is_some_and(|price| price.is_finite() && price > 0.0)
            && basis.price_quantity_sum.is_finite()
            && basis.price_quantity_sum > 0.0
            && basis
                .average_fill_price()
                .is_some_and(|price| price.is_finite() && price > 0.0)
    }
}
