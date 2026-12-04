# RI Phase 12 — Direct and sdist-rebuilt wheels for transfer FX /99

The two original setuptools 82.0.1 PEP 517 builds produced
byte-identical 2,567,139-byte wheels for candidate `2fbb357`.
The direct build used the verified Git tree. The rebuilt role
used the exact retained sdist. The common SHA-256 is
`a875ca45e2718bbaee8787c5bc762d752aacea0b293719ff93b0223f8615cca8`.

Both builds verified all 823 package members, 828 RECORD rows,
five source metadata documents, and four wheel metadata members
against their independent source or previous-candidate hashes as
applicable. The backend's local copy override shared staging
aliases to sealed anonymous descriptors inside each role. Both
builds used 823 verified aliases at each copying step. No
application packaging configuration changed.

The disk preflight first stopped without scratch. The initial
syntax failure also created no scratch. A fresh direct attempt
exposed the Git archive mode normalization that the standard
tar data filter applies. The corrected build used that same
filter and verified input bytes after the hook. Failed logs and
the guard receipt remain retained. Three host-checked retirements
left zero scratch. The source distribution, wheels, logs and
source pack remain available for exact install verification.

Q121 owns the transfer and FX semantics. RI owns the packaging
and both consumer gates. Installed runtime tests, Parquet,
mandatory originals and 29 final signoffs remain open.
[Wheel artifact receipt](ri-full-closure-p12-wheels-transfer-fx-99.json) ·
[Phase 12 plan](../../../upgrade/implement.md#ri-full-closure-p12-wheels-transfer-fx-99)
