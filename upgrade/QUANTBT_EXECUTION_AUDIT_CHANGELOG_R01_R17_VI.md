# QuantBT · Tra cứu thay đổi nghiệp vụ vòng 1–17

Đọc từ lịch sử Git local của nhánh `feat/causal-execution-conformance`. Phạm vi từ sau `ce61ec90d65b51b88813e175779aad4d3a4893cd` đến hết `b471014a87e5d251a3258b0e1165bdd3bbab85f8`. Cả 58 commit ghi tác giả BobbyAxerol. Có 24 commit chạm `src/` hoặc `rust/`. Vòng 10 và 12 chỉ bổ sung kiểm thử và tài liệu.

181 đường dẫn khác nhau gồm 67 tệp Python trong src, 34 tệp Rust triển khai, 64 tệp kiểm thử gồm 2 tệp Rust và 16 tệp tài liệu hoặc quy tắc. Số tệp tính theo đường dẫn. Một tệp có thể thay đổi trong nhiều commit.

Bảng đầu nêu phần thay đổi theo vòng. [Danh mục commit](#danh-mục-commit) ghi số file ở từng nhóm. [Chỉ mục file](#chỉ-mục-file) nối từng đường dẫn với mọi commit đã sửa file đó. Các liên kết file mở bản hiện tại trong worktree. Dùng `git show <SHA> -- <path>` để đọc đúng thay đổi lịch sử. Phạm vi nghiệm thu và nợ từng vòng ở [guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md).

| Vòng | Nghiệp vụ | Commit đổi mã thực thi | Bàn giao |
|---|---|---|---|
| 17 | Giữ phần dư giá vốn, PnL khi đóng từng phần, đảo chiều và restore. Kiểm phí, rebate và correction. | `b477733` | `b471014` |
| 16 | Đối soát funding, margin và báo cáo khi nhiều sự kiện cùng timestamp. | `aeaa715` | `7b04e8f` |
| 15 | Mang phần dư equity qua fill, mark và checkpoint trong chuỗi dài. | `e1e8631` | `83f6d02` |
| 14 | Dùng lot đã chấp nhận tại các ngưỡng kinh tế và đối soát thanh lý từng phần. | `01aab54` | `25ad128` |
| 13 | Xét maintenance ngay tại điểm chạm bảo vệ đầu tiên khi đổi độ phân giải. | `fb0a59a` | `2a4faba` |
| 12 | Kiểm tranh chấp vốn, funding, partial và thanh lý trên tài khoản chung. Giữ runtime vòng 11. | Giữ nguyên | `34a6322` |
| 11 | Tính chênh lệch target theo lot và đối chiếu kinh tế giữa các endpoint. | `df5b12b` | `912a8aa` |
| 10 | Kiểm bằng chuỗi có seed, thứ tự ưu tiên, depth, trailing và nhiều lần khôi phục. Giữ runtime vòng 9. | Giữ nguyên | `55aa36f` |
| 9 | Chốt funding đúng fixing, tách quyền giảm khỏi bracket và mandate, từ chối collateral khai thiếu. | `997d568`, `233749a`, `49de2ff` | `a57d267` |
| 8 | Kiểm quyền giảm theo fill đã nhận và định giá stress hedge BAR1M theo FX tại thời điểm ghi sổ. | `b652fcf` | `3b25951` |
| 7 | Giới hạn quyền giảm theo vị thế thực, stress chung và công bố các profile legacy đã retired. | `3ff0d30` | `4ee9527` |
| 6 | Ràng buộc chủ lệnh bracket, hedge và portfolio, đối soát theo từng ví. | `da6e69c` | `dbf272e` |
| 5 | Phân bổ mục tiêu NET theo NAV đã nhận, đối soát fill và phí trên tài khoản chung. | `e30156b` | `5b93d48` |
| 4 | Sửa ngưỡng lot, notional, giá chạm, margin theo lưới, mark đầu tiên và điều kiện niêm yết. | `88df9a8`, `a58e8fa`, `459574f` | `fe68cdf` |
| 3 | Đồng bộ direct và prepared, chuẩn hóa funding, lot của package, hedge options và cutoff từng fold. | `c3d5e9f`, `5d1774b`, `a3d9c80`, `8647078` | `1813bdb` |
| 2 | Chuẩn hóa lịch UTC và ràng buộc clock chiến lược WFO từ tính điểm tới triển khai. | `8a4359f`, `e36ea04` | `a91a51d` |
| 1 | Gắn dữ liệu thưa, nhãn thời gian dạng chữ và từng hàng nến với clock khớp lệnh. | `ecabcb5`, `af15330` | `9a77eb5` |

## Danh mục commit

| Vòng | SHA | Tiêu đề gốc | Python | Rust | Kiểm thử | Tài liệu |
|---|---|---|---:|---:|---:|---:|
| 17 | `b477733` | Carry entry cost and partial realization through V4/V5 exits and checkpoints | 6 | 6 | 4 | 3 |
| 17 | `b471014` | Record round 17 installed closeout and history checks | 0 | 0 | 0 | 2 |
| 16 | `aeaa715` | Reconcile simultaneous funding and margin across V4/V5 account boundaries | 7 | 7 | 5 | 3 |
| 16 | `7b04e8f` | Record round 16 same-timestamp accounting and installed wheel evidence | 0 | 0 | 0 | 2 |
| 15 | `e1e8631` | Carry sub-ULP equity postings across chronological fills, marks and cold restores | 14 | 14 | 3 | 4 |
| 15 | `83f6d02` | Record round 15 long-run ledger verification on both installed wheels | 0 | 0 | 0 | 2 |
| 14 | `01aab54` | Use committed lot values at economic boundaries and reconcile partial liquidations | 15 | 9 | 3 | 4 |
| 14 | `25ad128` | Record installed round 14 threshold oracles and cleanup | 0 | 0 | 0 | 2 |
| 13 | `fb0a59a` | Resolve intrabar maintenance at first protective touch across resolutions | 2 | 2 | 2 | 4 |
| 13 | `2a4faba` | Record round 13 installed resolution checks and cleanup | 0 | 0 | 0 | 2 |
| 12 | `5b90138` | Reconcile shared capital, funding and liquidation at contested fill boundaries | 0 | 0 | 2 | 3 |
| 12 | `34a6322` | Record installed shared-capital verification and scoped cleanup | 0 | 0 | 0 | 2 |
| 11 | `df5b12b` | Resolve conditional target deltas in lots and reconcile execution routes | 1 | 1 | 2 | 3 |
| 11 | `912a8aa` | Record round 11 installed equivalence checks and cleanup | 0 | 0 | 0 | 2 |
| 10 | `011c8b4` | Exercise seeded shared liquidity, intrabar protection and repeated cold recovery | 0 | 0 | 6 | 3 |
| 10 | `55aa36f` | Record round ten installed replay evidence and retained scope | 0 | 0 | 0 | 2 |
| 9 | `997d568` | Read shared BAR1M funding at the actual fixing visit and publication frontier | 3 | 0 | 1 | 3 |
| 9 | `233749a` | Isolate received reductions from bracket and mandate inventory across shared books | 3 | 0 | 2 | 3 |
| 9 | `49de2ff` | Reject incomplete hedge pool collateral and verify stress and residual depth | 1 | 0 | 2 | 3 |
| 9 | `a57d267` | Record round nine installed execution evidence and remaining boundaries | 0 | 0 | 0 | 2 |
| 8 | `b652fcf` | Bind shared reductions to received fills and settle BAR1M hedge stress at committed FX | 12 | 8 | 4 | 5 |
| 8 | `3b25951` | Record round eight installed parity, evidence boundaries and cleanup | 0 | 0 | 0 | 2 |
| 7 | `3ff0d30` | Bind shared reductions to actual holdings, support joint hedge stress and retire legacy execution profiles | 10 | 4 | 3 | 12 |
| 7 | `4ee9527` | Verify split hedge orders on both installed wheels and align examples with V4 | 0 | 0 | 1 | 4 |
| 6 | `da6e69c` | Bind native bracket, hedge and portfolio orders to alpha owners and reconcile per wallet | 5 | 0 | 1 | 3 |
| 6 | `dbf272e` | Record round six installed coverage, cold bracket recovery and remaining evidence limits | 0 | 0 | 0 | 2 |
| 5 | `e30156b` | Bind shared NET targets to received NAV, native fills and fees across markets | 8 | 0 | 3 | 4 |
| 5 | `5b93d48` | Record installed shared-account and execution verification across both wheels | 0 | 0 | 0 | 3 |
| 4 | `8df1123` | Plan fourth execution audit around intrabar counterexamples and installed regressions | 0 | 0 | 0 | 2 |
| 4 | `88df9a8` | Fix decimal lot, notional, margin and exact intrabar price boundaries | 13 | 10 | 2 | 4 |
| 4 | `0b04e2c` | Check BAR1M order revisions against rational first touches and reopen maintenance | 0 | 0 | 1 | 2 |
| 4 | `a58e8fa` | Reconcile maintenance on the lot grid and reject unfunded first marks | 6 | 4 | 2 | 4 |
| 4 | `e70aa2a` | Record installed round-four baseline and extend checks to alpha risk reports | 0 | 0 | 0 | 2 |
| 4 | `459574f` | Reject unlisted candles and trace held stops, gap closeouts and TWAP reserves | 1 | 0 | 4 | 5 |
| 4 | `fe68cdf` | Seal round-four installed census and document alpha risk boundaries | 0 | 0 | 0 | 2 |
| 3 | `1dfbf10` | Plan third-pass execution conformance audit | 0 | 0 | 0 | 2 |
| 3 | `c3d5e9f` | Bind candle and signal clocks across prepared and compatibility routes | 8 | 0 | 1 | 4 |
| 3 | `389ca4c` | Qualify partial OCO and shared liquidity on declared clocks | 0 | 0 | 0 | 2 |
| 3 | `5d1774b` | Normalize funding clock before exact settlement and observation lookup | 1 | 0 | 1 | 2 |
| 3 | `a3d9c80` | Bind linear package lots and option hedge prices to their exact inputs | 6 | 0 | 3 | 4 |
| 3 | `8647078` | Bind fold-local inputs and package scores to the deployment contract | 2 | 0 | 2 | 3 |
| 3 | `1813bdb` | Record third-pass installed conformance and census | 0 | 0 | 0 | 2 |
| 2 | `6dc5119` | Plan independent second-pass execution audit | 0 | 0 | 0 | 2 |
| 2 | `8a4359f` | Bind executable OHLC rows to a single UTC calendar | 5 | 0 | 1 | 3 |
| 2 | `d13057d` | Qualify second-pass matching and lifecycle boundaries | 0 | 0 | 0 | 2 |
| 2 | `7bd52cd` | Qualify signed funding and checkpoint conservation | 0 | 0 | 0 | 2 |
| 2 | `67ff8ad` | Qualify scalar and portfolio contract unit equivalence | 0 | 0 | 0 | 2 |
| 2 | `e36ea04` | Bind WFO strategy, scoring and deployment to the market clock | 2 | 0 | 1 | 3 |
| 2 | `263084e` | Verify the APF reader from source and installed wheels | 0 | 0 | 1 | 0 |
| 2 | `a91a51d` | Record second-pass execution qualification on both core artifacts | 0 | 0 | 0 | 2 |
| 1 | `3a36f1c` | Inventory public backtest routes and plan execution audit | 0 | 0 | 0 | 2 |
| 1 | `ecabcb5` | Bind sparse inputs and market rows to causal execution clocks | 8 | 0 | 1 | 3 |
| 1 | `af15330` | Honor timestamp labels stored as text on market frames | 1 | 0 | 1 | 2 |
| 1 | `1b31807` | Record stop-limit and event matching audit | 0 | 0 | 0 | 2 |
| 1 | `e558179` | Qualify signed funding and migrate margin controls to V4 | 0 | 0 | 1 | 2 |
| 1 | `e1a686e` | Trace product and shared-capital backtest coverage | 0 | 0 | 0 | 2 |
| 1 | `d1b4769` | Qualify WFO V4 retention and pin reviewed readback methods | 0 | 0 | 2 | 3 |
| 1 | `9a77eb5` | Certify the backtest audit on both installed core artifacts | 0 | 0 | 1 | 2 |

## Chỉ mục file

### Python

| Tệp | Commit theo thứ tự thời gian |
|---|---|
| [`src/quantbt/__init__.py`](../src/quantbt/__init__.py) | `3ff0d30` |
| [`src/quantbt/adapters/nautilus/backend.py`](../src/quantbt/adapters/nautilus/backend.py) | `ecabcb5`, `c3d5e9f` |
| [`src/quantbt/adapters/nautilus/instruments.py`](../src/quantbt/adapters/nautilus/instruments.py) | `8a4359f`, `c3d5e9f` |
| [`src/quantbt/alpha_portfolio/__init__.py`](../src/quantbt/alpha_portfolio/__init__.py) | `e30156b`, `da6e69c` |
| [`src/quantbt/alpha_portfolio/_owned_funding_visits.py`](../src/quantbt/alpha_portfolio/_owned_funding_visits.py) | `997d568` |
| [`src/quantbt/alpha_portfolio/_owned_readback.py`](../src/quantbt/alpha_portfolio/_owned_readback.py) | `da6e69c`, `3ff0d30`, `b652fcf`, `997d568`, `233749a` |
| [`src/quantbt/alpha_portfolio/_reduction_rights.py`](../src/quantbt/alpha_portfolio/_reduction_rights.py) | `3ff0d30`, `b652fcf`, `233749a` |
| [`src/quantbt/alpha_portfolio/nav_targets.py`](../src/quantbt/alpha_portfolio/nav_targets.py) | `e30156b` |
| [`src/quantbt/alpha_portfolio/netted_intents.py`](../src/quantbt/alpha_portfolio/netted_intents.py) | `e30156b` |
| [`src/quantbt/alpha_portfolio/netted_risk_attribution.py`](../src/quantbt/alpha_portfolio/netted_risk_attribution.py) | `e30156b`, `da6e69c`, `997d568` |
| [`src/quantbt/alpha_portfolio/owned_orders.py`](../src/quantbt/alpha_portfolio/owned_orders.py) | `da6e69c`, `3ff0d30`, `b652fcf`, `233749a` |
| [`src/quantbt/alpha_portfolio/shared_netting.py`](../src/quantbt/alpha_portfolio/shared_netting.py) | `e30156b`, `da6e69c`, `3ff0d30`, `b652fcf` |
| [`src/quantbt/backends/_financial_callback.py`](../src/quantbt/backends/_financial_callback.py) | `e30156b` |
| [`src/quantbt/backends/actual_fill_group.py`](../src/quantbt/backends/actual_fill_group.py) | `88df9a8` |
| [`src/quantbt/backends/bar1m_stream_adapter.py`](../src/quantbt/backends/bar1m_stream_adapter.py) | `b652fcf` |
| [`src/quantbt/backends/bar_outcome_binding.py`](../src/quantbt/backends/bar_outcome_binding.py) | `aeaa715`, `b477733` |
| [`src/quantbt/backends/chronological_capacity.py`](../src/quantbt/backends/chronological_capacity.py) | `88df9a8` |
| [`src/quantbt/backends/financial_order_adapter.py`](../src/quantbt/backends/financial_order_adapter.py) | `e30156b` |
| [`src/quantbt/backends/native_bar_controller_history.py`](../src/quantbt/backends/native_bar_controller_history.py) | `01aab54` |
| [`src/quantbt/backends/native_capacity_closeout.py`](../src/quantbt/backends/native_capacity_closeout.py) | `01aab54`, `e1e8631` |
| [`src/quantbt/backends/native_event.py`](../src/quantbt/backends/native_event.py) | `a3d9c80`, `88df9a8`, `01aab54`, `e1e8631`, `aeaa715`, `b477733` |
| [`src/quantbt/backends/native_event_chronological.py`](../src/quantbt/backends/native_event_chronological.py) | `88df9a8`, `a58e8fa`, `01aab54`, `e1e8631`, `aeaa715` |
| [`src/quantbt/backends/native_event_chronological_public.py`](../src/quantbt/backends/native_event_chronological_public.py) | `01aab54`, `e1e8631` |
| [`src/quantbt/backends/native_event_commit.py`](../src/quantbt/backends/native_event_commit.py) | `01aab54`, `e1e8631` |
| [`src/quantbt/backends/native_liquidation_closeout.py`](../src/quantbt/backends/native_liquidation_closeout.py) | `01aab54`, `e1e8631` |
| [`src/quantbt/backends/native_owned_execution.py`](../src/quantbt/backends/native_owned_execution.py) | `e1e8631` |
| [`src/quantbt/backends/native_vectorized.py`](../src/quantbt/backends/native_vectorized.py) | `a3d9c80` |
| [`src/quantbt/backends/owned_protection.py`](../src/quantbt/backends/owned_protection.py) | `88df9a8` |
| [`src/quantbt/backends/portfolio_target.py`](../src/quantbt/backends/portfolio_target.py) | `88df9a8`, `df5b12b` |
| [`src/quantbt/core/accounting_contracts.py`](../src/quantbt/core/accounting_contracts.py) | `01aab54`, `e1e8631` |
| [`src/quantbt/core/arbitrage.py`](../src/quantbt/core/arbitrage.py) | `ecabcb5`, `a3d9c80` |
| [`src/quantbt/core/bar_outcome_journal.py`](../src/quantbt/core/bar_outcome_journal.py) | `b477733` |
| [`src/quantbt/core/bar_outcomes.py`](../src/quantbt/core/bar_outcomes.py) | `aeaa715`, `b477733` |
| [`src/quantbt/core/basket.py`](../src/quantbt/core/basket.py) | `ecabcb5` |
| [`src/quantbt/core/entry_basis.py`](../src/quantbt/core/entry_basis.py) | `b477733` |
| [`src/quantbt/core/equity_accumulation.py`](../src/quantbt/core/equity_accumulation.py) | `e1e8631` |
| [`src/quantbt/core/event_chronology.py`](../src/quantbt/core/event_chronology.py) | `a58e8fa`, `01aab54`, `e1e8631`, `aeaa715` |
| [`src/quantbt/core/event_chronology_contract.py`](../src/quantbt/core/event_chronology_contract.py) | `8a4359f`, `c3d5e9f` |
| [`src/quantbt/core/event_outcomes.py`](../src/quantbt/core/event_outcomes.py) | `aeaa715` |
| [`src/quantbt/core/financial_hedge.py`](../src/quantbt/core/financial_hedge.py) | `3ff0d30`, `b652fcf` |
| [`src/quantbt/core/financial_transport.py`](../src/quantbt/core/financial_transport.py) | `3ff0d30`, `b652fcf` |
| [`src/quantbt/core/intrabar_kernel.py`](../src/quantbt/core/intrabar_kernel.py) | `88df9a8`, `a58e8fa`, `01aab54`, `e1e8631` |
| [`src/quantbt/core/intrabar_ordered_numba.py`](../src/quantbt/core/intrabar_ordered_numba.py) | `a58e8fa`, `fb0a59a`, `01aab54`, `e1e8631` |
| [`src/quantbt/core/intrabar_ordered_path.py`](../src/quantbt/core/intrabar_ordered_path.py) | `a58e8fa`, `fb0a59a`, `01aab54`, `e1e8631` |
| [`src/quantbt/core/intrabar_primitives.py`](../src/quantbt/core/intrabar_primitives.py) | `88df9a8`, `01aab54` |
| [`src/quantbt/core/intrabar_reference.py`](../src/quantbt/core/intrabar_reference.py) | `88df9a8`, `a58e8fa`, `01aab54`, `e1e8631` |
| [`src/quantbt/core/market_calendar_v2.py`](../src/quantbt/core/market_calendar_v2.py) | `8a4359f`, `c3d5e9f` |
| [`src/quantbt/core/market_tape.py`](../src/quantbt/core/market_tape.py) | `ecabcb5`, `af15330`, `8a4359f`, `c3d5e9f` |
| [`src/quantbt/core/ohlcv_observations.py`](../src/quantbt/core/ohlcv_observations.py) | `459574f` |
| [`src/quantbt/core/ohlcv_sequence_notice.py`](../src/quantbt/core/ohlcv_sequence_notice.py) | `e30156b`, `3ff0d30` |
| [`src/quantbt/core/order_maintenance.py`](../src/quantbt/core/order_maintenance.py) | `b652fcf` |
| [`src/quantbt/core/preprocessor.py`](../src/quantbt/core/preprocessor.py) | `ecabcb5`, `c3d5e9f`, `5d1774b` |
| [`src/quantbt/core/price_offset.py`](../src/quantbt/core/price_offset.py) | `88df9a8` |
| [`src/quantbt/core/quantity_lattice.py`](../src/quantbt/core/quantity_lattice.py) | `88df9a8`, `01aab54` |
| [`src/quantbt/core/quantity_request.py`](../src/quantbt/core/quantity_request.py) | `88df9a8` |
| [`src/quantbt/core/risk.py`](../src/quantbt/core/risk.py) | `b652fcf`, `49de2ff` |
| [`src/quantbt/core/strategy_inventory.py`](../src/quantbt/core/strategy_inventory.py) | `aeaa715`, `b477733` |
| [`src/quantbt/core/structured_orders.py`](../src/quantbt/core/structured_orders.py) | `88df9a8` |
| [`src/quantbt/endpoint.py`](../src/quantbt/endpoint.py) | `ecabcb5`, `8a4359f`, `e36ea04`, `c3d5e9f`, `a3d9c80`, `8647078`, `3ff0d30` |
| [`src/quantbt/engines.py`](../src/quantbt/engines.py) | `ecabcb5`, `3ff0d30` |
| [`src/quantbt/options/data.py`](../src/quantbt/options/data.py) | `a3d9c80` |
| [`src/quantbt/options/reporting.py`](../src/quantbt/options/reporting.py) | `a3d9c80` |
| [`src/quantbt/planning/bar1m.py`](../src/quantbt/planning/bar1m.py) | `b652fcf` |
| [`src/quantbt/planning/bar1m_cross_margin.py`](../src/quantbt/planning/bar1m_cross_margin.py) | `b652fcf` |
| [`src/quantbt/planning/models.py`](../src/quantbt/planning/models.py) | `b652fcf` |
| [`src/quantbt/reporting/nautilus_diagnostics.py`](../src/quantbt/reporting/nautilus_diagnostics.py) | `ecabcb5` |
| [`src/quantbt/walkforward.py`](../src/quantbt/walkforward.py) | `e36ea04`, `c3d5e9f`, `8647078` |

### Rust

| Tệp | Commit theo thứ tự thời gian |
|---|---|
| [`rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_execution.rs`](../rust/crates/quantbt-engine/src/account/carry/orders/modeled_path_execution.rs) | `b652fcf` |
| [`rust/crates/quantbt-engine/src/account/carry/orders/risk/live_v2.rs`](../rust/crates/quantbt-engine/src/account/carry/orders/risk/live_v2.rs) | `b652fcf` |
| [`rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance_ingress.rs`](../rust/crates/quantbt-engine/src/account/carry/orders/risk/maintenance_ingress.rs) | `3ff0d30`, `b652fcf` |
| [`rust/crates/quantbt-engine/src/account/carry/orders/risk/observations.rs`](../rust/crates/quantbt-engine/src/account/carry/orders/risk/observations.rs) | `b652fcf` |
| [`rust/crates/quantbt-engine/src/account/carry/orders/risk/price.rs`](../rust/crates/quantbt-engine/src/account/carry/orders/risk/price.rs) | `b652fcf` |
| [`rust/crates/quantbt-engine/src/account/risk/pools.rs`](../rust/crates/quantbt-engine/src/account/risk/pools.rs) | `3ff0d30` |
| [`rust/crates/quantbt-engine/src/chronology.rs`](../rust/crates/quantbt-engine/src/chronology.rs) | `a58e8fa`, `01aab54`, `e1e8631`, `aeaa715` |
| [`rust/crates/quantbt-engine/src/chronology/sum.rs`](../rust/crates/quantbt-engine/src/chronology/sum.rs) | `aeaa715` |
| [`rust/crates/quantbt-engine/src/session.rs`](../rust/crates/quantbt-engine/src/session.rs) | `88df9a8`, `01aab54`, `e1e8631`, `aeaa715` |
| [`rust/crates/quantbt-engine/src/session/checkpoint.rs`](../rust/crates/quantbt-engine/src/session/checkpoint.rs) | `e1e8631` |
| [`rust/crates/quantbt-engine/src/session/checkpoint/bar_stream.rs`](../rust/crates/quantbt-engine/src/session/checkpoint/bar_stream.rs) | `e1e8631`, `b477733` |
| [`rust/crates/quantbt-engine/src/session/checkpoint/durable.rs`](../rust/crates/quantbt-engine/src/session/checkpoint/durable.rs) | `e1e8631`, `b477733` |
| [`rust/crates/quantbt-engine/src/session/checkpoint/equity_body.rs`](../rust/crates/quantbt-engine/src/session/checkpoint/equity_body.rs) | `e1e8631`, `b477733` |
| [`rust/crates/quantbt-engine/src/session/chronology.rs`](../rust/crates/quantbt-engine/src/session/chronology.rs) | `88df9a8`, `a58e8fa`, `01aab54`, `e1e8631`, `aeaa715` |
| [`rust/crates/quantbt-engine/src/session/chronology/capacity_closeout.rs`](../rust/crates/quantbt-engine/src/session/chronology/capacity_closeout.rs) | `01aab54`, `e1e8631` |
| [`rust/crates/quantbt-engine/src/session/chronology/forced_closeout.rs`](../rust/crates/quantbt-engine/src/session/chronology/forced_closeout.rs) | `01aab54`, `e1e8631` |
| [`rust/crates/quantbt-engine/src/session/chronology/replacement.rs`](../rust/crates/quantbt-engine/src/session/chronology/replacement.rs) | `01aab54`, `aeaa715` |
| [`rust/crates/quantbt-engine/src/session/committed_fill.rs`](../rust/crates/quantbt-engine/src/session/committed_fill.rs) | `01aab54`, `e1e8631` |
| [`rust/crates/quantbt-engine/src/session/executed_outcomes.rs`](../rust/crates/quantbt-engine/src/session/executed_outcomes.rs) | `aeaa715`, `b477733` |
| [`rust/crates/quantbt-engine/src/session/owned_execution.rs`](../rust/crates/quantbt-engine/src/session/owned_execution.rs) | `88df9a8`, `aeaa715`, `b477733` |
| [`rust/crates/quantbt-engine/src/session/owned_execution/cost.rs`](../rust/crates/quantbt-engine/src/session/owned_execution/cost.rs) | `b477733` |
| [`rust/crates/quantbt-engine/src/session/owned_execution/lifecycle.rs`](../rust/crates/quantbt-engine/src/session/owned_execution/lifecycle.rs) | `88df9a8`, `df5b12b` |
| [`rust/crates/quantbt-engine/src/session/owned_execution/minimum.rs`](../rust/crates/quantbt-engine/src/session/owned_execution/minimum.rs) | `88df9a8` |
| [`rust/crates/quantbt-engine/src/session/owned_execution/price.rs`](../rust/crates/quantbt-engine/src/session/owned_execution/price.rs) | `88df9a8` |
| [`rust/crates/quantbt-engine/src/session/owned_execution/runtime.rs`](../rust/crates/quantbt-engine/src/session/owned_execution/runtime.rs) | `88df9a8`, `e1e8631` |
| [`rust/crates/quantbt-engine/src/session/owned_execution/state.rs`](../rust/crates/quantbt-engine/src/session/owned_execution/state.rs) | `88df9a8` |
| [`rust/crates/quantbt-engine/src/session/transaction.rs`](../rust/crates/quantbt-engine/src/session/transaction.rs) | `e1e8631` |
| [`rust/crates/quantbt-execution/src/intrabar.rs`](../rust/crates/quantbt-execution/src/intrabar.rs) | `88df9a8`, `a58e8fa`, `01aab54`, `e1e8631` |
| [`rust/crates/quantbt-execution/src/intrabar/multi_tp.rs`](../rust/crates/quantbt-execution/src/intrabar/multi_tp.rs) | `88df9a8` |
| [`rust/crates/quantbt-execution/src/intrabar/multi_tp_walk.rs`](../rust/crates/quantbt-execution/src/intrabar/multi_tp_walk.rs) | `a58e8fa`, `fb0a59a`, `01aab54`, `e1e8631` |
| [`rust/crates/quantbt-execution/src/intrabar/risk_order.rs`](../rust/crates/quantbt-execution/src/intrabar/risk_order.rs) | `fb0a59a` |
| [`rust/native_event/src/financial_replay.rs`](../rust/native_event/src/financial_replay.rs) | `3ff0d30`, `b652fcf` |
| [`rust/native_event/src/financial_transport.rs`](../rust/native_event/src/financial_transport.rs) | `3ff0d30`, `b652fcf` |
| [`rust/native_event/src/order_request/risk_observations.rs`](../rust/native_event/src/order_request/risk_observations.rs) | `b652fcf` |

### Kiểm thử

| Tệp | Commit theo thứ tự thời gian |
|---|---|
| [`rust/crates/quantbt-engine/src/session/checkpoint_tests.rs`](../rust/crates/quantbt-engine/src/session/checkpoint_tests.rs) | `e1e8631`, `b477733` |
| [`rust/crates/quantbt-execution/src/intrabar_ordered_risk_tests.rs`](../rust/crates/quantbt-execution/src/intrabar_ordered_risk_tests.rs) | `a58e8fa` |
| [`tests/algorithms_q12110/test_q12110_public.py`](../tests/algorithms_q12110/test_q12110_public.py) | `459574f` |
| [`tests/apf_q12113/test_archive_format_rejection.py`](../tests/apf_q12113/test_archive_format_rejection.py) | `263084e` |
| [`tests/diagnostics/test_completed_research_reporting.py`](../tests/diagnostics/test_completed_research_reporting.py) | `d1b4769` |
| [`tests/liquidity_q12109/test_fok_residual_book.py`](../tests/liquidity_q12109/test_fok_residual_book.py) | `49de2ff` |
| [`tests/liquidity_q12109/test_seeded_depth_replay.py`](../tests/liquidity_q12109/test_seeded_depth_replay.py) | `011c8b4` |
| [`tests/meta_selection/test_execution_trial_output.py`](../tests/meta_selection/test_execution_trial_output.py) | `d1b4769` |
| [`tests/native_event/test_reduce_only_margin_release.py`](../tests/native_event/test_reduce_only_margin_release.py) | `e558179` |
| [`tests/options/test_phase1_data.py`](../tests/options/test_phase1_data.py) | `a3d9c80` |
| [`tests/options/test_strategy_adapter_contract.py`](../tests/options/test_strategy_adapter_contract.py) | `a3d9c80` |
| [`tests/q12116/test_bar1m_joint_margin.py`](../tests/q12116/test_bar1m_joint_margin.py) | `b652fcf` |
| [`tests/q12116/test_bar1m_rational_frontier.py`](../tests/q12116/test_bar1m_rational_frontier.py) | `0b04e2c` |
| [`tests/q12116/test_bb_native_causal_session.py`](../tests/q12116/test_bb_native_causal_session.py) | `459574f` |
| [`tests/q12116/test_causal_sparse_alignment.py`](../tests/q12116/test_causal_sparse_alignment.py) | `ecabcb5` |
| [`tests/q12116/test_chronological_decimal_matching.py`](../tests/q12116/test_chronological_decimal_matching.py) | `88df9a8`, `a58e8fa` |
| [`tests/q12116/test_closed_book_invariance.py`](../tests/q12116/test_closed_book_invariance.py) | `b477733` |
| [`tests/q12116/test_closure_history.py`](../tests/q12116/test_closure_history.py) | `b477733` |
| [`tests/q12116/test_conditional_exact_touch.py`](../tests/q12116/test_conditional_exact_touch.py) | `88df9a8` |
| [`tests/q12116/test_economic_mutants.py`](../tests/q12116/test_economic_mutants.py) | `b652fcf` |
| [`tests/q12116/test_endpoint_roundtrip_equivalence.py`](../tests/q12116/test_endpoint_roundtrip_equivalence.py) | `df5b12b` |
| [`tests/q12116/test_endpoint_target_equivalence.py`](../tests/q12116/test_endpoint_target_equivalence.py) | `df5b12b` |
| [`tests/q12116/test_entry_cost_restore.py`](../tests/q12116/test_entry_cost_restore.py) | `b477733` |
| [`tests/q12116/test_event_economic_frontiers.py`](../tests/q12116/test_event_economic_frontiers.py) | `01aab54` |
| [`tests/q12116/test_intrabar_economic_frontiers.py`](../tests/q12116/test_intrabar_economic_frontiers.py) | `01aab54` |
| [`tests/q12116/test_intrabar_held_risk.py`](../tests/q12116/test_intrabar_held_risk.py) | `459574f` |
| [`tests/q12116/test_joint_stress_frontiers.py`](../tests/q12116/test_joint_stress_frontiers.py) | `49de2ff` |
| [`tests/q12116/test_limit_bracket_tick_walk.py`](../tests/q12116/test_limit_bracket_tick_walk.py) | `e30156b` |
| [`tests/q12116/test_long_ledger_decimal.py`](../tests/q12116/test_long_ledger_decimal.py) | `e1e8631` |
| [`tests/q12116/test_netting_decision_boundary.py`](../tests/q12116/test_netting_decision_boundary.py) | `e30156b` |
| [`tests/q12116/test_order_funding_collisions.py`](../tests/q12116/test_order_funding_collisions.py) | `233749a` |
| [`tests/q12116/test_owned_bar_funding.py`](../tests/q12116/test_owned_bar_funding.py) | `997d568` |
| [`tests/q12116/test_owner_receipt_rights.py`](../tests/q12116/test_owner_receipt_rights.py) | `b652fcf` |
| [`tests/q12116/test_path_and_receipt_oracles.py`](../tests/q12116/test_path_and_receipt_oracles.py) | `b652fcf` |
| [`tests/q12116/test_received_rights_composition.py`](../tests/q12116/test_received_rights_composition.py) | `233749a` |
| [`tests/q12116/test_reserve_economic_frontiers.py`](../tests/q12116/test_reserve_economic_frontiers.py) | `01aab54` |
| [`tests/q12116/test_residual_stream_restore.py`](../tests/q12116/test_residual_stream_restore.py) | `e1e8631` |
| [`tests/q12116/test_resolution_bar1m.py`](../tests/q12116/test_resolution_bar1m.py) | `fb0a59a` |
| [`tests/q12116/test_resolution_chronology.py`](../tests/q12116/test_resolution_chronology.py) | `fb0a59a` |
| [`tests/q12116/test_retired_execution_profiles.py`](../tests/q12116/test_retired_execution_profiles.py) | `3ff0d30` |
| [`tests/q12116/test_same_tick_feedback.py`](../tests/q12116/test_same_tick_feedback.py) | `aeaa715` |
| [`tests/q12116/test_same_tick_wallets.py`](../tests/q12116/test_same_tick_wallets.py) | `aeaa715` |
| [`tests/q12116/test_seeded_bar1m_funding_arrival.py`](../tests/q12116/test_seeded_bar1m_funding_arrival.py) | `011c8b4` |
| [`tests/q12116/test_seeded_bracket_walks.py`](../tests/q12116/test_seeded_bracket_walks.py) | `011c8b4` |
| [`tests/q12116/test_seeded_owner_priority.py`](../tests/q12116/test_seeded_owner_priority.py) | `011c8b4` |
| [`tests/q12116/test_seeded_pool_race.py`](../tests/q12116/test_seeded_pool_race.py) | `011c8b4` |
| [`tests/q12116/test_seeded_trailing_retry.py`](../tests/q12116/test_seeded_trailing_retry.py) | `011c8b4` |
| [`tests/q12116/test_shared_capital_pressure.py`](../tests/q12116/test_shared_capital_pressure.py) | `5b90138`, `aeaa715` |
| [`tests/q12116/test_shared_ioc_capacity_clock.py`](../tests/q12116/test_shared_ioc_capacity_clock.py) | `5b90138` |
| [`tests/q12116/test_shared_joint_split.py`](../tests/q12116/test_shared_joint_split.py) | `4ee9527` |
| [`tests/q12116/test_shared_netting.py`](../tests/q12116/test_shared_netting.py) | `e30156b` |
| [`tests/q12116/test_shared_owned_orders.py`](../tests/q12116/test_shared_owned_orders.py) | `da6e69c` |
| [`tests/q12116/test_shared_reduction_authority.py`](../tests/q12116/test_shared_reduction_authority.py) | `3ff0d30` |
| [`tests/q12116/test_simultaneous_account.py`](../tests/q12116/test_simultaneous_account.py) | `aeaa715` |
| [`tests/q12116/test_simultaneous_funding_report.py`](../tests/q12116/test_simultaneous_funding_report.py) | `aeaa715` |
| [`tests/test_causal_candle_source_contract.py`](../tests/test_causal_candle_source_contract.py) | `af15330`, `8a4359f`, `459574f` |
| [`tests/test_market_time_ingress.py`](../tests/test_market_time_ingress.py) | `c3d5e9f` |
| [`tests/test_phase58_market_calendar_instrument_v2.py`](../tests/test_phase58_market_calendar_instrument_v2.py) | `e36ea04` |
| [`tests/test_phase64_wfo_correctness.py`](../tests/test_phase64_wfo_correctness.py) | `8647078` |
| [`tests/test_phase76_reactive_wfo.py`](../tests/test_phase76_reactive_wfo.py) | `9a77eb5` |
| [`tests/test_phase77_2_pct_equity_native.py`](../tests/test_phase77_2_pct_equity_native.py) | `3ff0d30` |
| [`tests/test_phase8_arbitrage_phase_h.py`](../tests/test_phase8_arbitrage_phase_h.py) | `a3d9c80` |
| [`tests/test_q12105_funding_clock.py`](../tests/test_q12105_funding_clock.py) | `5d1774b` |
| [`tests/test_walkforward_phase1.py`](../tests/test_walkforward_phase1.py) | `8647078` |

### Tài liệu

| Tệp | Commit theo thứ tự thời gian |
|---|---|
| [`AGENTS.md`](../AGENTS.md) | `3ff0d30` |
| [`CHANGELOG.md`](../CHANGELOG.md) | `5b93d48` |
| [`README.md`](../README.md) | `3ff0d30`, `4ee9527` |
| [`docs/alpha_portfolio.md`](../docs/alpha_portfolio.md) | `e30156b`, `da6e69c`, `3ff0d30`, `b652fcf`, `997d568`, `233749a`, `011c8b4`, `5b90138` |
| [`docs/conditional_execution.md`](../docs/conditional_execution.md) | `459574f`, `3ff0d30`, `df5b12b` |
| [`docs/endpoint.md`](../docs/endpoint.md) | `ecabcb5`, `8a4359f`, `e36ea04`, `c3d5e9f`, `a3d9c80`, `8647078`, `3ff0d30`, `4ee9527` |
| [`docs/execution_contracts.md`](../docs/execution_contracts.md) | `3ff0d30` |
| [`docs/execution_validation.md`](../docs/execution_validation.md) | `e30156b`, `3ff0d30` |
| [`docs/fast_intrabar.md`](../docs/fast_intrabar.md) | `88df9a8`, `a58e8fa`, `459574f`, `fb0a59a`, `01aab54`, `e1e8631` |
| [`docs/meta_selection/EXECUTION_WFO.md`](../docs/meta_selection/EXECUTION_WFO.md) | `d1b4769` |
| [`docs/native/capabilities.md`](../docs/native/capabilities.md) | `3ff0d30`, `b652fcf` |
| [`docs/ohlcv_execution.md`](../docs/ohlcv_execution.md) | `c3d5e9f`, `88df9a8`, `a58e8fa`, `459574f`, `3ff0d30`, `b652fcf`, `49de2ff`, `fb0a59a`, `01aab54`, `e1e8631`, `aeaa715`, `b477733` |
| [`docs/options_p0_containment.md`](../docs/options_p0_containment.md) | `a3d9c80` |
| [`docs/portfolio_execution_upgrade.md`](../docs/portfolio_execution_upgrade.md) | `3ff0d30` |
| [`upgrade/QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md`](../upgrade/QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md) | `3a36f1c`, `ecabcb5`, `af15330`, `1b31807`, `e558179`, `e1a686e`, `d1b4769`, `9a77eb5`, `6dc5119`, `8a4359f`, `d13057d`, `7bd52cd`, `67ff8ad`, `e36ea04`, `a91a51d`, `1dfbf10`, `c3d5e9f`, `389ca4c`, `5d1774b`, `a3d9c80`, `8647078`, `1813bdb`, `8df1123`, `88df9a8`, `0b04e2c`, `a58e8fa`, `e70aa2a`, `459574f`, `fe68cdf`, `e30156b`, `5b93d48`, `da6e69c`, `dbf272e`, `3ff0d30`, `4ee9527`, `b652fcf`, `3b25951`, `997d568`, `233749a`, `49de2ff`, `a57d267`, `011c8b4`, `55aa36f`, `df5b12b`, `912a8aa`, `5b90138`, `34a6322`, `fb0a59a`, `2a4faba`, `01aab54`, `25ad128`, `e1e8631`, `83f6d02`, `aeaa715`, `7b04e8f`, `b477733`, `b471014` |
| [`upgrade/implement.md`](../upgrade/implement.md) | `3a36f1c`, `ecabcb5`, `af15330`, `1b31807`, `e558179`, `e1a686e`, `d1b4769`, `9a77eb5`, `6dc5119`, `8a4359f`, `d13057d`, `7bd52cd`, `67ff8ad`, `e36ea04`, `a91a51d`, `1dfbf10`, `c3d5e9f`, `389ca4c`, `5d1774b`, `a3d9c80`, `8647078`, `1813bdb`, `8df1123`, `88df9a8`, `0b04e2c`, `a58e8fa`, `e70aa2a`, `459574f`, `fe68cdf`, `e30156b`, `5b93d48`, `da6e69c`, `dbf272e`, `3ff0d30`, `4ee9527`, `b652fcf`, `3b25951`, `997d568`, `233749a`, `49de2ff`, `a57d267`, `011c8b4`, `55aa36f`, `df5b12b`, `912a8aa`, `5b90138`, `34a6322`, `fb0a59a`, `2a4faba`, `01aab54`, `25ad128`, `e1e8631`, `83f6d02`, `aeaa715`, `7b04e8f`, `b477733`, `b471014` |
