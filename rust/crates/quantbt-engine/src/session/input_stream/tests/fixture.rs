//! Complete original payload precedes assertions; create-only output names.
use super::*;
use crate::{checkpoint_codec as codec, session::transaction::MutableBarCheckpoint};
use serde::{Deserialize, Serialize};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::{
    fs::{self, OpenOptions},
    io::Write,
    path::{Path, PathBuf},
};

pub type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);
pub const OWNER_SCHEMA: &str = "q121.bar_stream30.owner.v1";
pub const CALLER_SCHEMA: &str = "q121.bar_stream30.caller.v1";
static CONSTRUCTORS: AtomicUsize = AtomicUsize::new(0);

pub fn directory() -> PathBuf {
    let p = PathBuf::from(
        std::env::var("QBT30_ORIGINAL_DIR").expect("explicit retained control directory required"),
    );
    assert!(p.is_absolute() && p.is_dir());
    p
}
pub fn write(name: &str, bytes: &[u8]) {
    assert!(!name.contains('/') && !name.contains(".."));
    let mut f = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(directory().join(name))
        .unwrap();
    f.write_all(bytes).unwrap();
}
pub fn record<T: Serialize>(name: &str, value: &T) {
    write(name, &codec::encode(value).unwrap());
}
pub fn checkpoint(
    owner: &FullSession,
    stream: &BarInputStreamV1,
    name: &str,
    caller: &[u8],
    metadata: &[u8],
) -> Vec<u8> {
    let value = owner.checkpoint_bar_input_stream_v1(
        stream,
        OWNER_SCHEMA,
        metadata,
        CallerStateV1::new(CALLER_SCHEMA.into(), caller.to_vec()).unwrap(),
    );
    match value {
        Ok(bytes) => {
            write(&format!("{name}.checkpoint.bin"), &bytes);
            write(
                &format!("{name}.sha256"),
                hex(&codec::digest(&bytes)).as_bytes(),
            );
            bytes
        }
        Err(error) => {
            write(
                &format!("{name}.checkpoint-error.txt"),
                error.to_string().as_bytes(),
            );
            record(
                &format!("{name}.fallback.bin"),
                &(
                    MutableBarCheckpoint::capture(owner),
                    &owner.owned_execution,
                    &owner.executed_outcomes,
                    owner.parent_outcomes.snapshot().unwrap(),
                ),
            );
            panic!("original checkpoint capture failed; actual fallback retained: {error}");
        }
    }
}
pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|v| format!("{v:02x}")).collect()
}
pub fn digest(bytes: &[u8]) -> [u8; 32] {
    codec::digest(bytes)
}

macro_rules! raw_step {
    ($($name:ident:$ty:ty),* $(,)?)=>{
        #[derive(Serialize,Deserialize)]
        pub struct RawStep {
            pub schema:String,pub bar:usize,pub mask:u8,pub generation:u64,
            pub cumulative:BarStreamWorkV1,pub physical:BarStreamWorkV1,
            $(pub $name:$ty),*
        }
        impl RawStep {
            fn capture(bar:usize,mask:u8,stream:&BarInputStreamV1,result:&FullStepResult)->Self {
                Self {schema:"quantbt.bar_stream.original_step.v1".into(),bar,mask,generation:stream.generation(),
                    cumulative:stream.cumulative_work(),physical:stream.physical_suffix_work(),
                    $($name:result.$name.clone()),*}
            }
        }
    };
}
raw_step!(equity:f64,positions:Vec<f64>,fee:f64,turnover:f64,funding:f64,initial_margin:f64,
    maintenance_margin:f64,liquidated:bool,liquidation_bar:i64,liquidation_reason:i64,
    fills:Vec<Vec<f64>>,events:Vec<Vec<i64>>,active_orders:Vec<Vec<f64>>,rejected_count:i64,
    canceled_count:i64,canceled_event_count:i64,fill_count:i64,event_count:i64,replace_count:i64);

