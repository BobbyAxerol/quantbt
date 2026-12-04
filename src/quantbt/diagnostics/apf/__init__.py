"""Read-only Alpha-Portfolio Fit evidence and exact return normalization."""
from .adapters import LegacyEvidenceAdapter, evidence_from_backtest_result
from .baseline import PortfolioBaseline
from .clock_views import resample_returns
from .contracts import APFPlan, EvidenceBudget, EvidenceBundle, EvidenceManifest, RunKey
from .errors import ArchiveSecurityError, EvidenceConflict, EvidenceError, ResourceLimit
from .exports import export_evidence
from .results import APFResult
from .recipes import APFMandate, APFRecipe
from .registration import APFResearchRegistration
from .endpoint_weights import APFEndpointWeights
from .risk_contracts import APFRiskComparisonV1
from .regime_contracts import APFRegimeAllocationV1, APFRegimeComparisonV1, APFRegimeRunAccessV1
from .regime_dossier import APFRegimeDossier
from .replay_contracts import APFJointReplayCase, APFJointReplayPlan
from .attribution_contracts import APFAccountAttribution
from .bridge import ExecutionEvidence, reconcile_execution, replay_request_manifest
from .execution_stages import ExecutionStageReview
from .execution_capture import FinancialExecutionWitness, capture_financial_execution
from .service import QuantBTDiagnostics
from .sources import DirectoryEvidenceSource, InMemoryEvidenceSource, ResolverEvidenceSource

APF = QuantBTDiagnostics

__all__ = ["APF", "QuantBTDiagnostics", "APFPlan", "APFResult", "EvidenceBudget", "EvidenceBundle",
    "EvidenceManifest", "RunKey", "PortfolioBaseline", "DirectoryEvidenceSource", "InMemoryEvidenceSource", "ResolverEvidenceSource",
    "LegacyEvidenceAdapter", "evidence_from_backtest_result", "resample_returns", "ArchiveSecurityError",
    "EvidenceConflict", "EvidenceError", "ResourceLimit", "export_evidence", "APFRecipe", "APFMandate",
    "APFJointReplayCase", "APFJointReplayPlan", "APFAccountAttribution",
    "APFResearchRegistration", "APFEndpointWeights", "APFRiskComparisonV1",
    "APFRegimeAllocationV1", "APFRegimeComparisonV1", "APFRegimeDossier", "APFRegimeRunAccessV1",
    "ExecutionEvidence", "ExecutionStageReview", "reconcile_execution", "replay_request_manifest",
    "FinancialExecutionWitness", "capture_financial_execution"]
