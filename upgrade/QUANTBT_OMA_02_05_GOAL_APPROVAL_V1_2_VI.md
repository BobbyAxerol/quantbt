# Gói phê duyệt goal OMA-02 đến OMA-05

| Mục | Đề nghị |
| --- | --- |
| Goal | `oma-02-05-foundation` |
| Trạng thái | `PROPOSED`. Bốn phase đang `PLANNED / NOT_STARTED`. |
| Worktree | `upgrade/local/oma-v1.2` trên `feat/oma-institutional-simulation-v1.2` |
| Trình tự | Nghiệm thu nền `/112`, OMA-02 policy, OMA-03 ledger và sizing, OMA-04 admission, OMA-05 portfolio risk |
| Kết quả goal | Bốn exit theo phạm vi được duyệt, kiểm chứng chung trên đúng cặp core/native cuối, commit theo từng phase, báo cáo và biên nhận cleanup. Mỗi tuyên bố cần nguồn ngoài giữ trạng thái và owner riêng. |

Các mục OMA-02 đến OMA-05 trong unified `implement.md` giữ goal, phụ thuộc, work package, exit và quy tắc rollback. Bản này ghi đề nghị phê duyệt chung, phạm vi fixture, các kiểm tra cần tái chạy và điều kiện đi tiếp theo từng phase. Guide `QBT-OMA-UPGRADE-V1.2` là nguồn requirements. SHA-256 của guide tại lúc lập gói là `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`. [Unified plan](implement.md#oma-02-05-goal) · [Guide chi tiết](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md) · [Catalogue nghiệm thu](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma17) · [W7 và stable SDK](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#163-v12--w7-final-interaction--stable-sdk-amendments-12-tracks-84-logical-wps)

## Phạm vi đề nghị phê duyệt một lần

- Phê duyệt đồng bộ SHA `/112` vào worktree OMA, kiểm chứng nền, triển khai và nghiệm thu trọn bốn phase theo thứ tự. Gồm source binding, fixture tổng hợp, thay đổi code và schema/capability cần thiết trên các route được ghim, test, build offline khi cần, báo cáo, cleanup và commit local. Khi gate đã đạt, tự chuyển sang phase tiếp theo trong gói sau khi báo cáo.
- Mỗi gap thuộc scope được truy đến owner và route, sửa nguyên nhân, tái chạy phép thử hỏng và các test hợp đồng chịu ảnh hưởng. Dùng cùng ngân sách và đầu vào đã duyệt, kể cả khi cần bổ sung fixture âm hoặc tái build. Khi gap làm hỏng gate bắt buộc, giữ phase mở, dừng các phần phụ thuộc và tiếp tục các phần có thể kiểm chứng độc lập.
- Fixture được phép dùng gồm dữ liệu tổng hợp nhỏ do repo định nghĩa và fixture, checkpoint, wheel, cache offline đã niêm phong trong scope `/111`–`/112`. Ghim nội dung, SHA, quyền và vai trò trước khi chạy. Dùng package version, public entry point, default, mode và leverage hiện có. Thay đổi tại hợp đồng dùng chung chỉ đi qua owner hiện có trên nhánh OMA, có review tác động; production Q121 và RI giữ cây làm việc riêng.
- Cần quyết định riêng khi công việc đòi nguồn dữ liệu mới, quyền dùng chứng cứ ngoài, network hoặc credentials, tài khoản thật, vay hay giao dịch live, package version mới, model/backend/ledger thứ hai, đổi mặc định, mở rộng tuple hoặc base, tăng ngân sách, replay/optimizer lớn, CI, push, merge nhánh tích hợp hay publish. Phê duyệt tích hợp local chính xác `/112` vào OMA nằm trong gói này.
- `BLOCKED_PROFILE/DATA` của chứng cứ venue chính xác, D0 của OMA-08 và differential NautilusTrader của OMA-12 giữ owner và trạng thái gốc. Fixture synthetic có thể hoàn tất gate cho profile tổng hợp đã khai báo. Nếu route, test âm hay bằng chứng bắt buộc trong phạm vi tổng hợp còn thiếu thì đó là gap phải xử lý. [Điều kiện bàn giao OMA-01](../docs/upgrades/oma/oma-01-report.md#oma-01-action-e-scope-decisions)

## Nền, owner và kiểm tra trước khi triển khai

| Đối tượng | Pin hoặc kiểm tra |
| --- | --- |
| OMA trước đồng bộ | Closeout OMA-01 `fb61e6a6711ec2500ba8468267ee4d1ede898aff`, runtime `/111` tại Q121 `2627438ead2dd4daf1f91e1528f0783f0bc944e0`. Lưu commit của gói và xác minh toàn bộ diff OMA trước khi tích hợp. |
| Q121 `/112` | `320cc4a80213502a13287531f893ad76754d2fe2`. Receipt `docs/upgrades/q121-16/recorded_spot_reduction_group_result.json` tại SHA này có SHA-256 `0f4d21a15dfd5f43fe0116645426763b635bbb1b231650ee96f43b2cea0244d3` cung cấp đường dẫn artifact, roster, ABI và checkpoint. |
| Core `/112` | SHA-256 sdist `fc034a0cbaccf1a52a15807f3ea6c921a30764a2fde3521f24bdb35543b23b0a`. Hai vai trò direct wheel và sdist-built wheel đều `d5dcbe6ae211e8951a6af7dafd05c38dd604ebb692dc6c48aabf636ec6cd127c`, giữ receipt theo từng vai trò. |
| Native `/112` | Wheel SHA-256 `afb5564f019a0cf250d7dd4d98983827c9c9fbee2dd41ce689162f372ce01cc8`. ELF SHA-256 `d0752972c0d2d33e2cc466525fdfb3f99a5c385b20a988de74bad1d464c63101`. Capability mới `order_recorded_working_spot_reduction_group_v1`, ABI/API giữ nguyên theo producer receipt. |
| RI ingress `/112` | Receipt cài đặt `c77870b31e80c4d71f38b44b587ed07198502e80` khóa ứng viên RI `0f603ea9e65e4236094b75431b2ea58b48247f7d`, 158 case mỗi vai trò ingress. Receipt `docs/upgrades/ri/ri-full-closure-p12-installed-working-spot-reduction-112.json` có SHA-256 `c5ac78bed59cb3bd8316372b81c5ba1ffb79876d8cf08d378447ecb87e2dca7c`. |
| RI quan sát mới nhất khi lập gói | HEAD `88ff8d31eef9833dc7ce23efdfeafa0476adc5b3`, ứng viên reader/booking `1f68ae781f28f6994c90fbe27237e9dc87a28b98`, 171 case source và mỗi core role, 0 case native/financial. Receipt `docs/upgrades/ri/ri-full-closure-p12-booking-continuity-112.json` có SHA-256 `8be2a45e78f91568a51b87d24f6414ca722bf2c2e5ae5ea1287e858c457081c5`. Kiểm lại reader schema, fact/projection, clock, Parquet và dossier khi kết quả OMA đổi hợp đồng. |

Đối chiếu đã làm trên các SHA trên. Q121–OMA có chung `upgrade/implement.md`, ghép thử ba chiều sạch. Giao về semantics gồm policy identity, tài nguyên theo currency, reserve và release của phần lượng còn làm việc, revision, fill/order result và checkpoint. Q121 sở hữu producer, native và ABI. OMA sở hữu applicability, fixtures và exit theo profile. RI sở hữu ingest, projection và format/report downstream. Khi đối chiếu RI–OMA, plan và `.gitattributes` có xung đột phạm vi tài liệu/cấu hình; ledger cùng thay đổi và ghép thử sạch. Nghiệm thu goal này dùng RI làm đối chứng consumer. Trước mỗi phase và commit, xem lại head và vùng dirty của hai nhánh, gồm công việc reserve `/113` nếu còn đang hình thành, rồi ghi owner, thứ tự và test theo file, symbol và hợp đồng. Bằng chứng của SHA khác chỉ vào receipt sau khi được tái xác nhận. [Q121 unified plan](implement.md#q121-upgrade-scope) · [Q121 V1.4 guide](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) · [OMA source binding](../docs/upgrades/oma/oma-01-report.md) · [ExecutionPlan ownership](../docs/architecture/execution-plan.md)

**Exit của bước nền.** Trên qualified source và từng installed core role dùng native `/112`, chạy 58 node ID OMA-01 đã ghim cộng 11 case của `tests/q12116/test_recorded_spot_reduction_group.py`. Ghi import origin, ABI, capability và numeric, journal, reserve conservation. Kiểm native cũ `/111` từ chối typed descriptor và append group trước khi phát sinh hiệu ứng. Cold restore `owned-19` và `owned-20` cho receive clock `[29, 34]` với 2 fill kế thừa và 1 fill suffix; `predecessor-group` cho `[29]`, 2 fill kế thừa và 0 fill suffix. Ghim cả digest raw và nén từ receipt producer. Ghi các oracle public và kiểm tra origin, checkpoint, cleanup. Báo cáo source SHA tích hợp và delta source/package. [Roster và scope `/111`](../docs/upgrades/oma/oma-01-111-closeout.json) · [Runtime `/111`](../docs/upgrades/oma/oma-01-111-closeout-runtime.json)

<a id="goi-oma-02"></a>
## OMA-02 — Venue rules và historical policy

**Goal và entry.** Resolve policy có version qua `VenueExecutionProfileV1`, `VenueExecutionContextV1`, `VenueAttachedBindingV1` và route public gắn venue. Kiểm điều kiện Q121-02 và Q121-06 hiện có trên tuple định chạy. SDK/ExecutionPlan dùng cùng identity với adapter và rules producer. Gói nhận cash spot tổng hợp và ordinary linear theo profile mô phỏng OKX SWAP hoặc Binance USD-M trên tuple mà route công bố. Các lane `historical_as_of`, `current_policy_counterfactual`, `generic_research`, `legacy_reproduction` có điều kiện vào riêng. Chứng cứ policy quan sát chính xác cần hồ sơ account-effective từ owner. [Plan OMA-02](implement.md#oma-02) · [Guide §3](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma03) · [Guide §4](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma04) · [W1–W5](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma-02--venue-rules-profile-registry-and-historical-lifecycle)

| WP | Việc cần làm và bằng chứng exit |
| --- | --- |
| OMA-02/W1 | Khóa venue, service, vùng/môi trường, product/instrument, account/position mode, quyền custody/margin/STP. Hai account cùng ticker khác rule hoặc eligibility có quyết định khác theo fixture. |
| OMA-02/W2 | Khóa digest/version, tick/lot/fee, lịch công bố, thời điểm biết và thực tế hiệu lực. Replay hai phía của transition cho cùng instrument identity. |
| OMA-02/W3 | Kiểm pre/post/unknown và nguồn xung đột. Future edit giữ nguyên prefix. Revisions giữ nguyên committed facts. |
| OMA-02/W4 | Lập bảng raw field → nghĩa → unit → public field. Test raw quantity, charge, `null`/`0`, account scopes, service identity của Binance. |
| OMA-02/W5 | Probe tuple hoặc lane không được hỗ trợ, input bị thiếu hay xung đột tại preflight. Ghi typed error, lý do, trường cần và trạng thái trước/sau. |
| OMA-02/W6 | Khóa role, calendar, availability và quyền dùng mark/index/last/FX theo route. Kiểm missing mark, không hợp lệ theo múi giờ và prefix khi sửa future data. |
| OMA-02/W7 | Policy chuyển tại actual effective clock. Kiểm trước/sau trên hai account, giữ account không chịu tác động ổn định, option-side là control eligibility trên tuple khai báo. |

**Tests, output và exit.** `POL-01…08`, `DAT-01…08` và `COR-01…04` theo applicability, cùng Q121 CAU, identity, effective rules và adapter. Roster tối thiểu gồm `tests/q12116/test_venue_attached_binding.py`, `tests/q12116/test_venue_attached_route.py`, `tests/orders_q12108/test_public_effective_rules.py`, `tests/contracts/test_q121_identity_profiles.py` và `tests/contracts/test_q121_data.py`. Chốt profile/transition manifest, raw units, capability rows, timeline effective/known, migration và literal traces từ route công khai. Exit khi mọi tuple được nhận trả đúng revision và provenance trên các route được khai báo, replay prefix và typed refusal đạt. OMA giữ policy oracle, Q121 giữ source effective-rule. Exact OKX/Binance `BLOCKED_PROFILE/DATA` nếu thiếu dated credential-free snapshot và activation theo account. Kết quả synthetic cần lưu rõ identity mô phỏng. [W6](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#162-bar1m-và-audit-corrections--w6-gắn-vào-12-tracks-hiện-hữu)

<a id="goi-oma-03"></a>
## OMA-03 — Resource ledger, balance scopes và sizing

**Goal và entry.** Dùng ledger đã commit làm nguồn chung cho quyết định tài nguyên và actual economics. Kiểm shared ledger Q121-04/05 trên scope đã đóng, gồm kiểm tra mixed carry riêng nếu route chọn thực sự cần. Đi qua `FinancialReplayRequest`, `CarrySessionV1`, FillReplay, `FinancialAccountV1` và `reduce_unit_path`/`reduce_ledger`. OMA chịu profile mapping và oracle. Q121 chịu posting, arithmetic, sizing và valuation. [Plan OMA-03](implement.md#oma-03) · [Guide §5](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma05) · [Guide §14](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma14) · [W1–W5](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma-03--resource-ledger-balance-scopes-and-sizing)

| WP | Việc cần làm và bằng chứng exit |
| --- | --- |
| OMA-03/W1 | Bind ID theo account, currency, scope, order và posting. Đối soát opening, fill, fee và closing tới journal đã commit. |
| OMA-03/W2 | Tách cash, inventory, reserved, debt và claims. Cash spot và ordinary linear bounded có control cross/isolated và chống dùng collateral hai lần. |
| OMA-03/W3 | Tách potential borrow, principal, accrual, estimated và actual fees. Reserve/principal tự thân trung hòa NAV. Accrual post đúng một lần; cancel hữu hiệu mới release khoản tương ứng. |
| OMA-03/W4 | Sizing explicit equity fraction `20,000 × 0.5 = 10,000` trước lot rounding; leverage vào admission. Kiểm native count/lot, sizing cadence và legacy parity. |
| OMA-03/W5 | Dùng literal before/after cho fee, FX/currency, reserve/release và restore. Sổ và result projection bám cùng snapshot, không đưa pending vào actual. |
| OMA-03/W6 | Nghiệm thu riêng `VALUATION_ONLY` trên fixed facts và marks/FX/flow basis tổng hợp có quyền. Giữ nguyên fill, phí và dòng tiền hợp đồng, kiểm MDD nested-grid cùng atomic-posting points và sizing cadence. |
| OMA-03/W7 | Tách `E_econ`, `E_collateral`, `E_admit`, `E_liq`, `withdrawable[currency,scope]`; chỉ công bố view đã có semantics, hỗ trợ negative/unknown và charge/release nguyên tử. |

**Tests, output và exit.** `RES-01…08`, `R1M-01/03/05`, `COR-02/03/14/15`, `SDK-03/10/11` và `CLK-01` tại các route chịu ảnh hưởng. Roster tối thiểu gồm `tests/test_phase59_linear_accounting_fill_replay.py`, `tests/metrics/test_acc01_ledger_overflow.py`, `tests/q12116/test_ledger_signed_pnl_native.py`, `tests/q12116/test_financial_funded_order_history.py`, `tests/q12116/test_financial_outcome_scope_boundary.py` và `/112` reserve group khi chạm ledger liên quan. Exit cần conservation theo currency/scope, actual postings, sizing/legacy parity, typed scope và provenance. Lưu tài nguyên theo clock/snapshot, flow basis và độ phủ valuation. Tiếp tục giữ gap cho exact potential credit, withdrawable và scope thiếu chứng cứ; W6 giới hạn ở fixed facts. [Guide §12](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma12) · [W6](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#162-bar1m-và-audit-corrections--w6-gắn-vào-12-tracks-hiện-hữu)

<a id="goi-oma-04"></a>
## OMA-04 — Ordinary margin và admission nguyên tử

**Goal và entry.** Kiểm feasibility trước khi order vào executable book và reserve theo actual event. Cần exit OMA-02/03 thích hợp và Q121-07/08 public/static/callback gates trên route được chọn. Bind `order_command_arrival`, `CrossMarginRiskProfileV1`, `OrderRiskObservationPlanV2`, `prepare_order_financial`/commit và `/112` `order_required_resources_after_group`. Bounded route gồm spot inventory và ordinary linear gross/cross/isolated theo capability, net/hedge chỉ khi có params và proof tương ứng. OMA giữ tham số policy và literal tape, Q121 giữ admission, reserve, order state và FIFO/physical matcher. [Plan OMA-04](implement.md#oma-04) · [Guide §6](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma06) · [Guide §8](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma08) · [W1–W5](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma-04--ordinary-margin-tiers-order-loss-and-atomic-admission)

| WP | Việc cần làm và bằng chứng exit |
| --- | --- |
| OMA-04/W1 | Bind margin mode, side, collateral scope và price basis; chứng minh position và working quantity trong cùng đơn vị. |
| OMA-04/W2 | Oracle independent cho tier, leverage, phí và order loss. Fixture `E=20,000`, hai leg `25,000` ở `5×` cho IM `10,000`, partial theo tape vẫn `10,000`, cancel hữu hiệu còn `7,000`; kiểm estimated order loss `250` trong fixture riêng với BUY `12.5`, limit `2,000`, mark `1,980` và phí actual khi fill. |
| OMA-04/W3 | Nối preview vào revisioned commit; check stale recompute/refusal, funded và insufficient GTC, không double spend và không post khi reject. |
| OMA-04/W4 | MAR-08 chạy cả thứ tự sell 5/8, tính reducing/opening theo position vật lý trước từng fill. Reduce-only giữ giới hạn sao cho không đảo chiều. |
| OMA-04/W5 | Kiểm replace/cancel/partial, leaves, actual fee, pending và effective release; kiểm boundary maintenance/recovery theo scope hiện có. |
| OMA-04/W6 | Tách trigger, admission, match, posting và receive. Kiểm minute risk checkpoint đủ quyền và action-aware trước eligible action, kể cả khi periodic sampling thưa hơn. |
| OMA-04/W7 | Kiểm price/tier/mode policy update và valid partial recovery có residual deficit, nhận đúng side/fee/cost ở clock đã công bố. |

**Tests, output và exit.** `MAR-01…08`, `INT-01/07/09`, `EX1-04`, `COR-01/03/04/13`, tương tác `SDK-03/11` và `LIQ-01` trong boundary ordinary. Roster gồm `tests/q12116/test_live_order_risk_v2.py`, `tests/q12116/test_recorded_gross_margin_native.py`, `tests/q12116/test_cross_margin_risk.py`, `tests/q12116/test_maintenance_ioc_contract.py`, `tests/q12116/test_native_maintenance_price_grid.py`, `tests/native_event/test_reduce_only_margin_release.py` và `tests/q12116/test_recorded_spot_reduction_group.py`. Lưu scope matrix, transition, reserve/cost/actual tape, action clocks, compatibility. Exit cần coherent accept/reject, chronological conservation, partial recovery và typed unsupported guards. Exact venue tier, native hedge và liquidation rộng hơn giữ gap theo tuple. [Guide §12](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma12) · [W6](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#162-bar1m-và-audit-corrections--w6-gắn-vào-12-tracks-hiện-hữu)

<a id="goi-oma-05"></a>
## OMA-05 — Portfolio margin và reachable risk

**Goal và entry.** Nối risk policy vào `RiskRequest`, `RiskFrame`, `assess_risk_v1`, repricer/payoff, ledger và public result hiện có. Cần exit local OMA-02/03/04, và xác minh payoff/risk prerequisites Q121-06/07/12 cho sản phẩm được chọn. Chạy generic gross và scenario khai báo trên fixture. Exact OKX PM giữ capability/authority riêng, gồm risk unit, MR, input và clock theo account. RI kiểm receipt theo identity và scope khi đọc actual hoặc risk projection. [Plan OMA-05](implement.md#oma-05) · [Guide §7](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma07) · [Guide §15](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma15) · [W1–W5](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma-05--portfolio-margin-risk-unit-policies-and-pending-risk)

| WP | Việc cần làm và bằng chứng exit |
| --- | --- |
| OMA-05/W1 | Bind risk-unit membership, eligible spot-in-use, quyền sở hữu và collateral. Reconcile actual và debt; test không đếm trùng spot hay offsets. |
| OMA-05/W2 | Kiểm repricing chung linear/option theo đúng payoff. Scenario nhỏ có terminal literal `D=200`, borrowing MM `30`, borrowing IM `60`, MM `230`, IM `320` với hệ số `1.3`. |
| OMA-05/W3 | Tách actual, venue-order-inclusive, target-projected và reachable. Trace pending order, debt charge, numerator/threshold; `E_liq 400 – requirement 500 = -100` là headroom. |
| OMA-05/W4 | Enumerate reachable trên tập nhỏ hữu hạn; công bố exact, bound hoặc unknown theo chứng cứ. Invalidate cache theo mutation state/policy/marks/FX và quyền. |
| OMA-05/W5 | Bảng reference có nguồn, identity, as-of và quyền. Exact MR1–MR9 cần authority cho công thức, scope, activation, coherent marks và account snapshot; giữ typed guard khi thiếu. |
| OMA-05/W6 | Kiểm coherent 1m joint marks/FX, missing/stale coverage và cutoff. Giữ riêng risk projection và valuation của actual facts. |
| OMA-05/W7 | Chứng minh option-side và mode selectors theo eligibility. Fixture long option cash `898`, option `100`, NAV `998`; zero IM/MM của eligible non-PM long chỉ áp dụng khi điều kiện của policy được chứng minh. |

**Tests, output và exit.** `PMR-01…08`, `INT-05`, `DAT-04/08`, `R1M-04/06`, `COR-02/04/07/13`, tương tác `SDK-10` và payoff/options/FX/joint-risk chịu ảnh hưởng. Roster gồm `tests/packages_q12111/test_joint_risk_atomic.py`, `tests/q12116/test_literal_options_lifecycle.py`, `tests/options/test_strategy_payoffs.py` và `tests/families_q12112/test_receipt_options.py`. Exit trên public route có bảng eligibility và MR/risk components theo scope, oracle độc lập cho payoff, headroom và reached bounds, stale/unknown typed proof và actual journal không đổi khi chỉ đánh giá projected risk. Giữ exact venue PM `BLOCKED_PROFILE/DATA` khi thiếu scope/source. Feed-forward fixture này chỉ chứng minh các checkpoint xác định, full BAR1M và các phase OMA-06 trở đi giữ gate riêng. [Guide §12](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma12) · [W6](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#162-bar1m-và-audit-corrections--w6-gắn-vào-12-tracks-hiện-hữu)

## Ngân sách, kiểm chứng và thu hồi tài nguyên

| Chặng | Trần thời gian | Biên nhận và sản phẩm giữ lại tối đa |
| --- | ---: | ---: |
| Ghim và nghiệm thu nền | 45 phút | 24 MiB |
| OMA-02 | 3 giờ | 48 MiB |
| OMA-03 | 4 giờ | 96 MiB |
| OMA-04 | 5 giờ | 128 MiB |
| OMA-05 | 6 giờ | 144 MiB |
| Kiểm tra tích hợp cuối và bàn giao | 75 phút | 24 MiB |

Tổng execution budget đề xuất 20 giờ, một worker tuần tự, 2 GiB RSS cho test và 4 GiB tổng RSS cho build offline. Tối đa 5 GiB scratch đang dùng và 512 MiB dung lượng tăng thêm giữ lại. Khi nhận lane có build, bảo đảm dung lượng cho scratch, sản phẩm giữ lại và 5 GiB dự phòng, cùng số inode dự báo. Lane nhẹ ghi mức thấp hơn theo inventory thực tế. Theo dõi thời gian, RSS, bytes/inodes, build target, số fixture/events/scenarios, các output được giữ và chi phí đường default chịu ảnh hưởng. Nếu toolchain/cached deps hiện có không cho tái dựng trong budget, giữ bằng chứng hiện có, báo gate chịu ảnh hưởng và tiếp tục phần độc lập.

Trước build/test, journal ghi từng attempt trong `upgrade/local/oma-02-05-goal/<phase>/attempt-N/`, vai trò cài đặt, `scratch/site`, `scratch/tmp`, `scratch/pytest`, `scratch/cache` và build target riêng khi cần, cùng retention inventory. Ghim CWD, PID, FD/mmap đang hoạt động, free bytes/inodes, exact hash input, pin dependency/cache và profile. Dùng một môi trường đang hoạt động. Sau mỗi phase và ở chặng cuối, kiểm host và process, thu hồi scratch đã review, ignored, reproducible và inactive; giữ source/Git, evidences/failed logs, exact artifacts, evidence checkpoints, cache offline và môi trường đang dùng. Đo bytes/inodes trước/sau, active paths và hash tài sản bảo toàn. Khi tái chạy, cài mới site đã thu hồi. [Cleanup runbook](../docs/BUILD_TEST_CLEANUP.md) · [Operational cleanup gate](implement.md#oma-resource-cleanup)

## Journal, debt, rollback và điều kiện hoàn tất goal

- Mỗi phase bắt đầu bằng bảng `guide ID → public route → source/symbol → owner → clock/capability → evidence → exit test → gap`. Trước khi chạy, ghi exact node ID, schema, seed, fixture/hash, limits và expected values tính độc lập. Với các lớp đổi ABI, public transport, ledger hoặc route, ghi test source và hai installed core role trên đúng candidate/native của phase. Build offline và ghim lại artifact khi input build đổi. Khi input build giữ nguyên, xác minh module origin và provenance của artifact dùng lại. Chạy parity, negative guards, rollback/restore và RI consumer tests theo blast radius.
- Mỗi gap có ID dạng `OMA-0N/<scope>/<issue>`, guide ID, tuple và contract, expected/actual, trạng thái `FAIL`, `NOT_RUN`, `BLOCKED_SOURCE`, `BLOCKED_PROFILE` hoặc `BLOCKED_DATA` (hoặc nhãn kết hợp đã có), owner chịu trách nhiệm, lý do, tác động tới exit, đầu vào/việc sửa tiếp, named test/receipt cần có và phase chịu trách nhiệm. Mục pass ghi `VERIFIED_EXISTING` hay `IMPLEMENTED_VERIFIED` với bằng chứng. Khi sửa xong, gắn candidate, test và kết quả rerun rồi đóng ở chính phase. Ghi riêng debt giới hạn profile đã khai báo và lỗi đang chặn phase.
- Báo cáo từng phase ngay khi tới exit hoặc gặp blocker vật chất. Ghi status của bảy WP, scope, SHA/source/core/native, dữ liệu và clocks, test dự kiến và đã chạy, receipts/overlap, cleanup, debt/gap theo owner, commit/rollback và phase kế tiếp thuộc goal. Khi rollback, chọn profile hoặc artifact đã ghim trước, bảo toàn actual history, chứng minh compatible reader/restore nếu được hỗ trợ và giữ receipt của attempt thất bại. Đưa báo cáo vào unified plan theo journal contract.
- Chốt goal sau khi cả bốn phase đạt exit đã duyệt, regression liên phase qua trên candidate cuối, mỗi gate và ngoại lệ có owner/evidence, artifact và worktree được kiểm tra sau cleanup, báo cáo và commit đã hoàn thành. Giữ nguyên nhãn deferred chính xác và phase đích của OMA-01. Nếu một gate bắt buộc chưa đạt, báo chính xác phần còn mở, owner và việc cần để đóng. OMA-06 là quyết định phase kế tiếp ngoài gói này. [Journal contract](implement.md#oma-journal-contract) · [Guide §19](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma19)

<a id="duyet-goal"></a>
## Câu phê duyệt để khởi động goal

> Tôi duyệt và yêu cầu bắt đầu goal `oma-02-05-foundation` theo `upgrade/QUANTBT_OMA_02_05_GOAL_APPROVAL_V1_2_VI.md` và unified `upgrade/implement.md`. Duyệt đồng bộ Q121 `/112` vào OMA và thực hiện trọn OMA-02, OMA-03, OMA-04, OMA-05 theo các dependency và exit gate đã ghi. Tự sửa mọi gap trong phạm vi, chạy lại test chịu ảnh hưởng, thu hồi scratch, commit và báo cáo từng phase. Tiếp tục qua phase trong gói khi dependency đạt. Chỉ đưa lại quyết định khi cần mở phạm vi, thêm quyền hoặc có gate bắt buộc bị chặn.
