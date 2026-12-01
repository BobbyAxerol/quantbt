//! Sparse economic lifecycle; owns no second balance book or strategy loop.
mod borrowing;
mod audit_snapshot;
mod execution_clock;
pub use execution_clock::*;
mod financial;
mod modeled_authority;
mod fx;
mod income;
mod math;
mod orders;
mod inputs;
mod runtime;
mod observations;
mod transfers;
mod types;
mod work;
mod controller_work;
mod checkpoint;
mod stream;
mod imported_product_boundary;
mod imported_product_lifecycle;
pub use imported_product_boundary::ImportedProductBoundaryV1;
pub use imported_product_lifecycle::{IMPORTED_PRODUCT_LIFECYCLE_ID, ImportedProductLifecycleV1};
mod imported_correction;
pub use imported_correction::{IMPORTED_CORRECTION_SETUP_ID, ImportedCorrectionHandoffV1};
mod imported_fx_boundary;
pub use imported_fx_boundary::ImportedFxBoundaryV1;
mod imported_funding;
pub use imported_funding::{IMPORTED_FUNDING_SETUP_ID, ImportedFundingBoundaryV2, ImportedFundingHandoffV1};
mod imported_opening_frontier;
pub use imported_opening_frontier::validate_imported_opening_frontier;
mod stream_checkpoint;
pub use stream::{FinancialInputClockV2, FinancialInputReceiptV2, FinancialInputStreamV2};
pub use stream_checkpoint::{FINANCIAL_CHECKPOINT_SCHEMA_V2, FinancialStreamCheckpointV2};
pub use stream_checkpoint::{encode_financial_owner_metadata_v2, decode_financial_owner_metadata_v2, financial_checkpoint_sha256_v2};
#[cfg(test)]
mod checkpoint_tests;
pub use checkpoint::{FINANCIAL_CHECKPOINT_SCHEMA_V1, FinancialContinuationWorkV1, FinancialSessionCheckpointV1};
#[cfg(test)]
mod test_safety;

pub use runtime::*;
pub use audit_snapshot::*;
pub use types::*;
pub use work::*;
pub use controller_work::BarControllerWorkSnapshotV1;
pub use controller_work::{CONTROLLER_WORK_SCHEMA_V1, CONTROLLER_WORK_UNIT_V1};
use controller_work::ControllerWorkV1;
