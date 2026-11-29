"""Shared, opt-in pre-search diagnostics, independent of WFO/meta mode."""

from .access import AccessPolicy, AccessWitness
from .assessment import AlphaDiagnostics
from .contracts import (DiagnosticAdvice, DiagnosticAnalysis, DiagnosticBudget,
                        DiagnosticContext, DiagnosticObservation)
from .evidence import ExecutionEvidence, MissingInputs, PanelRow
from .identity import AnalysisKey, ExecutionKey, SelectionKey
from .planner import DiagnosticNeeds, compile_plan
from .report import AlphaDiagnosticReport
from .research_contracts import DiagnosticAccount, DiagnosticResearch, DiagnosticTrial
from .regime_catalog import bind_regime_evidence_source
from .regime_trial_evidence import freeze_regime_trial_ledger
from .reuse import DiagnosticReuse
from .decisions import (FoldDecisionEvidence, FoldSlot, MetricSupplement, ReportCohort,
                        ResearchDecisionReport, RetainedAccountReport, RetainedInterval,
                        freeze_regime_forward_evidence)
from .decisions.forward_comparison import RetainedForwardOrigin
from .calibration import (CalibrationRecipe, CalibrationWorksheet, Mode5RunPack,
                          CalibrationRunReport, calibration_handoff_capabilities,
                          ArchiveDonorPlan, CoordinateDonorTarget, continuous_donor_target)
from .archive import ArchiveReview
from .winner import (WinnerStateView, WinnerEvidence, WinnerBaseline,
                     WinnerQualificationRequest, WinnerQualificationReport, winner_subject)
from .apf import (APF, APFPlan, APFResult, QuantBTDiagnostics, EvidenceBudget, EvidenceBundle,
                  EvidenceManifest, RunKey, DirectoryEvidenceSource, InMemoryEvidenceSource,
                  ResolverEvidenceSource, LegacyEvidenceAdapter, evidence_from_backtest_result)
from .quick_context import QuickContextV1, QuickSourceAccessV1, QuickStateV1
from .quick_dossier import QuickDossier
from .quick_populations import freeze_quick_report_populations
from .regime_axis import RegimeAxisTapeV1, RegimeConfirmationSession, RegimeConfirmationV1
from .regime_conditional_risk import (
    RegimeConditionalRiskV1, campaign_concentration_witness, review_regime_campaign_concentration,
)
from .regime_exposure import RegimeExposureReferenceV1
from .regime_feature_bins import RegimeFeatureBinsV1
from .regime_forecast import regime_provider_capabilities
from .regime_funding_vintage import regime_funding_witness, review_regime_funding_vintage
from .regime_native_lifecycle import freeze_regime_funded_lifecycle, freeze_regime_liquidation_lifecycle
from .regime_percentile import RegimePercentileRuleV1, RegimeScoreV1, build_regime_percentile_tape
from .regime_vintages import RegimeCalendarPresetV1, RegimeNamespaceV1, review_regime_namespaces
from .quick_efficiency import (
    QuickCloseV1, QuickEfficiencyRuleV1, QuickEfficiencyTapeV1, build_quick_efficiency_tape,
)

__all__ = ["AccessPolicy", "AccessWitness", "AlphaDiagnostics", "AlphaDiagnosticReport",
    "DiagnosticAdvice", "DiagnosticAnalysis", "DiagnosticBudget", "DiagnosticContext",
    "DiagnosticAccount", "DiagnosticResearch", "DiagnosticTrial", "bind_regime_evidence_source",
    "freeze_regime_trial_ledger", "freeze_regime_forward_evidence",
    "DiagnosticObservation", "DiagnosticNeeds", "DiagnosticReuse", "ExecutionEvidence",
    "MissingInputs", "PanelRow", "ExecutionKey", "AnalysisKey", "SelectionKey", "compile_plan",
    "FoldDecisionEvidence", "FoldSlot", "MetricSupplement", "ReportCohort", "ResearchDecisionReport",
    "RetainedAccountReport", "RetainedForwardOrigin", "RetainedInterval", "CalibrationRecipe", "CalibrationWorksheet",
    "Mode5RunPack", "CalibrationRunReport", "ArchiveReview", "calibration_handoff_capabilities",
    "WinnerStateView", "WinnerEvidence", "WinnerBaseline", "WinnerQualificationRequest",
    "WinnerQualificationReport", "winner_subject", "ArchiveDonorPlan", "CoordinateDonorTarget",
    "continuous_donor_target", "APF", "APFPlan", "APFResult", "QuantBTDiagnostics", "EvidenceBudget",
    "EvidenceBundle", "EvidenceManifest", "RunKey", "DirectoryEvidenceSource", "InMemoryEvidenceSource",
    "ResolverEvidenceSource", "LegacyEvidenceAdapter", "evidence_from_backtest_result",
    "QuickContextV1", "QuickSourceAccessV1", "QuickStateV1", "QuickDossier",
    "freeze_quick_report_populations",
    "RegimeAxisTapeV1", "RegimeConfirmationSession", "RegimeConfirmationV1",
    "RegimeConditionalRiskV1", "campaign_concentration_witness", "review_regime_campaign_concentration",
    "RegimeExposureReferenceV1", "RegimeFeatureBinsV1",
    "regime_provider_capabilities",
    "RegimePercentileRuleV1", "RegimeScoreV1", "build_regime_percentile_tape",
    "RegimeCalendarPresetV1", "RegimeNamespaceV1", "review_regime_namespaces",
    "regime_funding_witness", "review_regime_funding_vintage",
    "freeze_regime_funded_lifecycle", "freeze_regime_liquidation_lifecycle",
    "QuickCloseV1", "QuickEfficiencyRuleV1", "QuickEfficiencyTapeV1", "build_quick_efficiency_tape"]
