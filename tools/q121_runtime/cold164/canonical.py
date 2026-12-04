"""Source-bound cold adapter to the existing canonical APF service, not NAV math."""
from dataclasses import dataclass

from ..campaign164_store import require
from .checkpoints import CONVENTION, CheckpointProjection


@dataclass(frozen=True)
class NativeCurrencyBinding:
    currency: str
    authority_path: str
    authority_sha256: str
    policy_source_sha256: str

    def __post_init__(self):
        require((self.currency, self.authority_path) in {
                    ("USDC", "tools/q121_runtime/stage3164_calendar_actual.py"),
                    ("USDT", "tools/q121_runtime/stage3164_shared_actual.py")}
                and all(len(s) == 64 and set(s) <= set("0123456789abcdef")
                        for s in (self.authority_sha256, self.policy_source_sha256)),
                "explicit source-bound quote currency and policy source required")


def canonical_checkpoint_panel(packet, projection: CheckpointProjection, binding: NativeCurrencyBinding):
    # Imports are concrete source modules admitted by the dedicated cold guard.
    from quantbt.diagnostics.apf.contracts import APFPlan, EvidenceBundle
    from quantbt.diagnostics.apf.normalization import normalize

    p = projection.record
    require(p["schema"] == CONVENTION and p["sidecar"]["manifest_sha256"] == packet.manifest_sha256
            and p["sidecar"]["extra_sha256"] == packet.extra_sha256,
            "projection must belong to the exact source packet")
    require(type(packet.request["reporting_currency"]) is int and packet.request["reporting_currency"] == 0
            and tuple(packet.request.get("accounts", ())) == (0,)
            and all(type(a) is int for a in packet.request["accounts"]),
            "only source-reconciled account-zero/reporting-currency-zero packets admitted")
    s = p["sidecar"]
    require(not s["blockers"] and s["external_flow_attestation"] == "SOURCE_BOUND_ATTESTED_NONE",
            "source reconciliation and no-flow attestation required")
    points = [dict(row) | {"event_refs": list(row["event_refs"])} for row in p["points"]]
    start, end = points[0]["time_ns"], points[-1]["time_ns"]
    revisions = [dict(source_id=role, revision=digest, kind=kind, depends_on=[], independent=True)
                 for role, kind, digest in (
                     ("saved_fill", "fill", packet.payload_digests["arrays"]),
                     ("saved_fee", "fee", packet.payload_digests["header"]),
                     ("saved_carry", "carry", packet.payload_digests["request"]),
                     ("saved_fx", "fx", packet.payload_digests["extra_arrays"]))]
    revisions.append(dict(source_id="saved_nav", revision=s["event_tape_sha256"], kind="valuation",
                          depends_on=[dict(source_id=r["source_id"], revision=r["revision"])
                                      for r in revisions], independent=False))
    manifest = dict(
        schema="quantbt.run_evidence.v1",
        key=dict(source_namespace=s["namespace"], producer_id="q121164-native-checkpoints",
                 run_id=s["run_id"], revision=projection.identity),
        alpha=dict(family_id=packet.entry["key"], version_id=packet.entry["family_digest"],
                   lineage_id=packet.entry["key"], code_digest=binding.policy_source_sha256,
                   parameter_binding=dict(kind="SCHEDULE", digest=packet.payload_digests["policy"])),
        scope=dict(scope_id="native-account-0", kind="ACCOUNT", members=[], attribution="ACCOUNT_ONLY"),
        clock=dict(start_ns=start, end_ns=end, watermark_ns=end,
                   available_at_ns=s["artifact_available_at_ns"], calendar="UTC_24x7", frequency_ns=None),
        stage="research", execution_environment="simulated", promotion_stage="research",
        evidence_role="retrospective", observation_status="modeled", status="COMMITTED",
        economics=dict(native_currency=binding.currency, risk_numeraire=binding.currency,
                       capital_basis="FULL_ACCOUNT", valuation_basis="FULL_ECONOMIC_NAV",
                       flow_contract="ATTESTED_NONE", flow_attestation=projection.identity,
                       execution_profile="retained-hybrid-pilot-not-venue-calibrated",
                       account_profile="source-reconciled-full-native-account-no-obligation-removal",
                       fee_profile="already-in-recorded-nav-no-second-subtraction",
                       funding_profile="retained-native-carry-already-in-nav"),
        reconciliation="RECONCILED", source_revisions=revisions, supersedes=None,
        worker_attempt="u08-checkpoints-01", research_attempt="q121164-cold-archive",
        runtime=dict(engine_version="source-cold-normalization", native_version="retained-not-imported",
                     source_digest=binding.authority_sha256,
                     data_snapshot_digest=packet.entry["market_identity"],
                     instrument_profile=binding.authority_path))
    bundle = EvidenceBundle.from_frames(manifest, economic_path=points, cashflows=[])
    plan = APFPlan(asof_ns=s["artifact_available_at_ns"], reporting_currency=binding.currency,
                   risk_numeraire=binding.currency, calendar="UTC_24x7", frequency_ns=None,
                   allowed_roles=("retrospective",))
    return bundle, plan, normalize(bundle, plan)
