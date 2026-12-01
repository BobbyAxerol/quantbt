# RI Phase 1 — Q121 /123 publication audit

**Status.** BLOCKED_Q121_CUSTODY_PARENT_METADATA.

Q121 commit 401a5ab590e1ba644bb7f95c12e3463a0c2a362f has Git parent c79d52d111c18ad14bc0d61ed01b50132f3f390b. The
qualified result confirms that base. The original `exit-custody.json`
field `parent` and `final-validation.json` field `predecessor_commit`
contain the same unified-plan diff header. The publisher reassigns
its `head` variable while splitting the plan diff. The malformed
values remain in the exact published receipts.

The read-only audit checks all 45 committed publication paths and
projects 542,282 custody entries from the /122 predecessor through
157 additions and 39 authorized changes. Rust source comparison
separates 22 changed or new content paths from five expanded
inventory paths whose bytes already match the tooling Git parent.
The verifier checks 167 pins twice with no scratch.

The preceding readback verifies 590 pins, six focused cases, 18
combined source cases, 155 direct-wheel cases and the linked exact
regression for the byte-identical sdist wheel. It verifies six
synthetic packets without deserializing a checkpoint and Rust
results of 1,095 passed and 12 ignored. Cold settlement preserves
claims 8 and 5, whole-path net PnL -27 and -36, and scoped net
-96 with baselines 2373 and 2364. The first RI cold verifier missed
the two scoped fields. Both verifier attempts are retained.

Q121 owns the parent-metadata correction. Bind the exact /123
commit, its Git parent, its /122 custody parent and the three
original receipt digests. A successor must preserve the original
publication bytes. Phase 1 intake, Phase 2 custody and the /123
installed Phase 12 gate await that binding. RI's current qualified
producer is /122. There was no new execution, restore or holdout
access.
[Machine receipt](ri-full-closure-p01-detached-modeled-correction-123-publication-audit.json)
