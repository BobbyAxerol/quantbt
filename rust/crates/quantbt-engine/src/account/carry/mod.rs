//! Sparse economic lifecycle; owns no second balance book or strategy loop.
mod audit_snapshot;
mod borrowing;
mod execution_clock;
pub use execution_clock::*;
mod checkpoint;
mod controller_work;
mod financial;
mod fx;
mod imported_product_boundary;
mod imported_product_lifecycle;
mod income;
mod inputs;
mod math;
mod modeled_authority;
mod observations;
mod orders;
pub use orders::{
    CapitalResourceSnapshotV1, CapitalWorkingOrderResourceV1, ModeledBarFundingEpisodeV1,
    ModeledBarFundingVisitV1, ModeledBarPathFillV1,
};
mod runtime;
mod stream;
mod transfers;
mod types;
mod work;
pub use imported_product_boundary::ImportedProductBoundaryV1;
pub use imported_product_lifecycle::{IMPORTED_PRODUCT_LIFECYCLE_ID, ImportedProductLifecycleV1};
mod imported_correction;
pub use imported_correction::{IMPORTED_CORRECTION_SETUP_ID, ImportedCorrectionHandoffV1};
mod imported_fx_boundary;
pub use imported_fx_boundary::ImportedFxBoundaryV1;
mod imported_funding;
pub use imported_funding::{
    IMPORTED_FUNDING_SETUP_ID, ImportedFundingBoundaryV2, ImportedFundingBoundaryV3,
    ImportedFundingHandoffV1,
};
mod imported_opening_frontier;
pub use imported_opening_frontier::validate_imported_opening_frontier;
mod stream_checkpoint;
pub use stream::{FinancialInputClockV2, FinancialInputReceiptV2, FinancialInputStreamV2};
pub use stream_checkpoint::{FINANCIAL_CHECKPOINT_SCHEMA_V2, FinancialStreamCheckpointV2};
pub use stream_checkpoint::{
    decode_financial_owner_metadata_v2, encode_financial_owner_metadata_v2,
    financial_checkpoint_sha256_v2,
};
#[cfg(test)]
mod checkpoint_tests;
pub use checkpoint::{
    FINANCIAL_CHECKPOINT_SCHEMA_V1, FinancialContinuationWorkV1, FinancialSessionCheckpointV1,
};
#[cfg(test)]
mod test_safety;

pub use audit_snapshot::*;
pub use controller_work::BarControllerWorkSnapshotV1;
use controller_work::ControllerWorkV1;
pub use controller_work::{CONTROLLER_WORK_SCHEMA_V1, CONTROLLER_WORK_UNIT_V1};
pub use runtime::*;
pub use types::*;
pub use work::*;
