# RI-12 — Q121 /82 producer admission

Q121 `2badecb` is the admitted producer terminal for the next RI
qualification. The readback verifies the two /81 parent links, the /82
publication and terminal, 11 changed producer source pins, the two
identical owner wheels and the native wheel and ELF. The owner report is
`docs/upgrades/q121-16/IMPORTED_V6_PRODUCT_PREFLIGHT_REPORT.md` at
Q121 `2badecb`. [Machine receipt](ri-full-closure-p12-producer-82.json) ·
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p12)

| Evidence | Result on source, wheel and sdist-rebuilt wheel |
| --- | --- |
| Original checkpoint identities | Eight exact packets and two sealed predecessor prefixes. Binary inputs were hashed as bytes. |
| Invalid expired product | Four cases per consumer refuse pending and processed checkpoints before publishing an owner. The older sealed observations preserve the fill and the later report rejection. |
| Valid distinct instrument | Four cases per consumer restore. A pending resume adds its three outstanding fills. A processed resume adds zero fills and receives receipts 46 and 49. The matched closed results are +69 at 49 and −96 at 33. |
| Legacy native mismatch | The two old-native scope cases refuse the missing `financial_imported_product_boundary_v1` capability with zero physical work. |

The readback verified 24 owner checkpoint dispositions with zero new
financial, optimizer or holdout runs. The initial command used Python
3.10, which lacks the digest helper. A second run conflated the parent
terminal with its distinct publication delta. The verified run used the
established Python 3.12 setup and checked each link independently.
Cleanup reverified 33 pins with zero scratch.

Q121 owns the imported-product and subsequent FX work. The later
working changes include `financial_action_import.py`, an /82 source
path. The synchronized package must use committed /82 bytes.
RI-12 owns the 205-case and new/old-native reruns on both exact packages.
The former /81 installed cross-fit result remains bound to its separate
tuple. Original evidence, scientific review and delivery approvals
remain open. [Qualified /81 package](ri-full-closure-p12-crossfit-package-81.md)
