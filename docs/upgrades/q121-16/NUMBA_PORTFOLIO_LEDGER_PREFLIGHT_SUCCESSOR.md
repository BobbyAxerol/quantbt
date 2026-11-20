# Portfolio Preflight Schema Successor

The successor suite stopped at 14 PASS/1 FAIL: unlike the units producer,
portfolio's actual record schema forbids raw owner words before dispatch. The
new fixture incorrectly supplied fresh words at that frontier, and the strict
original constructor correctly refused it. No kernel/JIT/account ran.

Preserve the source/test preimages, FAIL and costs. Remove the unreachable
fresh-word preflight branch copied from the units mapping; portfolio preflight
requires an explicitly observed preparation error, no dispatch and no raw
owner. Test the forbidden fresh-word record as negative, retaining the valid
no-owner preflight zero control. Do not change either original capture schema
or financial semantics. Requalify the affected portfolio suite; source/cold,
resource caps and 08:30 UTC deadline remain unchanged.
