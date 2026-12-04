# Capacity Cold Diagnosis - Nullable Reason Serialization

The cold decoder completed but its JSON writer failed on a Counter containing
both null and string reason keys. Retain the incomplete `capacity.json`; it is
not a valid complete diagnostic or a financial result. It already shows repeated
no-fill exits, so investigate reasons rather than increasing order capacity.

Under the same22:42UTC/60-second cold grant, replace only the derived histogram
representation with explicit rows `{reason: null|string, count: int}`. Read the
same failed packet once more, preserve every reason including null and save a
new diagnostic path. No native/account/finance rerun, source/wheel/recipe/cap
change. Conservatively charge the first failed cold command15seconds against
the60-second allowance (not a measured runtime); successor at most30seconds.
