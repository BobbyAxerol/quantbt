//! Keep the part of aggregate entry cost lost when VWAP rounds to a price.
//! Units are absolute quantity times price, before the contract multiplier.
pub(in crate::session) fn add(
    qty: f64,
    basis: f64,
    remainder: f64,
    added: f64,
    price: f64,
    next_basis: f64,
) -> f64 {
    if qty == 0.0 {
        return 0.0;
    }
    let mut total = crate::chronology::SimultaneousSum::default();
    total.add(remainder);
    total.add(qty.abs() * (basis - next_basis));
    total.add(added.abs() * (price - next_basis));
    total.total()
}

pub(in crate::session) fn reduce(
    qty: f64,
    basis: f64,
    remainder: &mut f64,
    closed: f64,
    price: f64,
    multiplier: f64,
    accrued: f64,
) -> f64 {
    let release = if closed >= qty.abs() {
        *remainder
    } else {
        *remainder * (closed / qty.abs())
    };
    let raw = closed * (price - basis);
    let per_contract = raw - release;
    let gross = per_contract * qty.signum() * multiplier;
    if closed >= qty.abs() {
        *remainder = 0.;
    } else {
        // Carry the loss in both the price difference and the running
        // realization. A full close has no future inventory to charge.
        let mut lost = crate::chronology::SimultaneousSum::default();
        lost.add(accrued);
        lost.add(gross);
        lost.add(-(accrued + gross));
        let mut next = crate::chronology::SimultaneousSum::default();
        next.add(*remainder);
        next.add(-raw);
        next.add(per_contract);
        next.add(-qty.signum() * lost.total() / multiplier);
        *remainder = next.total();
    }
    gross
}

pub(in crate::session) fn mark(
    qty: f64,
    basis: f64,
    remainder: f64,
    price: f64,
    multiplier: f64,
) -> f64 {
    (qty * (price - basis) - qty.signum() * remainder) * multiplier
}
