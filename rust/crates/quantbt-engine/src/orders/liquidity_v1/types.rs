use crate::session::ModeledPathV1;
use quantbt_domain::ids::AccountId;

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum LiquidityFidelityV1 {
    Synthetic,
    ObservedL1,
    ObservedL2,
    BarConditional,
    ModeledBarPathV1,
    ModeledBarPathSuffixV1 {
        execution_open_at: i64,
        execution_end_at: i64,
    },
    ModeledBarPathLifecycleV1 {
        execution_open_at: i64,
        execution_end_at: i64,
    },
    ModeledBarPathRiskV1 {
        execution_open_at: i64,
        execution_end_at: i64,
    },
    ModeledBarPathCrossMarketV1 {
        execution_open_at: i64,
        execution_end_at: i64,
        primary_symbol: u32,
        hedge_symbol: u32,
    },
    ModeledBarPathPooledMarketV1 {
        execution_open_at: i64,
        execution_end_at: i64,
        primary_symbol: u32,
        hedge_symbol: u32,
        third_symbol: Option<u32>,
        trading_accounts: [AccountId; 2],
    },
}

#[derive(Clone, Copy)]
pub(crate) struct ModeledCrossMarketRosterV1 {
    pub primary_symbol: u32,
    pub hedge_symbol: u32,
    pub third_symbol: Option<u32>,
    pub trading_accounts: Option<[AccountId; 2]>,
}

impl ModeledCrossMarketRosterV1 {
    pub fn symbols(self) -> impl Iterator<Item = u32> {
        [
            Some(self.primary_symbol),
            Some(self.hedge_symbol),
            self.third_symbol,
        ]
        .into_iter()
        .flatten()
    }

    pub fn trades(self, account: AccountId, primary_account: AccountId) -> bool {
        self.trading_accounts
            .map_or(account == primary_account, |accounts| {
                accounts.contains(&account)
            })
    }
}

impl LiquidityFidelityV1 {
    pub fn is_bar_model(self) -> bool {
        matches!(self, Self::BarConditional) || self.is_modeled_path()
    }

    pub fn is_modeled_path(self) -> bool {
        matches!(
            self,
            Self::ModeledBarPathV1
                | Self::ModeledBarPathSuffixV1 { .. }
                | Self::ModeledBarPathLifecycleV1 { .. }
                | Self::ModeledBarPathRiskV1 { .. }
                | Self::ModeledBarPathCrossMarketV1 { .. }
                | Self::ModeledBarPathPooledMarketV1 { .. }
        )
    }

    pub fn has_modeled_order_lifecycle(self) -> bool {
        matches!(
            self,
            Self::ModeledBarPathLifecycleV1 { .. }
                | Self::ModeledBarPathRiskV1 { .. }
                | Self::ModeledBarPathCrossMarketV1 { .. }
                | Self::ModeledBarPathPooledMarketV1 { .. }
        )
    }

    pub(crate) fn has_modeled_maintenance(self) -> bool {
        matches!(
            self,
            Self::ModeledBarPathRiskV1 { .. }
                | Self::ModeledBarPathCrossMarketV1 { .. }
                | Self::ModeledBarPathPooledMarketV1 { .. }
        )
    }

    pub(crate) fn modeled_cross_markets(self) -> Option<ModeledCrossMarketRosterV1> {
        match self {
            Self::ModeledBarPathCrossMarketV1 {
                primary_symbol,
                hedge_symbol,
                ..
            } => Some(ModeledCrossMarketRosterV1 {
                primary_symbol,
                hedge_symbol,
                third_symbol: None,
                trading_accounts: None,
            }),
            Self::ModeledBarPathPooledMarketV1 {
                primary_symbol,
                hedge_symbol,
                third_symbol,
                trading_accounts,
                ..
            } => Some(ModeledCrossMarketRosterV1 {
                primary_symbol,
                hedge_symbol,
                third_symbol,
                trading_accounts: Some(trading_accounts),
            }),
            _ => None,
        }
    }

