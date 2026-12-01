"""Point-in-time review of published estimates and owner-recorded funding rates."""

from dataclasses import asdict
from decimal import Decimal, InvalidOperation

from quantbt.core.carry import CarryEvent
from quantbt.mode5.diagnostics.access import AccessPolicy, AccessWitness
from quantbt.mode5.diagnostics.identity import digest
from quantbt.mode5.dossier.records import Record

from .apf.contracts import integer
from .regime_catalog import _is_sha256, bind_regime_evidence_source


def _ready(event):
    received = event.available_at if event.received_at is None else event.received_at
    for value in (received, event.available_at, event.economic_at):
        integer(value, "funding publication clock")
    return max(event.economic_at, event.available_at, received)


def regime_funding_witness(event, *, source_id, role):
    """Bind one exact provider event to its retained owner request digest."""
    if type(event) is not CarryEvent or event.kind not in ("funding_estimate", "funding_payment"):
        raise TypeError("typed funding estimate or payment event required")
    if not _is_sha256(source_id):
        raise ValueError("exact funding owner request digest required")
    artifact_id = digest(dict(schema="quantbt.ri.funding_event.v1", event=asdict(event), request_id=source_id))
    return bind_regime_evidence_source(artifact_id, role=role, start_ns=event.economic_at - 1,
                                       end_ns=event.economic_at, ready_ns=_ready(event))


def _read(candidate, *, kind, source_id, access, cutoff_ns, max_age_ns=None):
    if candidate is None:
        return dict(status="MISSING", rate=None, reason="SOURCE_EVENT_MISSING")
    if type(candidate) is not tuple or len(candidate) != 2:
        raise TypeError("funding observation must carry the original event and witness")
    event, witness = candidate
    if type(event) is not CarryEvent or event.kind != kind or type(witness) is not AccessWitness:
        raise TypeError("funding input requires its own event kind and witness")
    ready = _ready(event)
    if ready > cutoff_ns:
        return dict(status="MISSING", rate=None, reason="SOURCE_NOT_AVAILABLE_AT_CUTOFF")
    if witness != regime_funding_witness(event, source_id=source_id, role=witness.role):
        raise PermissionError("funding witness differs from the exact owner event")
    access.require(witness)
    fields = dict(event_id=event.event_id, economic_at_ns=event.economic_at, ready_ns=ready, witness_id=witness.identity)
    if max_age_ns is not None and cutoff_ns - event.economic_at >= max_age_ns:
        return dict(status="STALE", rate=None, reason="ESTIMATE_AGE_LIMIT", **fields)
    try:
        valid = type(event.rate) is str and Decimal(event.rate).is_finite()
    except InvalidOperation:
        valid = False
    if not valid:
        raise ValueError("exact finite decimal funding rate required")
    return dict(status="AVAILABLE", rate=event.rate, reason=None, **fields)


def review_regime_funding_vintage(*, source_id, estimate, final, access, cutoff_ns, max_estimate_age_ns):
    """Review two explicitly selected owner events at an inclusive publication cutoff."""
    integer(cutoff_ns, "funding cutoff")
    integer(max_estimate_age_ns, "maximum estimate age", minimum=1)
    if not _is_sha256(source_id):
        raise ValueError("exact funding owner request digest required")
    if type(access) is not AccessPolicy or access.purpose != "diagnostic" or cutoff_ns > access.cutoff_ns:
        raise PermissionError("current diagnostic policy does not authorize this cutoff")
    predicted = _read(estimate, kind="funding_estimate", source_id=source_id, access=access,
                      cutoff_ns=cutoff_ns, max_age_ns=max_estimate_age_ns)
    payment = _read(final, kind="funding_payment", source_id=source_id, access=access, cutoff_ns=cutoff_ns)
    return Record.of(dict(schema="quantbt.ri.funding_vintage_review.v1", cutoff_ns=cutoff_ns,
                          usage="DESCRIPTIVE_ONLY", estimate=predicted, final=payment,
                          usage_id=digest(dict(policy=access.identity, cutoff_ns=cutoff_ns,
                                               dependencies=[row["witness_id"] for row in (predicted, payment)
                                                             if "witness_id" in row]))))
