# Gói phê duyệt goal OMA-06 đến OMA-08

| Mục | Đề nghị |
| --- | --- |
| Goal | `oma-06-08-conditional-execution` |
| Trạng thái | `PROPOSED / AWAITING_OWNER_APPROVAL`. Ba phase đang `PLANNED / NOT_STARTED`. |
| Worktree | `upgrade/local/oma-v1.2` trên `feat/oma-institutional-simulation-v1.2` |
| Trình tự | Ghim lại nền đã nghiệm thu → OMA-06 conditional lifecycle → OMA-07 matching → OMA-08 bracket, grid và hard slots → hồi quy liên phase và bàn giao |
| Kết quả goal | Ba exit trong phạm vi đã duyệt, bộ hồi quy cuối trên đúng source/core/native, biên nhận cleanup, commit và báo cáo từng phase. Mọi giới hạn về profile, dữ liệu và producer có owner và cổng đóng riêng. |

Nguồn requirements là guide `QBT-OMA-UPGRADE-V1.2`, SHA-256 `931f1c121a75976f8ae444fa72df8c3f66e2a4b01ffb6e33674aa6a9d431b12e`. Unified `implement.md` giữ goal, dependency, W1–W7, exit, technical debt và rollback của từng phase. Dùng namespace `OMA:...` trong registry chung. [Unified plan](implement.md#oma-06-08-goal) · [Guide](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md) · [Work packages](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma16) · [Catalogue nghiệm thu](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma17)

## Phạm vi duyệt một lần

- Duyệt trọn W1–W7 của từng phase trên OMA, gồm source binding, fixture synthetic nhỏ, sửa source và hợp đồng opt-in cần thiết trên tuyến hiện có, kiểm tra, đóng gói offline, cleanup, báo cáo và commit local. Sửa đến nguyên nhân mọi gap thuộc scope và chạy lại cả ca lỗi lẫn hồi quy chịu ảnh hưởng. Sau mỗi exit đạt, báo cáo rồi tiếp tục phase đã duyệt khi dependency đủ.
- Giữ nền producer Q121 `/112`. Dùng lại core/native đã ghim khi input build phù hợp. Candidate OMA có thay đổi code được kiểm lại theo đúng source và artifact. Nếu cần vá native trong phạm vi đã duyệt và hợp đồng đã có, lập lane native offline trên nguồn `/112` cộng delta OMA, ghim ABI/capability và kiểm predecessor refusal trước khi dùng. Việc thiếu producer hoặc cần hợp đồng chung mới có tác động đến owner khác được đưa ra đúng cổng review.
- Ưu tiên tuyến chính OKX và tuyến thứ hai Binance theo từng tuple synthetic đủ điều kiện. Ghim product, account/custody, mode, position side, channel, định nghĩa công cụ, price role, nguồn dữ liệu, clock và profile revision. Dùng ngân sách và order/task/cash ledger của tuyến hiện có trên `ExecutionPlan`/SDK; giữ endpoint, default, mode, leverage và package version hiện hành. [Ownership ExecutionPlan](../docs/architecture/execution-plan.md)
- Quyền dùng dữ liệu gồm fixture tổng hợp do repo định nghĩa và fixture/checkpoint/artifact/cache offline đã niêm phong có quyền tái sử dụng. Các lát quan sát đã nghiệm thu chỉ được dùng với đúng nguồn và đúng tuyên bố cũ. Exact venue rules và tài khoản, D0 Original và NautilusTrader differential giữ scope và owner đã ghi.
- Cần duyệt riêng để đồng bộ Q121/RI, mở profile hay producer ngoài scope, đổi default/version/backend/account engine, dùng dữ liệu hay quyền mới, network, credentials, tài khoản thật, vay hoặc giao dịch live, chạy replay lớn/optimizer, vượt ngân sách, bật CI, push, merge hoặc publish. Khi gate bắt buộc bị chặn, giữ phase mở và tiếp tục phần độc lập đã được cấp quyền. [Bàn giao OMA-01](../docs/upgrades/oma/oma-01-report.md#oma-01-action-e-scope-decisions)

## Nền nghiệm thu và phối hợp ba nhánh

| Đối tượng | Pin và ý nghĩa |
| --- | --- |
| OMA | Closeout `867e8c6a9484adbffcb99d82d4cfc7f2d57a4801`, candidate test `d8e1d6f7b4db02aacb93f2d339bdc13045239f71`. Ba vai trò qua 1.417 case mỗi vai trò. Giữ roster `upgrade/local/oma-02-05-goal/oma-05/attempt-6/nodes.json`, SHA-256 `f6c389b6a337e354c07d250b0ce25825d7d86a8e20684727f3a7a5ab947929f3`. [Biên nhận nền](../docs/upgrades/oma/oma-02-05-foundation-closeout.json) |
| Core OMA nền | Direct và sdist-derived wheel đều có SHA-256 `aec0b19df39638ee87f11a38ea49423ae9fb755b5307cc158bcfeaba7079c531`. Sdist `1f81cc9a8d58acef5f8a3191a6994d934915a9ca0186c7397f35c710289fd94e`. Đã kiểm lại cả ba file khi lập gói. [Artifact và origin](../docs/upgrades/oma/oma-05-closeout.json) |
| Native Q121 được chọn | `/112` tại `320cc4a80213502a13287531f893ad76754d2fe2`. Wheel SHA-256 `afb5564f019a0cf250d7dd4d98983827c9c9fbee2dd41ce689162f372ce01cc8`, ELF SHA-256 `d0752972c0d2d33e2cc466525fdfb3f99a5c385b20a988de74bad1d464c63101`. Đã kiểm lại bytes của wheel và ELF. [Producer và cold restore](../docs/upgrades/oma/oma-02-05-foundation-112.json) |
| Q121 đối chiếu | Terminal `/119` `9b72c21047ca31b3e770733f15a966af27998471` có receipt detached-product V6 `docs/upgrades/q121-16/imported_product_receipts_result.json`, SHA-256 `e83f9aeb3fc5d421c015ee3fecefb49eb4b840bb89aaa532d89ea2f242eb9de7`. Worktree đang làm `/120` ở funding/transfer và booked/received cash. Hai mốc này dùng để kiểm overlap và giới hạn chứng cứ. [Q121 V1.4](QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) |
| RI đối chiếu | HEAD `a105a0814dd8cd0e4a23516cb119591c355d291a`, gồm handoff `179d936` và biên nhận hai wheel cho cổng byte limit catalog. Receipt RI `/119` tại `docs/upgrades/ri/ri-full-closure-p12-installed-imported-receipts-119.json`, SHA-256 `10558f17723332f1b270125d675bc4082ac2c111144a83cf5142056ab4c6f4e9`. Dùng các điều kiện reader và provenance làm đối chứng. [Handoff ba nhánh](../../ri-v1.2/upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh) |

Đối chiếu ba chiều trong bộ nhớ tại snapshot trên, gồm vùng Q121 đang sửa, cho thấy Q121–OMA chung `upgrade/implement.md` và ghép văn bản sạch. RI–OMA chung plan, `.gitattributes` và `src/quantbt/metrics/reporting/ledger.py` khi tính từ merge base. Plan và attributes có hunk xung đột thô, ledger ghép văn bản sạch. Q121–RI chung plan, ledger và bản RI guide xuất hiện trong worktree Q121. Đây là kết quả rà soát để ghim owner và test. Việc hợp nhất ba nhánh là quyết định riêng.

| Giao theo symbol và hợp đồng | Owner, thứ tự và regression |
| --- | --- |
| `NativeFinancialStreamSessionV2`, `collect_actual_clock`, financial transport, client feedback và imported receipt | Q121 chốt producer và journal theo causal predecessors; OMA kiểm trigger/arrival, business response, booked và received cash, causal prefix và cold restore; RI kiểm lineage, cutoff, reader và custody trên cùng compatible candidate. Giữ nguyên giới hạn của chứng cứ V6 `/119` khi chạy `/112`. |
| `order_command_arrival`, `order_match`, `fill_depth_order`, revisions, STP/FOK, holds và checkpoint | Q121 sở hữu matcher, depth, order state, reserve và typed transport. OMA sở hữu profile, model assumptions và oracle. Rerun eligible quote, shared consumption, fee/role, effective cancel, actual fill và rollback/restore khi hợp đồng đổi. |
| `ActualFillBracket`, `RecordedAlgorithmOrderBundleV2`, controller, risk/resources và outcome | Q121 sở hữu physical account và child/task/settlement. OMA sở hữu protection/slot policy và synthetic grid. RI kiểm actual/projection population, signed totals, order/task identity, cutoff và readback khi field hoặc semantics thay đổi. |

Trước mỗi phase, shared edit và commit, ghi HEAD, merge base, staged/dirty/untracked paths và receipt liên quan của cả ba worktree. Rà file, symbol, schema/capability, economic/availability/receive clocks, population và quyền. Q121 chốt thay đổi producer trước khi nhận diện producer đó ở OMA/RI; OMA ghim profile và receipt trước khi RI xác nhận readback. Giữ guide SHA, anchors và cả hai attributes nếu sau này có duyệt tích hợp. [Giao thức song song](implement.md#oma-journal-contract)

## Cổng vào và trình tự

| Chặng | Entry và exit |
| --- | --- |
| Nền | Ghim guide, G0 source, core và /112. Đối chiếu receipt native và phạm vi Q121-03 correctness, Q121-08 static/callback, Q121-09 scoped liquidity, Q121-10 scoped algorithms và Q121-11 generic modeled; ghi tuple đủ điều kiện. Kiểm import origin, ABI/capability và chạy lại focused predecessor/restore trước khi cấp PASS. |
| OMA-06 | Nền, OMA-02/03/04 và tuyến Q121-03/08/10 tương ứng. |
| OMA-07 | OMA-06 exit và OMA-02/04 cùng scope; Q121-08/09 xác nhận đúng matcher và định nghĩa thị trường được chọn. |
| OMA-08 | OMA-06/07 exit; Q121-10/11 đủ chứng cứ lifecycle và package/commitment theo tuple. |
| Chốt goal | Ba exit, hợp đồng liên phase, hồi quy và audit SHA/artifacts/cleanup trên candidate cuối; OMA-09 là quyết định sau gói. |

<a id="goi-oma-06"></a>
## OMA-06 — Trigger, lifecycle và feedback

**Goal.** Theo dõi registration, trigger, activation, accepted child, match, posting và client knowledge trên tuyến native/declarative và client đã khai báo. [Unified OMA-06](implement.md#oma-06) · [Guide §9](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma09) · [Guide §10](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma10)

| WP | Tuyến, phần việc và chứng cứ exit |
| --- | --- |
| OMA-06/W1 | Qua `VenueAttachedBindingV1`, `OrderExecutionBundle`, event orders và stream. Đối chiếu 15 điều kiện local với 15 GTC, registry, pre-trigger cash/holds. Tách OKX standalone/hedge-open và Binance Basic Stop/Conditional service theo identity. Probe từ chối khi thiếu authority của service. |
| OMA-06/W2 | Mark/index/last được chọn tại đúng availability frontier. Kiểm cross/touch, init, expiry, stale/late/absent và giá nguồn phân kỳ. Mutation phần tương lai giữ nguyên prefix đã đến client. |
| OMA-06/W3 | Bind `order_command_arrival` và cùng risk/resource owner. Ghi requested → normalized → accepted → actual. Mark 2000 kích hoạt, ask 2005 khi child đến và limit accepted 2000 ⇒ 0 fill tại 2005. Chạy thêm thiếu vốn, đổi price band và ordinary GTC control. |
| OMA-06/W4 | Retry cùng ID có một hiệu ứng. Child mới/split dùng ID riêng và một task budget, gồm actual fills, live/cancel-pending/unknown leaves. Kiểm stale generation và late ACK trên cùng committed history. |
| OMA-06/W5 | Ghi task/order/revision/event/fill ID và lineage; đối soát trace parent/child, tiền, reserve và phần thiếu. Chạy one-shot, chunk/resume và predecessor incompatibility tại frontier được hỗ trợ, gồm trailing và expiry. |
| OMA-06/W6 | BAR1M opt-in trên path, role, liquidity và clock đã khai báo; child chỉ xét suffix đủ điều kiện. Thử HTF ready/arrival qua mốc phút, timer/carry và thay H/L/C/V chưa công bố, kiểm getters cùng synchronous ACK/reject/amend/cancel. |
| OMA-06/W7 | `SEQUENTIAL_FEEDBACK` trên ca +10/−4/−6 cho client snapshots 10/6/0; `SEALED_BATCH_FEEDBACK` cho một snapshot cuối 0 trên cùng economic tape. Kiểm watermark, công bố sau eligibility, command từ callback và khôi phục pending feedback đúng contract. |

**Exit.** `OMA:TRG-01…08`, `CLK-02…07`, `INT-02/10`, `EX1-03/07`, `COR-01/12/13` và SDK-04 theo applicability. Bắt buộc có trace clocks và negative/refusal đúng scope, conservation và prefix invariance; chứng nhận minute execution/feedback chỉ trên producer đủ điều kiện. Lưu policy matrix, transition table, requested/accepted/actual tape, resume/rollback và gaps. Roster tối thiểu gồm `tests/q12116/test_venue_attached_route.py`, `test_venue_execution_clock.py`, `test_financial_actual_clock.py`, `test_bar_controller_continuation.py`, `test_physical_action_durable_receipts.py`, và `tests/orders_q12108/test_public_financial_orders.py`. Ledger/stream giữ một owner, kiểm lại các ca chính trên source và hai installed roles nếu route/public/schema thay đổi.

<a id="goi-oma-07"></a>
## OMA-07 — Matching, thanh khoản và điều kiện thị trường

**Goal.** Áp profile vào matcher hiện có, đo eligible liquidity và actual economics theo nguồn, revision và clock. [Unified OMA-07](implement.md#oma-07) · [Guide §8](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma08) · [Guide §10](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma10)

| WP | Tuyến, phần việc và chứng cứ exit |
| --- | --- |
| OMA-07/W1 | Bind static/callback event orders tới Q121 matching/depth và active definition. TIF, post-only, price band, tick/lot/minimum, STP và role/fee được kiểm theo tuple. Asks 100×2, 101×3, 103×4, buy limit 101 qty6 ⇒ fill5, VWAP 100,6, leaves1 hoặc IOC cancel1. FOK qty6 giữ nguyên depth và fees; qty5 sau đó vẫn khớp theo fixture. |
| OMA-07/W2 | Registry nguồn synthetic OHLC, trade/BBO và observed depth tách theo fidelity và quyền. Kiểm shared consumption, duplicate sequence, stale/gap, epoch reset nếu đủ hiệu lực, và L1 từ chối giả lập BBO-level-5 như observed. |
| OMA-07/W3 | Kiểm arrival, queue/priority được khai báo, partial, amend accepted/rejected và cancel pending/effective. Rejected amend giữ revision/holds cũ theo contract; actual fee gắn fill, liquidity role và currency. |
| OMA-07/W4 | Halt, expiry, rate/unknown/reconciliation có trạng thái rõ, preserve account obligations và nhập lại predecessor checkpoint đúng scope. |
| OMA-07/W5 | So native/source và installed, dùng independent literal, ghi first divergence. Đối chiếu lát observed sẵn có được cấp quyền khi cần claim đó. Queue calibration/observed depth rộng và differential Nautilus theo gate riêng. |
| OMA-07/W6 | Minute model khai báo path, eligible suffix và shared volume theo opportunity. Nếu arrival chỉ có 3 trong 100, IOC qty10 fill3/cancel7; FOK0, GTC có thể giữ tới liquidity hợp lệ sau đó. Hai order dùng chung budget5 chỉ được fill cộng dồn ≤5. Chạy path ambiguity và giữ fidelity F1 của synthetic. |
| OMA-07/W7 | STP × FOK dùng book external2/own2/external3. Kiểm policy và scope master/subaccount, atomic precommit, các mode side effect hợp lệ, invalid combination, fault/rollback, không self-fill hoặc ghost liquidity. Kiểm quote-FOK residual và cold restore một lần tiêu thụ suffix. |

**Exit.** `OMA:MTX-01…08`, EX1 áp dụng và `COR-05/06/09…11`; giữ matched, missed, partial, reject, fee/role, working leaves, market source, before/after depth/cash và receipt timing. Lưu matcher/profile matrix, liquidity/priority traces, data requirements và fidelity report. Roster gồm `tests/liquidity_q12109/test_public_depth.py`, `test_public_overlay_property.py`, `tests/orders_q12108/test_public_effective_rules.py`, `test_public_liquidity_identity.py`, `tests/q12116/test_depth_quote_fok_residual.py`, `test_depth_definition_epoch.py`, `test_depth_replenishment_acceptance.py`, `test_modeled_immediate_match_frontier.py` và fixture OMA-06 chịu ảnh hưởng. Chạy source mutation về arrival quote/tick, so kết quả trên cùng source/candidate và đúng hai installed roles. Đo workload nhỏ trên cùng tape/retention, gồm fresh và prepared nếu route có preparation.

<a id="goi-oma-08"></a>
## OMA-08 — Bracket, grid và hard slots

**Goal.** Đo coverage bảo vệ theo actual fill và giữ đúng cap/parent budget khi lệnh in-flight, working, pending cancel, unknown hoặc fill trễ. [Unified OMA-08](implement.md#oma-08) · [Guide §11](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma11) · [Guide §13](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma13)

| WP | Tuyến, phần việc và chứng cứ exit |
| --- | --- |
| OMA-08/W1 | Reuse `ActualFillBracket`, execution plan và native/recorded algorithm routes. Bind OTO/OCO/OUO và lựa chọn first/full/partial-cancel trên actual fills. Canceled chưa fill có lượng bảo vệ 0. Ghi guarantee theo từng route. |
| OMA-08/W2 | Actual parent 100 fill40 ⇒ 4 TP×10, stop alternate40; sau TP10 còn position30. Kiểm late fill, SL reject khi TP còn sống, retry và cancel effect; giữ unprotected residual và phí thực tế. |
| OMA-08/W3 | Hard-cap2 trên 15 levels: chứng minh guard trước lần gửi thứ ba khi hai commitments còn sống, giữ cả control có overshoot3 khi profile cho phép. Kiểm hai signals cạnh tranh, một campaign dùng một slot. Đếm filled/in-flight/working/cancel-pending/unknown tới khi reconciliation cho phép release. |
| OMA-08/W4 | Bind iceberg/chase/TWAP và bounded recovery theo tuple; target100, actual40 và live30 gồm cancel-pending ⇒ child mới tối đa30. Giữ remainder, deadline và reason. |
| OMA-08/W5 | Đăng ký DG-E0…E7 và DG-R0…R3 theo guide; chạy các control synthetic tương ứng đã xác định và 4TP public. Ghim metadata D0 theo `OMA-01/original-grid`, trạng thái `BLOCKED_SOURCE/DATA` đến khi có source, data và matched Original receipt hợp lệ. |
| OMA-08/W6 | Kiểm bracket/grid/trailing trên declared minute path, suffix và clock chính xác. Giữ schedule, sizing/cost, hai đường path khi thứ tự ambiguous, provenance và migration. Chứng minh physical reduce-only tách khỏi bảo vệ riêng parent/alpha; giữ ca displacement A10+B10 với loss210 trước phí theo tape guide. |
| OMA-08/W7 | Giữ feasibility ladder trong registry. D1 fixed-fact valuation; D2 admission; D3 bounded 1m; D4 chính sách có khai báo. So sánh các arm synthetic đã đăng ký trên input/params/cost basis cố định ở chiều cần giữ. Ghi D5 capital/sizing sweep trong registry; chỉ dùng các mức literal nhỏ phục vụ conformance, phần replay/sweep nghiên cứu cần duyệt riêng. Giữ negative arms, first divergence và cost/capital-time. |

**Exit.** `OMA:ALG-01…08`, `INT-03/04`, `EX1-08`, `COR-09/10/12/15`, DG controls và hồi quy OMA-06/07. Bắt buộc đối soát parent/child, slot, actual quantity, reserve, phí và residual qua partial, retry, pending cancel, late fill và restore. Slot synthetic phải có proof actual admission; native hard-slot hoặc concurrent path-dependent clipping thiếu producer giữ `BLOCKED_SOURCE` theo tuple, với negative/refusal đã thử. Lưu contingency/profile matrix, slot/budget spec, DG registry và protection/race tapes. Roster gồm `tests/algorithms_q12110/test_q12110_public.py`, `test_q12110_boundaries.py`, `tests/packages_q12111/test_parent_control_contract.py`, `test_parent_control_reporting.py`, `tests/q12116/test_recorded_algorithm_contract.py`, `test_literal_fok_chase.py`, `test_fill_anchored_bracket_output.py`, `test_intrabar_multi_tp_output.py` và `test_ta_grid_profile.py`. Thử checkpointer trên tuyến chịu ảnh hưởng và giữ fixture/reference đã ghim cho rollback.

## Budget, journal và thu hồi tài nguyên

| Chặng | Wall-time tối đa | Scratch tăng thêm | Giữ lại tối đa |
| --- | ---: | ---: | ---: |
| Ghim và nghiệm thu nền | 30 phút | 512 MiB | 24 MiB |
| OMA-06 | 5 giờ | 1 GiB | 128 MiB |
| OMA-07 | 6 giờ | 2 GiB | 128 MiB |
| OMA-08 | 6 giờ | 2 GiB | 144 MiB |
| Hồi quy và bàn giao | 90 phút | 1 GiB | 32 MiB |

Tổng tối đa 19 giờ, tối đa 456 MiB giữ lại, một worker tuần tự, 2 GiB RSS test và 4 GiB RSS build offline, giữ **5 GiB trống ngoài phần tăng thêm đã dự báo**. Ghi byte/inode sẵn có và dự báo peak trước mỗi lane. Fixture tổng hợp ưu tiên tape khoảng 10–100 event với các điều kiện biên nhỏ, đăng ký seed, clock, units, inputs, outputs, expected values, số order/events/callbacks và matched retention. Tái dùng tooling và cache offline còn cần. Nếu build native vượt trần hoặc thiếu dependency/cache, giữ đúng biên nhận và đưa quyết định khi scope hiện có thiếu cách xử lý. [Cleanup runbook](../docs/BUILD_TEST_CLEANUP.md) · [Operational cleanup gate](implement.md#oma-resource-cleanup)

- Trước mỗi phase lập bảng `guide ID → public route → source/symbol → owner → clock/capability → evidence → exit test → gap`. Ghim source/core/native, ABI, data/license/fixture SHA và exact pytest node IDs trước run. Dùng `upgrade/local/oma-06-08-goal/<phase>/attempt-N/` cho journal và receipt; inventory riêng `scratch/site`, `scratch/tmp`, `scratch/cache`, `scratch/pytest` và isolated build target nếu có.
- Trước cleanup, kiểm tra Git ignore, canonical paths, host PID/cwd/FD/mmap, owner và hash. Thu hồi đúng scratch inactive và reproducible của OMA sau mỗi lane đủ điều kiện và trước exit. Giữ source/Git, dữ liệu/evidence, failure logs, checkpoints, exact wheel/sdist/cached dependencies và môi trường đang dùng. Ghi free bytes/inodes trước/sau, scope dọn, scratch cần cài lại, hash còn nguyên và source state. Chi phí chưa thu hồi do shared ownership mang owner tới checkpoint sau.
- Mỗi technical debt dùng ID `OMA-0N/<scope>/<issue>`, guide ID, tuple/contract, expected/actual, phân loại lỗi hoặc khoảng trống chứng cứ, trạng thái, SHA/receipt, owner, lý do, tác động lên exit, đầu vào cần cấp và test đóng có tên. Giữ `FAIL`, `NOT_RUN`, `BLOCKED_SOURCE`, `BLOCKED_PROFILE/DATA` và các biên nhận lỗi nguyên trạng. Khi sửa xong, gắn candidate và rerun rồi đóng ở phase sở hữu. [Journal contract](implement.md#oma-journal-contract)
- Mỗi phase báo cáo W1–W7, kết quả source và hai vai trò wheel theo blast radius, scope/clock/fidelity, overlap với Q121/RI, lỗi sửa và debt còn mở, budget, cleanup, rollback và commit. Reuse exact wheel chỉ khi source/build inputs và import origins khớp. Chạy consumer/restore/predecessor theo ảnh hưởng. Rollback về core/native/profile/checkpoint đã ghim cho lượt sau và giữ actual history.
- Chốt goal khi ba exit và hồi quy liên phase đạt trên candidate cuối, gồm các roster affected từ bộ nền, ba phase và compatibility default/SDK. Xác nhận receipt/hash và worktree sạch sau cleanup, cập nhật unified plan và đưa OMA-09 ra duyệt riêng. Giữ các ngoại lệ exact venue, D0 và Nautilus ở đúng owner/phase; gate bắt buộc thuộc scope chưa đạt giữ goal mở. [Guide §19](QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md#oma19)

<a id="duyet-goal"></a>
## Câu phê duyệt để khởi động goal

> Tôi duyệt và yêu cầu bắt đầu goal `oma-06-08-conditional-execution` theo `upgrade/QUANTBT_OMA_06_08_GOAL_APPROVAL_V1_2_VI.md` và unified `upgrade/implement.md`. Giữ nền Q121 `/112` đã ghim và thực hiện trọn OMA-06, OMA-07, OMA-08 theo dependency, scope, exit gate và ngân sách đã ghi. Tự sửa mọi gap trong phạm vi, chạy lại các test chịu ảnh hưởng, thu hồi scratch, commit và báo cáo từng phase. Tiếp tục phase đã duyệt khi dependency đạt. Chỉ đưa lại quyết định khi cần mở phạm vi, thêm quyền, đổi base hoặc có gate bắt buộc bị chặn.
