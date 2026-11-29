# Imported V6 opening frontier and native cash

A detached V6 predecessor owns its inclusive closing timestamp. The prior
wheel accepted a successor's 50-unit spot fill on that timestamp. Native
available balances changed from [1260, 0, 1104, 0] to [1210, 50, 1104, 0].
The journal retained the fill, and the outcome join rejected it later.
Moving only the posting to the next timestamp produced the same terminal
native cash and an available outcome. Both results reproduced under isolated
margin and pooled cross margin.

The current native stream validates the sealed predecessor's frontier before
constructing an owner or committing an append. Raw financial inputs, recorded
order operations, actionable order events and carry events that can establish
obligations or post cash have to follow that frontier. Opening configuration,
product definitions and mark or FX observations can share the opening time.
The original opening cash and price witness checks still apply.

A restore checks both the packet's supplied tape and the journal it retained.
It refuses the four original invalid pending and processed packets before
they become a live owner. The four valid historical packets restore using
the same root identity. A pending packet processes its four original suffix
fills. A processed packet adds zero fills. Both reproduce terminal cash
[1269, 0, 1104, 0], two closed actions, net PnL −27, allocated fees 13 and
win rate 50%. Alpha and Beta close at receipts 49 and 33.

Use a native wheel that advertises `financial_imported_opening_frontier_v1`.
Submit successor money events after the sealed predecessor close. Same-time
phasing across detached owners still needs its own recorded authority. Keep
prior failed packets and associated logs with their original scope.

General outcome and durable restore, margin, partial liquidity, asynchronous
authority, FX and hedge remain open. The historical Rust missing boundary,
opt-in Nautilus owned stop and modeled OHLC/OLHC paths retain their recorded
scope. CI, release, push and default promotion were outside this run.

[Main plan](../../../upgrade/implement.md#q121-16-8) ·
[General completion requirements](GENERAL_COMPLETION_REQUIREMENTS.md)

The source and both installed roles each passed 64 affected native tests. The source passed 3319 strict tests. The native roster passed 1035 unit tests and 47 product tests. Twelve unit tests remained ignored. The final cleanup inspected 174 host processes and left zero bytes in lane scratch. Available disk increased by 24576 bytes during cleanup.
