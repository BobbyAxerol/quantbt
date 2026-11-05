# Actor Information Frontiers

Each event has economic, available and received times plus a dispatch instant,
source sequence, phase, semantic identity and explicit causes. Physical phases
cannot dispatch before their economic time. Observation/announcement phases can
be known before a future effective date; publication is not execution.

Exchange and venue-native observation frontiers use the record's declared local
availability. Client knowledge uses max(available, received). A client fill at12
must not appear in a decision at11 merely because exchange execution was10.
Each dispatched actor wake also has a logical knowledge watermark: a later
same-timestamp event cannot leak backwards through an equal wall-clock cutoff.

Observation filtering returns original and later correction records separately.
It never rewrites an earlier decision vintage. Already-announced future-effective
data stays in the allowed information set; an old observation corrected later
does not enter the earlier prefix. Owners must supply actor-authorized payloads:
clock filtering does not make private venue data public or infer publication.

Prefix tests compare decision/event records at the same information frontier,
without forced close at a truncated endpoint. Admitted pending timers remain
queued. Scenario/event identities must be semantic, not worker or unseen-suffix
hashes. The foundation clock does not introduce an RNG or change existing WFO
samplers; stochastic liquidity streams require their own later profile tests.

The public generic completed-bar context owns immutable copies of only the five
visible OHLCV rows. It does not expose the complete future tape via ndarray.base.
Numeric contexts remain checked ephemeral proxies; escaped batch arrays are
independently owned read-only NumPy snapshots. This is an SDK data contract, not
a sandbox for arbitrary Python that can inspect its own external data sources.
