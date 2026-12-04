"""Stable weighted entry cost shared by committed inventory observers."""


def updated_entry_basis(before, basis, added, price, after):
    """Preserve identical prices exactly, including nonbinary lot quantities."""
    if before == 0.0:
        return price
    return basis + (price - basis) * (abs(added) / abs(after))
