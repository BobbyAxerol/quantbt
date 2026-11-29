# RI-12 — Q121 /88 invalidated FX preflight

The provisional Q121 /88 direct wheel and offline sdist rebuild match
byte for byte. Every member matches the producer seals. Three Python
modules and two Rust modules differ from /87 and match the source
freeze. The native comparison verifies each binary by its ELF hash.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p12) ·
[Machine receipt](ri-full-closure-p12-invalidated-fx-preflight-88.json)

| Scope | Verified evidence |
| --- | --- |
| Prior /87 | Detached continuation requires full-state restore after FX invalidation at 34 in both isolated and pooled-cross margin. |
| Four original /88 packets | Source and both producer wheels restore all four exact packets. The pending packets produce four fills each. The two processed packets produce zero new fills. |
| Opening validator | The absent quote qualifies with its sealed invalidation source. A supplied quote and missing or different authority are refused. Derived FX retains full-state restore. Recovery requires the same source and a later sequence and economic timestamp. |
| Public adapter | The exact /87 binary refuses the invalidated-FX case before the sentinel factory. The exact /88 binary reaches that factory once. Both permit the default, ordinary import and recovered FX controls. |

The native stream descriptor matches across /87 and /88. The Q121
descriptor changes only by adding the invalidated FX requirement.
The adapter probe uses a sentinel for factory admission and runs zero
accounts. Original restoration results come from sealed Q121 receipts.
The first aggregate check stopped on the descriptor field name. The
rerun reverified every extracted member and used the actual
`required_capabilities` field. The owner's two stopped smoke attempts
and passing successor retain separate receipts.

The metadata readback reverified 47 pins with zero scratch. The
adapter cleanup verified 18 pins and retired the two native extracts,
the core extract and their caches. It observed 65,994,752 additional
free bytes and left zero scratch. The /88 terminal was absent when RI
recorded this checkpoint. The /87 package remains the current RI
qualification. Q121 owns FX source validity and native restore. RI-12
owns the affected source and installed reruns after terminal admission.
[Qualified /87 candidate](ri-full-closure-p12-installed-87.md)
