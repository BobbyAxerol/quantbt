# Green Gate Mapping Clarification

21 November 2026. The attempted controller label `pure-green` was rejected
before child dispatch because the registered parser accepts successor labels
of the form `pure-sN`. No test/account/build was run by that rejected command.
Keep the existing green registration and mapping as historical preparation;
create a successor mapping `pure-s2`, `architecture-s2`, `format-s2` and a fresh
green registration before commands. Lexically final mapping makes the current
gates unambiguous without changing parser semantics or overwriting receipts.
All costs/deadline/caps and the exact production patch remain unchanged.