pub fn step(
    owner: &mut FullSession,
    stream: &mut BarInputStreamV1,
    bar: usize,
    rows: &[Command],
    mask: u8,
) {
    let codes = rows.iter().flat_map(|v| v.0).collect::<Vec<_>>();
    let values = rows.iter().flat_map(|v| v.1).collect::<Vec<_>>();
    let expiry = rows.iter().map(|v| v.2).collect::<Vec<_>>();
    let result =
        owner.step_bar_input_stream_v1(stream, bar, &codes, &values, &expiry, rows.len(), mask);
    match &result {
        Ok((value, boundary_error)) => {
            record(
                &format!("bar-{bar}.step.bin"),
                &RawStep::capture(bar, mask, stream, value),
            );
            if let Some(error) = boundary_error {
                write(&format!("bar-{bar}.boundary-error.txt"), error.as_bytes());
            }
        }
        Err(error) => {
            write(&format!("bar-{bar}.error.txt"), error.as_bytes());
            record(
                &format!("bar-{bar}.fallback.bin"),
                &(
                    MutableBarCheckpoint::capture(owner),
                    &owner.owned_execution,
                    &owner.executed_outcomes,
                    owner.parent_outcomes.snapshot().unwrap(),
                ),
            );
        }
    }
    if let Some(error) = result.unwrap().1 {
        panic!("retained committed boundary error: {error}");
    }
    checkpoint(owner, stream, &format!("bar-{bar}"), b"c", b"m");
}
pub fn command(id: i64, symbol: usize, side: i64, quantity: f64, limit: Option<f64>) -> Command {
    let mut c = [0; CODE_WIDTH];
    c[0] = ACTION_PLACE;
    c[1] = symbol as i64;
    c[2] = side;
    c[3] = if limit.is_some() {
        ORDER_LIMIT
    } else {
        ORDER_MARKET
    };
    c[4] = TIF_GTC;
    c[6] = id;
    c[7] = -1;
    c[8] = -1;
    c[9] = id;
    c[10] = -1;
    c[12] = id;
    (c, [quantity, limit.unwrap_or(0.0), 0.0], -1)
}
pub fn single(bars: &[[f64; 4]], funding: &[f64]) -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            (1..=bars.len() as i64).map(|v| v * 10).collect(),
            bars.iter().map(|v| v[0]).collect(),
            bars.iter().map(|v| v[1]).collect(),
            bars.iter().map(|v| v[2]).collect(),
            bars.iter().map(|v| v[3]).collect(),
            vec![0.0; bars.len()],
            funding.to_vec(),
            funding.iter().map(|v| *v != 0.0).collect(),
            1,
        )
        .unwrap(),
    )
}
pub fn preparation(
    market: Arc<FullMarketData>,
    start: usize,
    end: usize,
    path: ModeledPathV1,
    close: bool,
) -> ChronologicalPreparationV1 {
    let profile = ChronologicalOHLCV1::new(
        market.timestamps_ns[start..end]
            .iter()
            .map(|v| v - 10)
            .collect(),
        path,
    );
    let profile = if close {
        profile.with_close_ingress()
    } else {
        profile
    };
    let symbols = market.n_symbols;
    ChronologicalPreparationV1::new(market, start, end, profile, vec![0.0; symbols], 0.0).unwrap()
}
#[allow(clippy::too_many_arguments)]
pub fn root(
    market: Arc<FullMarketData>,
    start: usize,
    end: usize,
    path: ModeledPathV1,
    close: bool,
    sizes: Vec<f64>,
    fees: Vec<f64>,
    steps: Vec<f64>,
    capacity: Option<Vec<f64>>,
    capital: f64,
    maintenance: f64,
    closeout: Option<f64>,
) -> (FullSession, BarInputStreamV1) {
    directory();
    let symbols = market.n_symbols;
    let prepared = preparation(Arc::clone(&market), start, end, path, close);
    let mut owner = FullSession::new_window(
        market,
        start,
        end,
        sizes,
        vec![10.0; symbols],
        fees,
        capital,
        maintenance,
        0.0,
        true,
    )
    .unwrap();
    let ordinal = CONSTRUCTORS.fetch_add(1, Ordering::Relaxed);
    record(
        &format!("constructor-{ordinal}.bin"),
        &(
            ordinal,
            owner.market_range(),
            owner.initial_capital,
            owner.positions.clone(),
        ),
    );
    owner.set_prepared_chronological_ohlc(&prepared).unwrap();
    owner.set_chronological_order_views(true).unwrap();
    owner.set_chronological_order_journal(true).unwrap();
    owner
        .set_owned_execution_v1(steps, vec![0.0; symbols], capacity, true, 1024)
        .unwrap();
    owner.set_executed_outcome_capture(1024).unwrap();
    owner.set_order_ambiguity_capture(1024).unwrap();
    if let Some(fee) = closeout {
        owner.set_capacity_closeout_v2(fee).unwrap();
    }
    let stream = owner
        .begin_bar_input_stream_v1(BarInputPolicyV1 {
            maximum_bars: 32,
            maximum_market_cells: 256,
        })
        .unwrap();
    (owner, stream)
}
pub fn plain(owner: &mut FullSession, id: i64) {
    use crate::session::owned_execution::{OwnedCommandPolicyV1, OwnedOrderRoleV1};
    owner
        .register_owned_commands_v1(
            2,
            vec![OwnedCommandPolicyV1 {
                source_index: id,
                owner: 1,
                role: OwnedOrderRoleV1::Plain,
                close_group_on_flat: false,
                exclusive_symbol: false,
                protection: None,
                target: None,
            }],
        )
        .unwrap();
}
pub fn complete(owner: &FullSession, stream: &BarInputStreamV1, label: &str) {
    record(
        "producer-completed.bin",
        &(
            label.to_owned(),
            CONSTRUCTORS.load(Ordering::Relaxed),
            owner.market_range(),
            stream.generation(),
            stream.cumulative_work(),
            stream.inherited_work(),
            stream.physical_suffix_work(),
        ),
    );
    write(
        "producer-status.txt",
        b"FINANCIAL_PRODUCER_COMPLETED_NOT_MONEY_ORACLE_PASS\n",
    );
}
pub fn original_path(relative: &str) -> PathBuf {
    let root = PathBuf::from(std::env::var("QBT30_LANE_ROOT").unwrap());
    assert!(root.is_absolute());
    root.join(relative)
}
pub fn read(path: &Path) -> Vec<u8> {
    fs::read(path).unwrap()
}