    pub(crate) fn modeled_suffix_bounds(self) -> Option<(i64, i64)> {
        match self {
            Self::ModeledBarPathSuffixV1 {
                execution_open_at,
                execution_end_at,
            }
            | Self::ModeledBarPathLifecycleV1 {
                execution_open_at,
                execution_end_at,
            }
            | Self::ModeledBarPathRiskV1 {
                execution_open_at,
                execution_end_at,
            }
            | Self::ModeledBarPathCrossMarketV1 {
                execution_open_at,
                execution_end_at,
                ..
            }
            | Self::ModeledBarPathPooledMarketV1 {
                execution_open_at,
                execution_end_at,
                ..
            } => Some((execution_open_at, execution_end_at)),
            _ => None,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct LiquiditySpecV1 {
    pub revision: u64,
    pub model_id: u64,
    pub fidelity: LiquidityFidelityV1,
    pub maximum_levels: usize,
    pub maximum_age_ns: i64,
    pub participation_ppm: Option<u32>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct BookLevelV1 {
    pub side: i8,
    pub price_ticks: i64,
    pub lots: i64,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub enum LiquidityEventKindV1 {
    Snapshot {
        reset: bool,
    },
    Absolute,
    Delta,
    Trade {
        trade_id: u64,
        aggressor_side: i8,
        price_ticks: i64,
        lots: i64,
    },
    Gap,
    /// `apply(..., known_at)` is the close/availability time, strictly after open.
    Bar {
        price_ticks: i64,
        volume_lots: i64,
        open_at: i64,
    },
    /// Explicit scenario market status. A new epoch reset reopens trading.
    MarketHalt,
    /// An ordered synthetic path derived from completed OHLC. The close is the
    /// supplied availability clock, while the path has no observed timestamps.
    ModeledBarPathV1 {
        path: ModeledPathV1,
        open_ticks: i64,
        high_ticks: i64,
        low_ticks: i64,
        close_ticks: i64,
        volume_lots: i64,
        open_at: i64,
    },
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct LiquidityBookEventV1 {
    pub symbol: u32,
    pub epoch: u64,
    pub sequence: u64,
    /// Some(p) requires p == the previous source sequence; None only promises
    /// increasing sequence IDs, NEVER implicit numeric contiguity.
    pub previous_sequence: Option<u64>,
    pub kind: LiquidityEventKindV1,
    pub levels: Vec<BookLevelV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum LiquidityApplyV1 {
    Applied,
    Duplicate,
    Gap,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct LiquidityLevelViewV1 {
    pub symbol: u32,
    pub side: i8,
    pub price_ticks: i64,
    pub displayed_lots: i64,
    pub consumed_lots: i64,
    pub available_lots: i64,
    pub epoch: u64,
    pub sequence: u64,
    /// Source validity only; use snapshots_at for as-of freshness/access masks.
    pub valid: bool,
    /// Last depth observation, not the latest unrelated trade's timestamp.
    pub known_at: i64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LiquidityBarViewV1 {
    pub price_ticks: i64,
    pub volume_lots: i64,
    pub capacity_lots: i64,
    pub consumed_lots: i64,
    pub available_lots: i64,
    pub open_at: i64,
    pub close_at: i64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LiquiditySymbolViewV1 {
    pub symbol: u32,
    pub epoch: u64,
    pub sequence: u64,
    pub valid: bool,
    pub known_at: i64,
    pub invalidated_at: Option<i64>,
    pub truncated: bool,
    pub retained_levels: usize,
    /// Both bid/ask bar rows mirror this ONE capacity; never sum those rows.
    pub bar: Option<LiquidityBarViewV1>,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct LiquidityCountersV1 {
    /// Newly admitted source identities, including gap observations.
    pub events: u64,
    /// Reconstruction/validation entries visited; read-only queries not counted.
    pub levels_visited: u64,
    pub consumptions: u64,
    pub lots_consumed: u64,
    pub gaps: u64,
    pub resets: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct LiquidityConsumptionV1 {
    pub symbol: u32,
    pub book_side: i8,
    pub price_ticks: i64,
    pub lots: i64,
}

/// The caller supplies a causally eligible, declared external displayed estimate
/// at this price. A quote is not a claim of observed individual-order priority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct QueueRestV1 {
    pub order_id: u64,
    pub symbol: u32,
    pub epoch: u64,
    pub side: i8,
    pub price_ticks: i64,
    pub lots: i64,
    pub external_displayed_lots: i64,
    pub known_at: i64,
}

#[derive(Clone, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct QueueOrderViewV1 {
    pub order_id: u64,
    pub symbol: u32,
    pub epoch: u64,
    pub side: i8,
    pub price_ticks: i64,
    pub remaining_lots: i64,
    pub external_ahead_lots: i64,
    pub own_ahead_lots: i64,
    pub priority: u64,
    pub valid: bool,
    pub known_at: i64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct QueueGrantV1 {
    pub order_id: u64,
    pub symbol: u32,
    pub side: i8,
    pub price_ticks: i64,
    pub lots: i64,
    pub trade_id: u64,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct QueueCountersV1 {
    /// Cursor begin admits a print; the all-grants API counts it on commit.
    pub trades: u64,
    pub entries_visited: u64,
    pub lots_granted: u64,
    pub external_lots_removed: u64,
    pub gaps: u64,
    pub resets: u64,
}

pub const MAXIMUM_LEVELS_V1: usize = 1_000;
pub const MAXIMUM_SYMBOLS_V1: usize = 256;
/// Each retained identity/trade/bar/order/reset map is independently bounded.
pub const MAXIMUM_RETAINED_IDENTITIES_V1: usize = 100_000;
pub const MAXIMUM_RETAINED_LEVELS_PER_SYMBOL_V1: usize = 65_536;
