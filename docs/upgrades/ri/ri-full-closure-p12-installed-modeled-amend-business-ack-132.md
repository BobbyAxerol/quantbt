# RI Phase 12 — Exact /132 reader and modeled amendment ingress

Steps 56–57 qualify `c386fd1416c43077709354139e771b3ea09a75a0` on Q121 `130087e76c53e982961832c9b7590c7a3ac7714b` and RI
`3d82bb7ce4502b0eec5baa9da582f4c2aebc944d`. Three Python modules and six Rust paths change. Both core
wheels match at SHA-256 `aea501fca187250e7b1f3805b160bd17b2d18cf35726be4c3b97c223f3e2dd80`. All 281 tests pass on source and
both offline wheel roles. Of 50 test inputs, 49 have identical bytes.
Q121 updates the amendment outcome lists in
`tests/test_order_business_contract.py`; the two RI selectors in that
file and all their function definitions and helpers keep their ASTs.
Each role retains the existing overflow warning in the extreme
physical-drawdown fixture.

The offline matrix has 34 core/native pairings. /132 accepts authored
amendments through bare, typed and mapping requests before effect,
before receipt and at receipt. Declared rejection also admits its
response for native adjudication. /131 refuses authored amendments
before owner dispatch while both generations accept legacy defaults.
Wrong revision, order, outcome and decision time refuse before
dispatch under isolated and pooled cross. The verified producer
archive supplies actual fill, reserve, signed cash and cold-restore
outcomes separately.

All earlier ingress decisions, including /131 maintenance, match on
the corresponding historical wheels. The matrix records 102 bare
expiry-component false admissions. The portable OMA guard keeps its
separate pre-dispatch scope pending Q121 adoption. OMA checkpoint
and modeled-reader evidence retain their original candidate and
their wider cash, performance and review gates. Original evidence,
broader native outcome and restore, historical profile and
producer-wide custody remain open.

The first static trial stopped at the fixture lineage check. Its log
and exact tree identity are retained. The corrected admission binds
the Q121 owner digest and preserves the original 281 selectors. Five
serial stages reverify 171 file pins and reclaim 1,510,866,944
private tmpfs bytes with zero scratch left. No new financial run or
independent look.
[Machine receipt](ri-full-closure-p12-installed-modeled-amend-business-ack-132.json) ·
[Producer handoff](ri-full-closure-p01-handoff-modeled-amend-business-ack-132.md) ·
[Custody projection](ri-full-closure-p02-custody-retained-projection-132.md) ·
[Separate OMA guard proof](ri-full-closure-p12-expiry-authority-portability-129.md)
