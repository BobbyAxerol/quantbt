# Kế hoạch nghiệm thu hội tụ Q121, RI và OMA

Nhánh hội tụ `integration/q121-ri-oma-convergence` giữ một bộ source và
artifact cho nghiệm thu chung. Ba upgrade giữ toàn bộ phase, scope và
owner của guide. Đợt này dùng các fixture tổng hợp và artifact offline
đã bàn giao. Merge vào nhánh hội tụ local và kiểm lại các hợp đồng bị ảnh
hưởng theo phê duyệt của maintainer. CI chung là bước sau nghiệm thu.

| Đầu vào | SHA ghim và phần việc |
| --- | --- |
| Nền hội tụ | `22545c7086d8a59201a7c5bcb30df0f630e6c2d0`, gồm baseline `/147` và fixture feedback đã sửa. Đây là điểm rollback source. |
| Q121 | Source `f6b01513d70c09423b1c2ae1e4a4f9fd10edcd9d` và handoff `95d467914721b0887dee7b7c2bc7e8ccb8298007`. Producer sở hữu paid-expiry `/148`, ledger, clocks, ABI và schema checkpoint. |
| RI | Source `a4d7722fd30a43cc68e7bd373487e5c7b3a36645` và handoff `30009583637c4f3cf89c252e0e8a3cbc9f5808f4`. RI/APF sở hữu evidence membership, cutoff, archive và readback. |
| OMA | Runtime `4b5be4da5fd9b612eb0823a5a7d572475fa09432` và báo cáo `26aaa56b7b255959d66ad6f214b5994dd6e8f61e`. OMA sở hữu policy opt-in, feedback và phép thử kinh tế theo profile. |

[Bàn giao Q121](q121-16/Q121_CONVERGENCE_HANDOFF.md) ·
[Bàn giao RI](ri/RI_CONVERGENCE_HANDOFF.md) ·
[Rà soát OMA](oma/oma-12-report.md#three-branch-integration-and-release-readiness)

## Trạng thái nghiệm thu trước CI

Ba handoff đã nằm trong ancestry của nhánh hội tụ local.
Runtime A090 `74afa05` có 2.264 ID đạt ở mỗi vai trò source,
direct và sdist-built, 1.858 Rust đạt, 12 ignored, cùng
restore/rollback theo roster đã ghim. Lượt local tiếp theo
bổ sung 60 mục kiểm theo roster trên mỗi wheel CPython 3.12.
Hai lượt harness lỗi A121 và A122 có archive và cleanup
riêng. A121B và A122B chạy lại sau khi sửa kiểm origin.
Kết quả mới giữ cùng runtime A090.
[Nghiệm thu A090](#khép-a069-trên-74afa05-theo-phạm-vi-modeled-bar) ·
[Lượt local A118–A124](#a118--phần-còn-thiếu-của-leg-05-và-leg-09-đã-qua-hai-wheel)

| Phần còn mở | Hồ sơ hoặc triển khai cần chốt |
| --- | --- |
| Q121 16.7–16.8 | ACC-09/12, phạm vi R04/R07 còn thiếu, R05 cùng workload và actual-work counters, shared ledger attribution. |
| RI 12 track | 29 signoff, gồm phần phụ thuộc run của bảy signoff. Cần scope adoption, Original A01/A04/A06, same-capital slot pair, grid/account trace, signed cash/FX và nguồn được cấp quyền. RI-10 production giữ `PLAN_ONLY`. RI-F vẫn zero looks. |
| OMA 12 track | 23 hàng authority trong 10 nhóm, gồm venue/account exact, Original, WFO đại diện, Nautilus và signed cash. Full BAR1M giữ producer và path nội phút. C1.1 có nguồn A125B, oracle native A128 và warm/cold A130B với adapter thủ công. |
| CI và release | Trình SHA/tree và hai workflow khi đạt tiền CI. Hosted CI đang ở 0 lượt. Báo cáo trên đúng SHA, sáu job và archive trước quyết định chứng nhận release. |

[Danh sách theo owner](#quyết-định-của-owner-trước-ci) ·
[Gói C1.1/C2 và đầu vào](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md) ·
[Cổng E](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)

## Trình tự và điều kiện chốt

1. **Ghim và ghép source.** Q121 trước, tiếp nhận handoff RI rồi OMA.
   Hai conflict Q121 trong `financial_replay.py` và
   `test_product_order_expiry.py` được xử lý ở `1ae13bd`. Giữ kiểm tra
   authority trước native import, ưu tiên pooled-cross, các capability
   OMA và ID của ma trận 12 ca. Ma trận cài spy để xác nhận thời điểm từ
   chối. Dormant claim được thêm ở cuối enum durable. Feedback và policy
   identity của OMA vẫn có mặt trong adapter đã ghép. RI handoff ở
   `8503f0d`, OMA handoff ở `7f45dbb`.
2. **Kiểm thử trên đúng artifact.** Build native một lần và dùng chung cho
   hai môi trường cài độc lập. So core trực tiếp với wheel dựng từ sdist,
   ghim tập file đóng gói, origin, phiên bản và SHA core/sdist/native/ELF.
   Dùng ba nhóm rà soát song song cho Q121, RI và OMA. Các build và bài
   chạy đo chung sử dụng một worker để kết quả và dung lượng có thể so sánh.
3. **Chạy hồi quy và bàn giao checkpoint.** Q121 chạy paid-expiry, guard,
   funding, working orders, receipt-only và ba Rust suite. OMA chạy quota,
   tiered margin, risk, feedback, slot, bracket, package, BAR1M hữu hạn và
   API/default. RI chạy late cutoff, cash, membership, archive và Mode 4.
   Kiểm cùng một luồng native từ admission, sổ cái và report đến
   readback RI/APF. Dùng checkpoint gốc đã niêm phong và checkpoint mới;
   xác minh legacy seeded và ranh giới checkpoint slot cũ riêng. Khoá
   roster trước khi chạy, giữ tất cả FAIL và chạy lại phần sửa trên SHA mới.
4. **Kiểm tra trước CI.** Chạy canonical layout, generated inventories,
   architecture, portable links, Rust fmt và Clippy theo workflow. Báo cáo
   lỗi kế thừa và lỗi xuất hiện trên source ghép theo từng gate. Tạo một
   receipt có SHA, exact artifact, số test, review độc lập, tài nguyên,
   nguồn bằng chứng và owner cho từng gap.
5. **CI và quyết định chứng nhận.** Chạy CI chung trên đúng ứng viên khi
   các exit đã duyệt đạt và phạm vi chứng nhận đủ bằng chứng. Các nhóm
   còn mở gồm Q121-16.7/16.8, 29 signoff RI và 23 hàng cần authority OMA.
   Giữ RI-10 production `PLAN_ONLY` và RI-F ở zero looks cho đến gate tương
   ứng. Handoff cũ chứng minh đúng tuple của nó. Phiên bản, merge nhánh
   bảo vệ, tag và publication theo quyết định release riêng.

## Budget và cleanup trước thực thi

Một worker và một Cargo job. Scratch tối đa 3 GiB, Cargo target tối đa
1,5 GiB mỗi target, RSS native tối đa 2,5 GiB, 5 GiB free và 10.000 inodes
dự phòng. Giữ tối đa 96 MiB bằng chứng mới ngoài scratch. Log và runner
ở `.maturin/convergence-148/attempt-001/`. Inventory dọn chỉ gồm các path
do đợt này tạo dưới `scratch/`: native build/output/import, Cargo test,
core/sdist/rebuilt, hai site cài đặt và cache/tệp pytest tạm. Giữ wheel,
sdist, raw packet, JUnit, log, source và các công cụ offline. Kiểm PID,
đường dẫn, bytes, inodes và hash trước/sau cleanup theo runbook.

[Runbook cleanup](../BUILD_TEST_CLEANUP.md#before-a-run) ·
[Quy trình CI và release](../release_packaging.md#release-preparation-checklist)

## Nghiệm thu local trên `9550a02`

Đợt này có SHA source `9550a02fc4fada6be89c16929c16e93c268072bd`, tree
`133b0c0b8784c06c0651fc502168839dd338a02b`. Hai core wheel giống từng
byte và cài trong hai target độc lập. Native ELF là
`47ce72e792da6992cb20da5092cd1f75daae4c68292ac05ab998ea58149b48e0`.
Ba subagent rà phần giao Q121/RI/OMA. Lượt rà artifact đối chiếu 842
thành phần Python với source, wheel, sdist và cả hai nơi cài.

| Chặng | Kết quả trên tuple ghép |
| --- | --- |
| Source và cặp installed | 179 ID đạt từ source, 1.105 trên direct, 540 trên rebuilt. Nhóm producer direct đạt 179 ca gồm 12 ca guard trước native import. Các role có roster đã ghi trong receipt. |
| Native Rust | 1.096 đạt và 12 ignored qua engine, product lifecycle và recorded orders. |
| Q121 → OMA → RI/APF | Cả hai vai trò xác nhận 16 ca từ chối authority, zero bare bypass và zero native dispatch trong probe. Cutoff 17/18/23/24/35 trả về 0/1/1/2/3 event. Quota theo clock và bốn ca margin sau phí khớp. |
| Restore và rollback | Hai ca paid-expiry `/148`, bốn ca `/146–147` và checkpoint seeded OMA khôi phục trên mỗi role. Checkpoint slot mới khôi phục, root slot thử nghiệm OMA `/122` bị từ chối theo danh tính. Rollback cài lại cặp hội tụ `/147` và khôi phục bốn checkpoint tương thích. |
| RI rerun | Lượt hỗn hợp đầu giữ 17 lỗi do fixture archive thay package namespace trong lúc collection. Rerun giữ đủ 631 ID, gồm 501 đạt trên mỗi installed role và 130 đạt trong tiến trình archive source riêng. |
| Cleanup | 175 PID host được rà, chênh lệch free `+880148480` byte và `+11056` inodes. Scratch đã thu hồi. Giữ cặp wheel, sdist, FAILED logs và bằng chứng nguồn. |

Native build kết thúc với exit 0. Lượt giữ wheel đầu thiếu thư mục cha
của artifact. Lượt giữ lại dùng chính wheel từ lần build đó và niêm
phong biên nhận lỗi ban đầu. [Biên nhận chạy chung](convergence-148-receipt.json)

Tiền CI trên `9550a02` đạt canonical layout, native/product inventory,
kiến trúc, governance, Phase78 promotion inventory và Native A5. Public
API inventory và đường dẫn tài liệu cần đồng bộ. Rustfmt báo 284 file;
Clippy strict dừng ở 133 lỗi của `quantbt-engine`. CI từ xa là 0 lượt.
Chứng nhận đầy đủ còn cần Q121-16.7/16.8, RI 29 signoff và OMA 23 mục
authority đã đăng ký. Test mô phỏng cash và membership đã chạy. Receipt
signed account thực, Original, BAR1M đủ producer và scope định danh vẫn
theo cổng từng owner.

## Chuẩn bị CI sau nghiệm thu local

- Sinh lại inventory từ 571 export hiện hành và chạy lại `--check` đạt.
- Sửa đường dẫn ở 24 tài liệu. Có 207 link được đưa về dạng relative và
  62 địa chỉ custody local được giữ nguyên dưới dạng text. Chạy lại
  `tools/check_docs_links.py` đạt.
- Bộ chia test CI chạy riêng 14 file dùng source namespace. Kết quả của
  17 ca kiểm bộ chia đạt. Danh sách và thứ tự file giữ nguyên trên ba
  profile `ci-core`, `release` và `native`. `ci-core` có 1.445 file,
  `release` 1.502 file và `native` 57 file.
- `src`, `rust` và đầu vào build của cặp wheel giữ cùng nội dung với
  `9550a02`. Công cụ chia test được kiểm riêng trên bản đã sửa. Lượt
  kiểm lại và cleanup có biên nhận dưới
  `.maturin/convergence-148/ci-docs-prep/`, với SHA-256 lần lượt
  `c9f1ce6f099d0c86c48fa09b9bb311685af5075f76f54962149d481623c50437`
  và `37dc0a36cd109fff1979149c302c265c51f81c38de83314444e067fb924fc16c`.

Ở mốc tiền CI `2a061f8`, workspace Rustfmt và strict Clippy còn chặn CI.
Q121/native sở hữu phạm vi formatter và lint của producer. Q121, OMA
và owner của generator cần xác nhận các sửa đổi động tới visibility,
enum/layout, codec hay generated output trước khi đóng cổng. Chạy lại
đúng workflow và kiểm equivalence của artifact sau các sửa đổi này.
Các biên nhận authority của owner tiếp tục quyết định phạm vi chứng
nhận theo mục nghiệm thu ở trên.

## Nghiệm thu kỹ thuật chung và điều kiện CI

Ứng viên kỹ thuật `409cb22e1c6288b42e6d12a07590b0671c4750db` có tree
`d7e948dc3719e231d61db7f7d1a7d6525cd4e1c4`. Cả ba handoff đều nằm
trong lịch sử tích hợp. Mã runtime và đầu vào đóng gói trùng
`75f1fba3c26241e45dbee4f2b6ffb66825fac58e`, tree
`d85d3a0e92c6a928bd72bbdea75cd3db119194e9`, nơi build cặp artifact mới.
Hai bản cài độc lập dùng CPython 3.12.13 trên Linux x86-64. Core wheel
direct và rebuilt trùng byte. Đã rà source, RECORD, origin, ABI và ELF.
[Biên nhận ứng viên](convergence-75f1-receipt.json)

| Phạm vi | Kết quả |
| --- | --- |
| Rust và source trước CI | Rustfmt, Clippy strict và chín kiểm tra source đạt. Workspace Rust có 1.853 ca đạt, 0 lỗi và 12 ignored. |
| Producer và OMA | Mỗi bản cài đạt 179 producer, 178 response, 122 resource, 116 public, 9 market và 24 portfolio. Bản source có 186 ca theo các roster đã ghim. |
| RI và archive | 501 ID trên mỗi wheel và 130 ID archive chạy trong tiến trình source riêng. Hợp đúng 631 ID lịch sử. |
| Chronology | Lượt đầu mỗi role có 158 ca đạt, 182 setup error và năm assertion lỗi. Rerun khớp từng ID của 95 lỗi fixture với kết quả source và 92 case public với kết quả ở mỗi wheel. 210 ca source/sharder và 62 ca owner chronology đạt. |
| Q121 literal oracles | Hai wheel cùng đạt 11 public clause và 14 ca bổ sung theo owner mỗi vai trò. Hai role đạt HDA-03/05, LEG-09 và 11 oracle kink/smooth, fee, minimum và rounding đã niêm phong. |
| Restore và rollback | 16 packet `/141–148` trên mỗi role, seeded OMA, slot mới và sai root cũ, rollback `/147` với bốn packet. Wrapper gộp stderr báo lỗi đọc JSON sau khi lệnh rollback exit 0. Giữ log gốc và biên nhận chuẩn hóa theo hash. |
| Cleanup | Bốn lượt thu hồi 1.387.855.872 byte theo chênh lệch free thực đo. Các file raw, kết quả lỗi, source evidence, wheel và sdist được bảo toàn. |


Sổ nhập giữ 714 ID theo namespace. Ba lượt rà song song sau build dùng
cùng pin và cùng biên nhận runtime, với một worker chạy test. Mỗi hàng
dưới đây mô tả phạm vi kỹ thuật áp dụng và phần cần chốt theo owner.
[Biên nhận sổ nguồn](convergence-acceptance-intake.json) ·
[Checklist Goal A–E](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md)

### Q121 · 16 phase

| Phase | Bằng chứng và phần còn mở |
| --- | --- |
| 01 | Kế thừa hồ sơ baseline và issue theo hash. Còn nối ACC-01/09/12, năm manifest và kết quả đúng scope trên ứng viên cuối. |
| 02 | T03/E121-03 có phép kiểm preflight 0,40 và hai ca public C01Q/E về multiplier. Claim từ chối ở một tầng sâu hơn cần ca riêng đúng tầng. |
| 03 | Workspace Rust, chronology, ABI, callback custody và foreign-owner refusal. R121-05/07 và CAU-11 giữ phạm vi được chứng minh ở receipt gốc. |
| 04 | C01 cash/posting, fixed valuation và outcome readback. HDA-03 giữ cash, claim và NAV qua ba payout. LEG-06 đạt trong các fee, minimum và rounding fixture đã ghim. |
| 05 | Quota theo clock, funding, imported cash và oracle quantum 120 ngày. Nguồn FX, borrowing và profile rộng cần owner. |
| 06 | Retirement preflight, paid-expiry, corrected claim và checkpoint theo producer. HDA-05/06 có oracle inverse trước/sau settlement, bump và kink trên trạng thái ghim. |
| 07 | Tier, after-fee maintenance, capacity closeout, partial và portfolio fixture. Native hedge, margin tổng quát và profile dùng thật theo owner. |
| 08 | Business response, feedback, CAU-04 client và native-local. Receipt và profile async rộng giữ điều kiện của chủ hợp đồng. |
| 09 | Matching, depth, opportunity và STP trên fixture đã cấp. Queue quan sát và R02 có gate market data. |
| 10 | T40 có C02 về hạn chót TWAP và roster actual-fill bracket. Campaign và adaptive rộng theo profile riêng. |
| 11 | Package contention và C01 trên cặp cài. LEG-06/09 có chứng cứ fee/resource và reject riêng trên modeled accounts. Firm quote và finality cần authority tương ứng. |
| 12 | Kế thừa receipt theo từng family, kiểm lại đường triangle dùng owner chung. Còn scope inverse/settlement, kink và phân tách venue. |
| 13 | Archive chạy riêng và reader kiểm cutoff/custody. Nguồn gốc còn cần chứng từ từ custodian. |
| 14 | Attribution/dossier và public endpoint weights A121-17. A121-21 cần native ledger, membership và cutoff có thẩm quyền. |
| 15 | Signal WFO và chronology kiểm hợp đồng telemetry. R05 giữ `INCONCLUSIVE` với ngoại lệ local có điều kiện. Workload matched và counter của comparator vẫn cần chứng cứ theo owner. |
| 16 | 16.1–16.6 giữ các exit đã chốt theo phạm vi. 16.7–16.8 cần joins theo điều khoản, năm manifest, scope/review đã ký và các ca thiếu trên exact tuple. |

[Q121 Guide V1.4](../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md) ·
[Q121 handoff](q121-16/Q121_CONVERGENCE_HANDOFF.md) ·
[R05 và disposition](q121-16/TYPED_OWNER_REPLACEMENT_REPORT.md#r05-performance-owner-decision)

### RI · 12 track

| Track | Bằng chứng và phần còn mở |
| --- | --- |
| 01 | Exact package và readback. Q121/custodian giữ Original A01/A04/A06 và Regime Lab. |
| 02 | Expiry/correction qua năm cutoff và fixture quyền đọc. Mixed cadence production `RI:INT-09` cần producer đủ điều kiện. |
| 03 | Quick provider/tape và nguồn cached. TAG-08 vẫn disable theo guide, scope observed/carried rộng cần bằng chứng. |
| 04 | Attribution và flow literals. Còn signed original cash/FX, deficit và recap đúng scope. |
| 05 | Mechanism và lifecycle budget. Còn account/observer gốc, fill 250 USD và phép ghép V11-16. |
| 06 | Capture → trial/fold/result với uint64 trong fixture. Còn WFO feasible bank, capture IDs và actual labels. |
| 07 | Mode 4 development C0/C1. Cần Original hai arm cùng vốn, horizon, chi phí và đủ origins. |
| 08 | Reactive opt-in và wait-flat theo scope model. Còn pending orders, debt và tất cả Mode 1/4/5 đủ điều kiện. |
| 09 | RI/APF expiry, cutoff, quota và margin. Còn signed native cash và census member, FX/valuation và grant từ owner. |
| 10 | Production `PLAN_ONLY`. ALC-05 cần same-capital Original với cohort, constraints và resource thực. |
| 11 | Archive, Quick, CLI và dossier fixtures. Còn các slice, sáu hồ sơ Original và review khoa học. |
| 12 | Exact paired artifact, rollback và evidence theo 216 ID. Còn signoff theo authority và kết quả CI rồi bàn giao release riêng. |

RI giữ 210 hàng đã có bằng chứng theo scope và sáu hàng conformance
chưa thiết lập. Cả 29 signoff cuối vẫn mở. Signoff 1 đã có phần danh tính gói local và signoff 11 có phần restore/rollback theo scope. Trước CI cần phần authority
bắt buộc và scope kỹ thuật theo từng hàng. Bằng chứng kết quả CI gắn
sau vào các mục 1, 11, 12, 19, 27, 28 và 29 khi áp dụng. Các chữ ký
cho merge và release theo gate riêng. Custodian còn 15.988 path thiếu
và ba path đổi hash. RI-F vẫn zero looks, zero outcomes và chờ đủ mười
binding cùng phê duyệt first look riêng.
[RI Guide V1.2](../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md) ·
[RI handoff và 29 signoff](ri/RI_CONVERGENCE_HANDOFF.md)

### OMA · 12 track

| Track | Bằng chứng và phần còn mở |
| --- | --- |
| 01 | Exact source, sdist, hai core wheel và native ABI. Original D0/R0 và Nautilus cần dữ liệu và manifest theo quyền. |
| 02 | Policy provenance, effective/known clocks và fixture transition. Profile venue/account xác thực theo scope. |
| 03 | Quota, hold, principal/interest và release theo clock mô phỏng. RES-06 cần policy authority phù hợp. |
| 04 | Tier, admission và margin sau phí. Oracles venue/profile rộng vẫn mở. |
| 05 | Scenario, risk-unit, FX, mark và pending risk theo fixture. Exact PM cần profile và oracle. |
| 06 | Conditional/trigger/feedback có fixture modeled. Đăng ký và resize theo kênh venue còn gate. |
| 07 | Matching và market-state fixtures cho STP/FOK, depth và opportunity. Dữ liệu venue thực có gate riêng. |
| 08 | Bracket, slot, late fill và restore cùng sai root refusal. Native exclusivity cần receipt producer. |
| 09 | Package contention và readback theo fixture. Firm quote/finality, same-capital Original và settlement còn mở. |
| 10 | Restriction, partial capacity, recovery và residual liabilities trên ca đã cấp. Venue takeover, forced conversion và async FX có authority riêng. |
| 11 | SDK, archive, metadata và các đường BAR1M hữu hạn đã khai báo. Full BAR1M, WFO đại diện và signed cross-owner readback cần nguồn đúng quyền. |
| 12 | Installed evidence, checkpoint, rollback và cleanup theo ứng viên. 23 ID authority theo 10 nhóm cần binding hoặc disposition hợp lệ. |

OMA giữ 161 witness runtime theo phạm vi và bốn witness static trong
sổ 188 ID. Q121 đã nhận retirement guard vào producer. Signed RI/APF
cash, membership/cutoff và các phạm vi có Original tiếp tục theo
giới hạn của từng biên nhận. Các nhóm còn đầu vào gồm Original grid,
profile venue/account, exclusive slots, firm quote và finality,
same-capital Original, special settlement, full BAR1M, representative
WFO, Nautilus và signed RI/APF cash.
[OMA Guide V1.2](../../upgrade/QUANTBT_OMA_INSTITUTIONAL_EXCHANGE_SIMULATION_UPGRADE_GUIDE_V1_2_VI.md) ·
[OMA owner gates](oma/oma-12-current-review-inputs.json)

### Đối chiếu theo điều khoản và owner

Sổ định danh đối chiếu 310 yêu cầu và 734 trường Q121 với cả hai
register, giữ hash câu gốc và pointer theo từng field. Có 12 yêu cầu
gắn tới JUnit hoặc oracle theo cả hai vai trò wheel. Bằng chứng chọn
lọc giữ `PASS_SCOPED` và mỗi trường còn lại giữ disposition nguồn.
Sổ giữ 96 work package và các cổng của năm manifest. R05 còn
`INCONCLUSIVE`. Hai prefix cũ xác nhận số lần vào account trong phạm
vi đã đo. Lịch sử thiếu bộ đếm authentic visited/scored bars và
physical work đầy đủ để làm đối chứng strict trên ứng viên cuối.
[Đối chiếu theo ID và hash](convergence-owner-evidence-join.json) ·
[Giới hạn bên comparator cũ](q121-16/MODE1_LEGACY_COMPLETION_AUTHORITY_REVIEW.md)

J02 đã kiểm chuỗi provenance của hai tập dữ liệu được cấp. Carry
lịch sử có tám ca, năm oracle audit và ba cặp score/audit. Bộ fixture
synthetic hiện tại có 7 ca source và 11 ca trên mỗi wheel. Sáu đối
chứng âm chặn trộn role, request, oracle, phạm vi venue, tài khoản
lỗi và artifact lịch sử. J02 giữ mở các tuple khác của manifest.
[Biên nhận J02 trong sổ](convergence-owner-evidence-join.json)

RI có ba cột kỹ thuật trước CI, đính kết quả CI và ký release cho
từng signoff. Sổ giữ bằng chứng package và ABI ở signoff 1 và
restore/rollback ở signoff 11. Cả 29 chữ ký cuối vẫn mở. Sổ giữ
đủ bảy manifest owner, sáu mục conformance đang mở và trạng thái
RI-F zero looks, zero outcomes. [Sổ signoff theo owner](convergence-owner-evidence-join.json)

OMA đối chiếu đủ 23 ID thuộc 10 nhóm. Nhóm 2 xác minh lại 12 tệp
nguồn của snapshot công khai OKX/Binance theo hash, kích thước và
pointer. Hai role wheel khớp roster kiểm policy, tier và quota.
Bằng chứng này dùng cho scope mô phỏng với snapshot đã ghi ngày
01/12/2026. Snapshot để trống giờ kích hoạt và mức vay thực theo
tài khoản, cùng trạng thái Binance current-account brackets chưa
xác thực. Nautilus còn gói gốc 1.230.0, quyền dùng comparator và
review. [Sổ 23 ID và provenance](convergence-owner-evidence-join.json)

### Artifact hội tụ sửa cutoff và phép khôi phục

Ứng viên code `65e120f` có core direct và từ sdist cùng SHA-256
`214cd901572635ec1c713f87c0b7e9e90dd76e8e36adef81f8b0ae0e5982f03c`.
Có 843 thành phần core được kiểm byte. Native giữ API 0.4 và ELF
`86c16a4` đã nghiệm thu. Hai role cài độc lập trên CPython 3.12 Linux.

RI Quick trả group closed action từ audit native spot V4. Roster
giữ hai package ở cả năm cutoff. Package 92 có economic fill tại 21
và Quick công bố fill cùng số tiền `−22` tại receipt 24. Cả ba vai
trò source, direct và rebuilt đạt cùng 113 ID, gồm 7 ca mới. Review
độc lập kiểm nhầm binding, đăng ký archive, quyền của digest, phí
và clock. Bộ kiểm source/contract đạt chín cổng. [Hợp đồng Quick](../diagnostics/RI_QUICK_PREFLIGHT.md#original-reporting-populations)

Q121 RC07 và dependency RC12 có bốn lần hoàn tất native và ba kết quả
trả qua public endpoint trong các ca terminal, protection và
liquidation. Giữ lỗi adapter chủ động và lần recovery. Cache về 0 byte,
các output đã giữ còn byte-equivalent và file descriptors ổn định.
R07 rộng và R05 giữ disposition theo workload của từng cổng.

Cặp core mới khôi phục 16 packet Q121 /141–/148 trên mỗi role. OMA
seeded đạt trên cả hai role và rebuilt từ chối checkpoint slot có
root cũ. Cặp predecessor /147 khôi phục bốn packet trong môi trường
cài mới. Giữ biên nhận các vòng source, review, fixture và cleanup
riêng. [Biên nhận ứng viên và từng role](convergence-65e120f-receipt.json)

### Bằng chứng local trên artifact kế tiếp

Ứng viên code `ab8a40c` có core direct và sdist-rebuilt cùng SHA-256
`f6c3020e4668623dc49c18623a5082823a1924b56bf966a1fc4ae81ebe5c946f`.
Cả source và hai bộ cài độc lập đạt cùng 1.373 ID. Confirmed close
từ chối clock trước lúc nến đóng. Valuation V1 đối chiếu stamp do
adapter tạo từ native. Wrapper sao chép và dữ liệu lịch sử kiểm lại
native owner. Đối chứng thay cùng lúc history và metadata bị từ chối.

Ca V3 multisymbol 10.000 bar đạt trong 47,014 giây, giữ nguyên
execution tape, first divergence và fingerprint. Native P0 đạt 30 ca
và nhóm fixture closure/v3 đạt 40 ca trong lượt trước. Lượt toàn bộ
1.173 ID đã dừng ở budget local trước khi sửa đường so trace.
Phải chạy lại toàn bộ theo shard trên ứng viên sau sửa. Phép đo này
giữ phạm vi kiểm trace và vị trí riêng với R05.

Trên `6c7ccd3`, RI ALC-05 tái hiện cặp cùng vốn có bảy origin và
ranh giới physical/receipt. V11-16 nối order đến vị thế 10 lots,
PnL thực hiện −100, margin 200/50 và xác nhận mark stale làm mẫu
không đủ điều kiện. V11-01 pin 29 module source/wheel/sdist của
tuple đó. ATM-10 qua đúng ba request gốc C02/C04/C07. C02 có
đối chiếu cold từ lần chạy duy nhất. Ownership live ở C04/C07
đã đạt. Evidence các ca này giữ đúng artifact đã chạy.

Codec và Rust V2 khớp bytes, giữ được chứng cứ chính xác của
các packet restore đã chạy. Dấu provenance mới chỉ thuộc
adapter V1. Full BAR1M producer, stream fixed-fact V2, representative
WFO, signed Original và scope ATM-10 rộng giữ đúng cổng.
[Biên nhận từng tuple và cleanup](convergence-local-followup-receipt.json)

### Checkpoint local trên `7ff1891`

Core direct và core dựng lại từ sdist có cùng SHA-256 `71c2d442`.
Cả hai bộ cài sạch kiểm 843 thành phần source, API 0.4 và ELF
`86c16a4`. Ba vai trò source, direct và rebuilt đạt cùng 1.634
ID. Lượt Native Event riêng đạt 1.173 ID theo 33 shard trên source
cùng native đã cài. P0 đạt 30 ca, closure với backend Rust đạt
17 ca, chín source gate đạt, cả score RSS và hai ca Rust smoke
25.000 bar đạt. Tập 1.000 bar × 25 có final equity giống nhau.
Score đạt 2,21 giây và 222,4 MiB RSS, audit đạt 3,25 giây và
226,4 MiB RSS. [Biên nhận artifact và Native Gate local](convergence-v2-pre-ci-receipt.json)

Q121 T20 trên public fill replay khớp bốn posting funding và NAV
1.000,9. API-04 đạt 16 ca trên wheel direct cuối, gồm định dạng,
symlink, đường dẫn và positive control. RI có A01/A06 synthetic
với oracle literal trên source và wheel trước, đúng phạm vi kỹ
thuật. Lượt RI trên ứng viên cuối đạt 510 ca installed và 130 ca
archive source riêng. Lượt installed gồm 11 ca imported cash.
Mỗi wheel hiện tại qua 16 packet Q121 và một ca OMA seeded từ
cold restore. Rebuilt qua slot mới và từ chối legacy root.
Rollback `/147` khôi phục bốn packet. [Biên nhận theo từng owner](convergence-v2-pre-ci-receipt.json)

OMA đọc valuation sau finalize từ chính tuple request native đã
admit. Ca cold restore giữ drawdown 25%, ca mark đến muộn giữ null
trên grid cũ. WFO 180 bar giữ 84 trace và work counters trên
Modes 1/4/5. Đây là workload synthetic đã đăng ký cho SDK-05/13
và VAL-07. Full BAR1M, dòng vốn V2, dữ liệu đại diện và comparator
Nautilus tiếp tục theo authority trong sổ. [Hợp đồng fixed facts](oma/bar1m_resolution_plan_schema.md) ·
[Biên nhận WFO và cleanup](convergence-v2-pre-ci-receipt.json)

### Checkpoint local trên `9d86f30`

Fixed-fact valuation V2 nay đọc dòng vốn native đã thực thi.
Reader giữ ordinal của lần admission gốc và source clock của lần
append đầu tiên. Đảo thứ tự operation ở suffix và cold restore
giữ nguyên hai cặp quan sát pre/post. Oracle dùng vốn 100, rút 40
và phí 6, rồi nạp 36 và phí 9. NAV cuối 81, drawdown theo NAV 46%
và drawdown theo đơn vị vốn 19%. Lượt không phí giữ unit NAV 100.
Native từ chối khi suffix bỏ operation cũ hoặc đổi source clock
cũ. Hai ca giữ nguyên frontier. Các ca cùng timestamp, chuyển
nội bộ và phí ngoại tệ có hồi quy ở bộ reducer chung.
[Hợp đồng fixed facts](oma/bar1m_resolution_plan_schema.md)

Core direct và core xây từ sdist trùng hash `9530836c`. Cả ba
vai trò source, direct và rebuilt đạt cùng 1.752 ID, gồm valuation
V1/V2, Action FX, scorer WFO, public Q121 và corrective exit.
Native, checkpoint writer và workflow giữ cùng byte. Hồ sơ giữ
1.173 ca Native Event và rollback của `7ff1891` ở tuple gốc, cùng
các kiểm cold restore mới trên `9d86f30`.
[Biên nhận bản dựng và hồi quy](convergence-stream-capital-receipt.json)

Q121 chạy năm account public trên bộ cài của `ea2ca92`, kiểm
35 bản ghi và bắt 10 đối chứng sai lệch. Các proof gắn T03/E121-03,
hạn chót TWAP T40 và CAU-04 nhận fill tại 12 sau mốc kinh tế 10.
Đã đối chiếu hash của năm manifest, 310 ID, 734 trường và 96 work
package. ACC-09 và ACC-12 còn phần nghiệm thu theo clause và owner.
R05 giữ `INCONCLUSIVE` với yêu cầu comparator đã ghi trong guide.
[Biên nhận Q121](convergence-stream-capital-receipt.json)

RI kiểm thêm 43 ID trên core của `ea2ca92`. Hai ca A04 gồm một
control ghi nhận và một oracle tổng hợp. Sáu ca kiểm provider và
concurrency, 35 ca kiểm dossier và transport. Lượt đầu dừng khi
bộ đo scratch gặp lock file vừa bị xóa. Log được giữ và danh sách
ca giữ nguyên khi chạy lại. V11-01 được đối chiếu lại trên cặp
wheel và sdist cuối, gồm 29 module, 47 symbol và mapping 40 ID.
Cả 29 signoff cuối, custody và bằng chứng signed Original giữ
điều kiện trong sổ. [Biên nhận RI và đối chiếu signoff](convergence-stream-capital-receipt.json)

### Native Event và restore trên checkout `7bc94cb`

Hai bộ cài offline dùng core `9530836c` và native ELF
`86c16a4`. CI inputs và runtime của checkout khớp nguồn
`9d86f30`, với hồi quy 1.752 ID trên từng vai trò đã ghi.
Lượt mới đạt 1.173/1.173 Native Event theo 33 shard, gồm 30 ca
P0. Closure trên backend Rust đạt 17 ca. Hai Rust smoke đạt ở
25.000 bar. Cổng score trên 1.000 bar × 25 giữ cùng final equity,
score 2,43 giây và 222,37 MiB RSS, audit 3,56 giây và 224,02 MiB
RSS. Các kết quả ở CPython 3.12 Linux.
[Biên nhận Native Event local](convergence-current-native-owner-receipt.json)

Cả 14 lệnh restore/rollback chạy lại trên hai bộ cài mới và
cặp rollback đã ghim. Mỗi wheel hiện tại khôi phục 16 packet Q121
và một OMA seeded. Rebuilt kiểm slot mới và từ chối legacy root.
Cặp `/147` đọc lại bốn packet rollback. Hai lỗi chuẩn bị harness
được lưu trước khi chạy lại. Lượt cài đầu thiếu import phục vụ
kiểm hash. Driver restore cần tạo đúng thư mục đích đã khai báo.
[Biên nhận exact restore và cleanup](convergence-current-native-owner-receipt.json)

Q121 thêm bốn ca public cho `I72-02` và `API-14` trên core
đã cài. Với khoản nạp 50, hai path giữ TWR −26,99163049% và
tương quan theo đúng nguồn. Chuỗi hằng và Sharpe không phương
sai trả null với 64 quan sát. Đọc lại 22 bản ghi và bắt bốn đối
chứng sai lệch. R05 giữ `INCONCLUSIVE`. Bộ đối chứng 84 lượt
gọi đã giữ parity đầu ra nhưng thiếu bộ đếm native trên toàn
workload. Ngoại lệ local hiện có vẫn theo điều kiện đã ghi.
[Biên nhận Q121 và R05](convergence-current-native-owner-receipt.json)

OMA thêm bốn ca END-06/08 trong phạm vi fixture đã đăng ký.
Một account native khớp lệnh spot, ghi posting và định giá vị thế
giữ sẵn theo mark độc lập. Hai chế độ feedback giữ cùng callback
prefix trước công bố. Fill ghi tại clock kinh tế, client nhận
report sau 20 ns trong fixture. Mark stale ở phút một, sẵn sàng
ở phút hai với NAV 19.990, rồi stale ở terminal 100 ns sau phút
hai. Hai nhánh có volume và zero volume giữ cùng NAV tại grid
thứ hai. Parent signal, index, FX và debt mới thuộc phần kiểm
quyền và vai trò dữ liệu. Full BAR1M còn cần producer nối parent
signal, intraminute path, risk và feedback trên đường public.
[Biên nhận cùng tài khoản và clock](convergence-current-native-owner-receipt.json)

### Clock của bar close và đối soát cash theo owner

Q121 sở hữu admission và thanh khoản native. OMA sở hữu phạm vi
clock và feedback của mô phỏng. RI đọc tiền và membership theo
outcome owner. Ba tip bàn giao vẫn ở `95d4679`, `3000958` và
`26aaa56`. Kiểm overlap theo file, symbol và hợp đồng trước khi
sửa trên nhánh hội tụ. Giữ thứ tự Q121 → OMA → RI/APF.

**PASS_SCOPED · Bar close.** `native_financial_module` chặn
`bar_conditional` với `available_at` khác `economic_at` trước
khi gọi native. Bốn tổ hợp route và envelope tái hiện vấn đề
trước bản sửa. Hai bar liền nhau có client receipt đến sau
close vẫn khớp 2 lot tại 100 và 3 lot tại 101, ở clock 10/20.
Report tới client ở 17/27 và lệnh mới chỉ dùng capacity của bar
thứ hai. 366 ca source đạt cùng native ELF đã ghim. Lượt đầu có
một lỗi oracle fixture vì cột thứ ba của view là `available_at`.
Giữ log cũ, sửa expected theo schema và chạy lại đối chứng.
Request mới và append V2 đi qua gate. Restore kiểm root đã cấp.
Khả năng xác minh lại clock của suffix trong packet V2 cũ còn
mở cho phiên bản producer hỗ trợ hai clock. Full BAR1M và path nội phút
giữ gate riêng.
[Hướng dẫn thanh khoản native](q121-09/usage.md)

Phần hai clock còn mở nằm ở parser Rust, hàng `BarFact` và
checkpoint codec. Q121 sở hữu phiên bản giữ đủ clock dưới
matching. OMA sở hữu source binding từ minute plan và hợp đồng
parent signal/path. Exit cần bar liền nhau với availability
lệch close, kiểm eligibility của lệnh đến giữa hai mốc, giữ
freshness và đọc lại packet qua codec đã ghim. Sau đó mới dùng
path nội phút và feedback trên cùng owner để kiểm full BAR1M.

**PASS_SCOPED · Q121 shared scenario margin.** `I72-16` và phần
shared scenario của `A121-19` có ba tài khoản mô phỏng cùng
tổng vốn. Tài khoản chung có 50.000 quote counts và NAV 5, khớp
hai chân đối ứng với vị thế +1/−1 và matched units 1. Hai tài
khoản tách riêng có 25.000 counts, NAV 2,5 mỗi tài khoản và đều
bị `ATOMIC_FINAL_RISK_SHORTFALL_WORSENED`. Chúng giữ nguyên cash,
không tạo fill hoặc posting. Lượt đầu harness yêu cầu metadata
V1 trên route legacy. Giữ FAIL, khôi phục phép kiểm từ capture
của tài khoản chung và chạy đúng hai tài khoản còn lại. Q121/APF
còn mapping cash giữa các sleeve và ledger authority cho
`A121-21`. R05 giữ `INCONCLUSIVE`.

**PASS_SCOPED · OMA active gross risk.** Bốn ca trên cùng nguồn
hai phút đã ghim và hai chế độ feedback kiểm lệnh mua +1 lot.
Mark đến muộn khiến native từ chối, giữ +1 và cash 20.000, với
zero fee, reserve và posting. Mark đúng hạn ghi reserve phí 1,
fill +1 ở phút hai, report sau 20 ns, cash 19.999 và vị thế +2
giá vốn 100. Mark 90 cho NAV 19.979. Phép thử giữ prefix trước
khi báo cáo đến và dùng chung một ledger. Full BAR1M cần thêm
đường giá nội phút, parent signal và clock đầy đủ. Liquidation
cần phép thử và scope riêng theo sổ.

**PASS_SCOPED · RI Quick cash và archive.** `421f9f7` nhận
`original_stream_requests` cho V2 owned-spot đã finalize. Từng
request phải khớp đúng thứ tự admission của native. V1 tiếp tục
đọc theo hợp đồng hiện hành. Reader từ chối tham số chuỗi trên V1,
request sai nguồn, chuỗi thiếu hoặc đảo thứ tự, stream đang mở
và công bố sớm. Trên hai package 91/92, sổ native
ghi bốn fill, bốn fee và quote cash 1.996. Tại cutoff 21, giao
dịch cuối đã posting vật lý và Quick giữ package 92 mở tới
receipt 24. Hai kết quả đóng là +18/−22. Append liền và cold
restore từ packet cho cùng sự kiện kinh tế với execution identity
riêng. Quick đọc kết quả đã giữ và kiểm publication cutoff trên
archive mở lại từ đĩa, gồm case package bị giới hạn cash. Lượt
hồi quy tập trung đạt 15 ca. Hai lượt harness thăm dò exit 1 được
giữ cùng các kết quả theo vai trò. Lượt đầu so sai loại lỗi của
request parser. Lượt sau đòi đồng nhất execution identity giữa
owner gốc và owner được restore. Phạm vi này là owned-spot mô
phỏng. Hồ sơ signed actual cash, Original và 29 signoff vẫn theo
sổ RI.

Checkout `421f9f7` dựng offline hai core wheel trùng byte
và cùng native ELF. Cả source, direct và rebuilt đạt cùng 2.141
ID. Hai lượt cài độc lập kiểm 843 member, nguồn import và API 0.4.
Cặp core mới đã qua restore và rollback trên 14 lệnh. Mỗi
vai trò direct và rebuilt đọc lại 16 packet Q121 và một OMA
seeded. Rebuilt kiểm slot và legacy-root refusal. Cặp `/147` đọc bốn packet rollback tương thích đã ghim. Rà
độc lập xác nhận gate bar, scope Quick và ABI inputs.
Cleanup đóng các lượt đúng inventory, giữ fixture, log và exact
artifact. Lượt package thu hồi 150.966.272 byte quan sát được.
[Biên nhận exact artifact, restore và owner](convergence-bar-ingress-owner-receipt.json)

### Guard clock V1 ở native admission và checkpoint

**PASS_SCOPED · Native clock.** Trên cặp wheel cũ của lượt 028, bar đóng ở 10,
sẵn sàng ở 16, đến client ở 17. Lệnh GTC đến ở 12 vẫn khớp 2 lot
ở 16 từ bar đã đóng. Lượt đối chiếu dùng core cũ và ELF mới
`94a554741876` xác nhận bốn từ chối
tại replay trực tiếp, root V2, append V2 và restore packet có
suffix sai clock. Khi từ chối append, native giữ nguyên state.
Append hợp lệ tiếp theo và hai packet hợp lệ từ wheel cũ vẫn chạy.
Đối chứng cùng clock khớp ở 10 và báo client ở 17. Native kiểm lại
cả suffix đã lưu, giữ codec V1/V2 và descriptor API 0.4.
[Usage thanh khoản và checkpoint](q121-09/usage.md)

**PASS_SCOPED · Q121.** `ATM-02` đối chiếu đúng node FOK 6 lot
khi depth 5, giữ NAV 20.000, với 0 fill, 0 reserve và 0 lot tiêu thụ.
`HDA-09` kiểm hai cutoff 23/25 với residual vật lý cùng 0,5 BASE,
actor biết 1/0,5, projected 0. Cả hai vẫn có một hedge attempt.
`ATM-04` giữ đúng matched 2/5, còn 3, hai chân +4/−6 trên modeled
RFQ và modeled native spread. Posting do cùng native ledger ghi.
Phạm vi venue thực, phân bổ signed shared sleeve và R05 tiếp tục
theo sổ.

**PASS_SCOPED · RI.** `V11-01` bind lại 31 thao tác, 40 hàng,
29 module và 47 symbol. Map nguồn đã ghim core và native ELF mới. `V11-16` có cùng một account mô phỏng theo
năm cutoff trên hai bộ cài. Vị thế lần lượt là 10, 20, 10, 10, 10.
Ba mẫu eligible cho IM/MM 200/50, 400/100 và 200/50. Hai mẫu stale
giữ margin unavailable. 400/100 là cực đại trên các mẫu đủ điều
kiện. Đã đối chiếu đủ 12 ca Dynamic Grid trên artifact. Lượt đầu
chưa yêu cầu trường committed risk của stream. Lượt sau dùng
capability hiện có với cùng lệnh, cash, mark và tuổi mark. Original,
signed actual và 29 signoff giữ theo hồ sơ authority.

Runtime `312f15e` dùng hai core wheel đã ghim, kiểm 843 member và
API 0.4 với native rebuild offline. Source và hai wheel đạt cùng
2.153 ID. Native Event đạt đủ 1.173 ID, gồm 30 P0, thêm 17 closure
explicit Rust, hai Rust smoke và score/RSS qua cổng local.
Rustfmt và Clippy strict đạt. Workspace Rust đạt 1.855, 12 ignored.
Lượt đầu thiếu NumPy và pandas ở embedded CPython. Đã giữ FAIL và
chạy lại cùng source sau khi ghim đường import từ venv. Cả 14
lệnh restore/rollback đạt, mỗi vai trò đọc 16 packet Q121 và OMA
seeded. Rebuilt kiểm slot và legacy root. Cặp `/147` khôi phục
bốn packet tương thích. Review độc lập xác nhận cả intake và decode.
Cleanup package thu hồi 109.973.504 byte, giữ exact artifacts, log,
fixture và Cargo target hiện tại 884.686.848 byte cho build offline.
[Biên nhận native, owner và cleanup](convergence-native-bar-clock-receipt.json)

Clock của suffix cũ đã có guard. Full BAR1M vẫn cần phiên bản nối
close, availability, receipt, intraminute path, effective cancel/amend
và feedback trên một owner. Chốt tác động tại cùng timestamp và kiểm
ngăn phản hồi sớm từ thay đổi account khi bar chưa tới client. Gate
exact venue, WFO đại diện và comparator theo hồ sơ OMA.

### Biên nhận artifact CI và readback archive

Commit công cụ `84dbc13` giữ nguyên source sản phẩm và native ELF của
runtime `312f15e`. Ba tip bàn giao được đối chiếu lại ở `95d4679`,
`3000958` và `26aaa56`. Q121/APF sở hữu snapshot tiền và FX.
RI giữ quyền và identity khi đọc archive. OMA giữ chính sách clock và
feedback. Workflow chỉ giữ bằng chứng của đúng các artifact đã qua kiểm.

**PASS local · CI.** Action cũ vẫn tạo manifest cùng tên khi đổi bytes
của core wheel, sdist hoặc native wheel sau bước kiểm. Nó cũng nhận
receipt ELF lệch và receipt thiếu hoặc sai hash native staged. Bản sửa
đối chiếu đúng role, tên và SHA-256 với staged receipt và native
identity trước khi tạo `SHA256SUMS`. Native Gate chuyển hash đã xác minh
qua `GITHUB_ENV` cho các bước tiếp theo. Chạy shell của action offline
trên hai layout đúng và sáu layout có sai lệch. Hai layout đúng tạo
manifest kiểm lại được. Sáu ca sai đều dừng trước manifest. Bộ 18 test
công cụ đạt. Lượt đầu giữ log test fixture còn cố định native 0.4.3.
Fixture hiện đọc phiên bản từ khai báo của package.

**PASS_SCOPED · Q121 API-06.** Hai bảng `economic_path` và `fx` của
cùng snapshot có hash và độ dài prefix riêng. Append vào từng bảng
giữ nội dung snapshot và báo cáo. Kết quả theo USD giữ 100, 125,
156,25, với lợi suất 25% mỗi kỳ và 56,25% toàn kỳ. Watermark ngày 20
và công bố ngày 30 được kiểm riêng. Sửa cùng độ dài một trong hai
prefix, đổi commit hay append trên archive `COMMITTED` đều bị từ chối.
Bốn lần chuẩn hóa mới đạt qua public route, zero native import và
replay. Phạm vi này bao phủ hai bảng trong một snapshot đã niêm phong.

**PASS_SCOPED · RI Quick.** Native V2 phục hồi đoạn đã checkpoint tại
21 và chốt cửa sổ 24 trên fixture `/132`. Một tiến trình mới chỉ cài
core đọc directory account và inventory đã niêm phong. Hai số tiền có
dấu là +18/−22, wallet 1.996 quote counts, bốn fill và bốn fee. Sale
ghi sổ tại 21, client nhận tại 24, inventory công bố tại 25. Đọc lại
giữ nguyên identity với zero native import, mô phỏng hoặc chuẩn hóa.
Công bố sớm, thu hồi quyền và lệch digest bị từ chối trước khi đọc
population. Bản sao sửa cùng kích thước bị chặn khi kiểm hash. Đây là
bằng chứng mô phỏng. Hồ sơ Original và chữ ký 29 mục giữ các cổng đã
đăng ký.

**FAIL · OMA CLK-03, CLK-07 và INT-10.** Hai chế độ feedback cùng
lộ kết quả phụ thuộc fill ở `close + 3 ns`, trước receipt tại
`close + 20 ns`. Lệnh 20 tới native ở `close + 2 ns`. Ca có volume
trả ACK và chiếu −5 lot khả dụng, 5 lot reserve, còn ca zero-volume
trả `INSUFFICIENT_NATIVE_CURRENCY` và số dư 0. Fill và cash cuối kỳ
khớp oracle. Kết quả vẫn FAIL về prefix của client và là điều kiện kỹ
thuật trước CI. Không thay trace hiện tại bằng terminal PASS.

Exit sửa lỗi phải ràng buộc thời điểm công bố theo dependency của
tài khoản và tài nguyên. Cả nhánh có fill và nhánh zero-volume cần
cùng một frontier cho ACK/reject phụ thuộc state. Giữ timer độc lập
và kiểm tra shape thuần túy theo clock riêng. Sau sửa, dùng lại bốn
lane A047 để so prefix trước receipt, thứ tự fill và ACK/reject khi
cùng tới client, accounting cuối kỳ, cùng warm append và cold restore
khi còn feedback chờ. Mở rộng kiểm sang hai symbol dùng chung tài
nguyên và một tài khoản độc lập để xác nhận scope. Đây là phần của
BAR1M. Producer intraminute đầy đủ và authority venue, WFO đại diện,
Nautilus và signed cash tiếp tục theo sổ.

Các lượt offline dùng một worker. Đã giữ fixture, artifact, log,
harness lỗi và trace nguyên gốc. Lượt công cụ CI thu hồi 170.823.680
byte. CI từ xa có 0 lượt trong vòng này.
[Biên nhận CI, archive và trace OMA](convergence-ci-custody-archive-receipt.json)

### Công bố feedback BAR1M, kiểm hồi quy ba nhánh và quay lui

Mục tiêu của lượt này là đóng lỗi A047 cho lệnh mô phỏng thông thường
trên BAR đã đóng. A047 đã ghi nhận cùng lệnh tại close + 2 ns trả ACK
hoặc reject tại close + 3 ns, trong khi receipt của bar và fill đến
close + 20 ns. A051 ghim các tài khoản có khả năng chịu tác động trước
khi đọc kết quả khớp, kể cả ca khối lượng 0. Mốc theo từng tài khoản
và symbol được dựng lại từ biên nhận native trong checkpoint. Fill,
lệnh đến và giữ tiền vẫn được ghi theo clock kinh tế và availability
của từng sự kiện.

A055 kiểm tám đường endpoint, bốn cặp warm append/cold restore và
checkpoint tại callback đầu tiên của cả hai chính sách. Với
`SEQUENTIAL_FEEDBACK`, client đọc fill +10 trước, rồi đọc 5 khả dụng
và 5 giữ cho ACK phụ thuộc ở cùng timestamp. `SEALED_BATCH_FEEDBACK`
trả hai kết quả và số dư cuối batch cùng một lượt. Reject ở ca
khối lượng 0 cũng đến close + 20 ns. Tài khoản độc lập giữ ACK tại
close + 3 ns. Các ca đặt trùng ID qua tài khoản khác dùng phạm vi
của lệnh gốc. Việc đối chiếu quote kiểm riêng 19.000 khả dụng và
500 giữ cho phần lệnh mua còn lại sau fill 5 lot.

ELF mới khôi phục packet lịch sử trước bar. Nó từ chối tám packet
tiền nhiệm tại close + 2/+3 ns và packet lịch sử `same-close` đã có
ACK tại 14 trước receipt 17. Các bản checkpoint cũ đã dispatch bar
receipt muộn cần provenance mới để được khôi phục trên ứng viên.
A056 đã cài lại cặp A043 và chạy tiếp packet `prefix-only` đúng phiên
bản. Hai callback 14/17, fill một lot, số dư 19.700 khả dụng và 200
giữ, danh sách posting và input identity khớp biên nhận đã ghim.

| Phạm vi | Kết quả trên ELF A051 | Điều kiện còn mở |
| --- | --- | --- |
| Q121 R121-11 | Hai account dùng lịch khác nhau cho NAV 1.085/1.175, số fill 1/0 và khoản lãi phải trả 5 tại clock 25. 17 snapshot và bốn quyết định đến cutoff 28 trùng nhau. | 16.7–16.8 giữ các điều khoản ngoài tuple này. R05 giữ `INCONCLUSIVE` đến comparator có counters cùng work hoặc disposition đúng guide. |
| RI ALC-05 | Direct và sdist-built khớp bảy origin của cặp cùng vốn cap 2/1. Warm và cold từ 23 đến 25 giữ hai fill gốc và 0 fill suffix. Origin 32 đã expiry ở native tại 23, actor còn chờ receipt 26. | Original, signed cash/FX, membership có thẩm quyền và 29 signoff giữ theo sổ. RI-F giữ 0 first look. |
| OMA CLK-03/CLK-07/INT-10 | `PASS_SCOPED` cho witness A047 của lệnh thông thường, hai symbol dùng chung tài nguyên và tài khoản độc lập. | Full BAR1M còn producer intraminute, declared business response, dòng vốn signed, WFO đại diện, Nautilus, Original và provenance venue/account theo 23 ID. |
| Hội tụ | Rustfmt và Clippy strict đạt. Rust chạy 1.857 ca, 12 ca ignored. Hai vai trò CORE đi cùng native ELF mới, mỗi vai trò đạt 2.163 ca và khớp descriptor ABI 0.4 của A043. | Hai workflow được giữ ở cổng E với đúng SHA và CPython 3.11–3.13. |

A050 giữ biên nhận harness đọc sai trường audit. A054 giữ trace
cho oracle quote sai bucket. A055 dùng cùng tape với literal giữ tiền
đã sửa. Lượt Clippy đầu và lượt Rust dừng khi phát hiện lệch warm/cold
được lưu riêng. Lượt cuối xác minh diff tài chính theo ba handoff
`95d4679`, `3000958`, `26aaa56`. Cleanup giữ wheel, checkpoint, log,
oracle và một Cargo target hiện hành.
A051 thu hồi 98.000.896 byte quan sát được từ staging của hai vai trò. A057 dừng ở handshake trước khi tạo account cho ca declared cancel. Bốn lỗi thiếu capability được giữ riêng và chưa có kết luận runtime cho ca đó.

[Biên nhận theo SHA và cleanup](convergence-bar-publication-receipt.json)

### Phản hồi BAR khai báo và nghiệm thu trên 9015f88

A061 giữ phản hồi từ chối hủy ở client đến `close + 20 ns` cho cả
`SEQUENTIAL_FEEDBACK` và `SEALED_BATCH_FEEDBACK`. Cả hai tape giữ hiệu lực
native tại `+4 ns`, clock nhận khai báo tại `+5 ns` và cùng NAV 20.000 như
oracle A059. Số fill, reserve, cash và thứ tự công bố đều được đối chiếu.
A062 mở lại bốn packet A051 trước hiệu lực và bốn packet A060 có phản hồi
đang chờ, đồng thời từ chối tám packet A051 đã ghi phản hồi sớm.

| Phạm vi | Bằng chứng trên artifact A060 | Điều kiện còn mở |
| --- | --- | --- |
| Q121 W04 và W03/P3 | Hai vai trò đạt 105 ca danh sách tám issue và 10 ca Carry score/compact/audit cùng ví dụ APF/U08. | 16.7–16.8 cần đối chiếu các clause còn lại với artifact cuối. R05 giữ `INCONCLUSIVE` theo ngoại lệ local có điều kiện vì comparator còn thiếu bộ đếm công việc thực thi. |
| RI V11-16 và archive | Hai vai trò đủ năm cutoff, 12 Dynamic Grid và một ca correction qua hai lần detached restore. Ba ca archive được chạy trong tiến trình source-only có guard native import. | Signed cash/FX, membership có thẩm quyền, hồ sơ Original, phạm vi dossier/CLI và 29 signoff giữ theo sổ owner. |
| OMA BAR1M | A061/A062 đạt phạm vi declared cancel rejection. A064 tái hiện lỗi chụp checkpoint lần hai sau khi tiếp tục đúng từ cả bốn packet cũ hợp lệ. A069 tái hiện lỗi terminal tại `+4 ns` ở cả hai chính sách khi lệnh đã khớp hết. Nhánh còn lệnh sống giải phóng 1.000 quote tại `+4 ns` và client nhận hủy tại `+20 ns`. | Native checkpoint owner sửa lại khả năng chụp sau migration. Owner OMA và Q121 chốt quy tắc ghi sổ giữa hiệu lực và công bố khi khai báo `cancel_accepted` mâu thuẫn với kết quả native. Full BAR1M và 23 ID giữ phạm vi hiện hành. |
| Hội tụ local | Rustfmt, Clippy strict và 1.857 ca Rust đạt. Cả hai vai trò CPython 3.12 xác minh cùng descriptor ABI 0.4. Direct chạy tách nhóm đủ 2.264 ca. | Hai lượt hồi quy nguyên khối đều chạm timeout trước JUnit và được giữ. Rebuilt cần chạy lại danh sách ảnh hưởng trên ứng viên kế tiếp. |

A068 giữ nguyên lỗi của harness khi đọc ô số dư base vắng mặt. A069
kiểm lại cách biểu diễn số dư 0 và xác nhận độc lập lỗi native. Các lượt
A061–A069 đã dọn scratch tương ứng sau xác minh tiến trình. Hai bản cài
A060 được giữ theo xét duyệt tự động vì các lượt nghiệm thu còn tham chiếu.
[Biên nhận theo SHA và cleanup](convergence-declared-bar-response-receipt.json)

### Khôi phục nối tiếp trên 202c0b6

A070 nâng marker BAR V1 đã được xác thực trong bản sao khi restore,
giữ ID, nguồn, cause, tài khoản và clock. A064 chụp lại được bốn
checkpoint sau hiệu lực `+4 ns` rồi mở trong tiến trình mới. Warm và
cold đồng nhất về cash, fill, phản hồi và trace. A074 mở tiếp bốn
packet cũ hợp lệ và đối chiếu đúng tám lỗi từ chối packet cũ đã ghi
phản hồi quá sớm.

| Phạm vi | Kết quả trên A070 | Điều kiện còn mở |
| --- | --- | --- |
| OMA BAR1M | Bốn ca re-checkpoint warm/cold và 12 đối chứng packet cũ đạt. | A069 còn quyết định về hành vi ledger giữa `+4 ns` và `+20 ns` khi `cancel_accepted` mâu thuẫn với kết quả native. A071 mới có harness; full BAR1M và dữ liệu của 23 ID còn theo sổ owner. |
| RI | Hai bản cài mở lại checkpoint A048, giữ bốn fill kế thừa, phát sinh 0 fill. Reader core-only mở cả hai archive, đối chiếu cutoff và dòng tiền có dấu `+18/−22` của fixture. | Original, signed cash/FX thực, membership, quyền RI-F và 29 signoff giữ gate riêng. |
| Q121 | I03/I04 gọi native bốn lần trên hai vai trò, đúng tám fill và giữ lineage qua JSONL/Parquet. | Bằng chứng P0/EXM06 áp dụng cho fixture đã đăng ký. 16.7–16.8 còn các clause đã liệt kê và R05 `INCONCLUSIVE`. |
| Hội tụ | Rustfmt, Clippy strict và 1.857 Rust đạt. CPython 3.12 đạt 2.264 cùng ID trên source, direct và sdist-built. 68 ca durable của mỗi vai trò cài nằm trong số 2.264 đó. | Scope kỹ thuật và dữ liệu còn mở được ghi theo owner; matrix CI CPython 3.11–3.13 ở mục E. |

Lượt giám sát dung lượng đầu của A070 dừng khi `du` trả mã lỗi
trong lúc Cargo chạy. Log và trạng thái ngắt được giữ riêng. Lượt
sau đã hoàn tất Rust và kiểm tra artifact. Cleanup sau A075 giữ
cả hai bản cài đang dùng, Cargo target, wheel, dữ liệu và log.
Cleanup đối chiếu lại 2.713 hash và thu hồi 16.244.736 byte quan sát được.
[Biên nhận A070](convergence-bar-durable-migration-receipt.json)

### Đọc lại checkpoint, rollback và danh sách RI trên 202c0b6

- **Q121 và OMA.** 13 lệnh đọc trên đúng ELF xác minh 16 packet
  Q121 `/141–148` và một packet OMA seeded ở mỗi vai trò. Bản
  sdist-built đọc thêm checkpoint slot mới và từ chối root cũ đúng
  lỗi. Bốn packet rollback `/147` kế thừa cùng cặp tiền nhiệm.
  A076 giữ một lỗi so hash của harness. JSON seeded chỉ đổi trường
  ELF. A079 kiểm cả JSON và hash gốc riêng, xác nhận sáu kết quả
  direct, rồi chạy bảy lệnh còn lại.
- **Rollback BAR.** Bốn packet mới của A070 được đọc trong tiến
  trình cài wheel A060 mới. Tiếp tục giữ nguyên prefix `+4 ns`,
  fill, cash, reserve, trace và phản hồi `+20 ns` theo oracle A064.
- **RI.** Ghép đúng ID của 501 ca trên mỗi vai trò gồm sáu từ
  A075, 32 từ A078 và 463 từ A081. 130 ca archive nguồn chạy trong
  tiến trình cô lập. A078 kiểm native signed cash, funding, currency
  và membership trên fixture đã cấp. Original, cash/FX thực và 29
  owner signoff vẫn mở.

A076–A081 giữ raw log, JUnit, fixture và biên nhận âm. Cleanup dọn
các scratch đã xét quyền và giữ hai site A070. Tất cả lượt đo chạy
tuần tự, còn xác minh nguồn, case ID và biên nhận triển khai song song.
[Biên nhận 18 hash](convergence-current-restore-ri-roster-receipt.json)

### Khép A069 trên 74afa05 theo phạm vi modeled BAR

Q121 giữ failure native tại hiệu lực `+4 ns` khi khai báo hủy
mâu thuẫn với fill đã commit của đúng order và revision. OMA giữ
cùng tiền tố client đến `+19 ns` rồi trả `InvalidInput` tại
`+20 ns` với partial ledger và cấm retry. Nhánh lệnh còn sống
hoàn đúng 1.000 quote tại `+4 ns`; client nhận `Canceled` tại
`+20 ns`. A071 khớp cả bốn cặp warm/cold trên hai chính sách.

| Phép kiểm | Kết quả trên artifact A090 |
| --- | --- |
| A083 · Dừng ledger | Nhánh đối chứng ghi khoản nạp thử 17 quote tại `+10 ns`. Nhánh terminal giữ 19.000 quote và 10 base đến công bố, không ghi khoản nạp. Timer `+19 ns` giữ đúng clock. Hai ca đã nhận BAR trước effect trả lỗi ngay tại `+4 ns`. |
| A086 · Hai BAR | Giữ receipt đủ điều kiện của fill và local reject tại `+20 ns`, timer `+39 ns`, lỗi tại `+40 ns`. Nhánh lệnh còn sống nhận `Canceled` tại `+40 ns`. Bốn packet warm/cold khớp. |
| A089 · Finalization và RI | Hai nhánh cùng từ chối finalize ở `+4/+19 ns` theo lịch công bố. Stream vẫn append, warm/cold và một lần chạy qua endpoint giữ clock đúng. Hai bản cài đều đạt 12 ID native receipt và RI cash/archive. |
| A091 · Tiền nhiệm | A060 đọc packet khỏe trước effect và trả lỗi typed về owner/input lineage cho packet pending mới. Root và generation giữ nguyên, 0 advance/callback. A087 ghi đúng lỗi native và dừng vì harness đòi chuỗi khác. |
| A084 · Decoder | Từ chối tám packet đã tính lại checksum với failure ID, frontier, trạng thái poison/uncertain hoặc node feedback sai. Packet gốc giữ ledger và trả lỗi đúng tại công bố. |
| A093 · Checkpoint đóng băng | Chạy lại 13 lệnh trên đúng ELF A090. Mỗi bản cài đọc đủ 16 packet Q121 `/141–148` và một packet OMA seeded. Sdist-built đọc thêm packet slot mới và từ chối root cũ theo lỗi đã ghim. Bốn ca rollback `/147` giữ bằng chứng đúng cặp tiền nhiệm. |
| A088 · Hồi quy | 2.264 ID khớp trên source, direct và sdist-built, cùng ELF CPython 3.12. Mỗi vai trò chạy lại đủ 68 ID từ roster durable trước đó. |
| A090 · Rust và package | Rustfmt và Clippy strict đạt. Rust có 1.858 ca đạt, 12 ignored. Native build offline. Hai vai trò core cài cùng ELF và xác minh Native Event API 0.4, core ABI 0.5. A092 đạt chín kiểm tra source/API tại local. |

A069 đạt ở modeled BAR với hai policy đã khai báo. Riêng full BAR1M,
producer/intraminute, venue exact, Original, representative WFO,
Nautilus và signed cash theo 23 ID và 10 nhóm owner vẫn mở.
RI Quick giữ admission dựa trên finalize và scope account của
fixture. Đường episode tổng quát trên profile một currency còn
cần witness riêng nếu đưa vào chứng nhận. Các điều kiện Q121
16.7–16.8, R05 và 29 signoff tiếp tục theo bảng dưới đây.

Các lượt đo dùng một worker. Raw log, JUnit, packet gốc, fixture
và hai bản cài giữ theo hash. Scratch đã qua review được dọn
theo từng lane. Đợt này dùng hồ sơ local CPython 3.12. Ba agent đối chiếu độc lập chéo bằng chứng OMA, RI và Q121 theo exact ELF và JUnit.
[Biên nhận A069 và hồi quy](convergence-declared-terminal-finalization-receipt.json)

### Đối chiếu điều khoản Q121 và V11-01 RI trên 74afa05

A097 buộc năm manifest gốc và chín tham chiếu kế tiếp vào source,
core wheel, sdist, wheel dựng lại và native ELF. Giữ nguyên 310 ID,
734 trường, 96 work package và 179 nhóm cần đối chiếu. Mỗi trường
có pointer và trạng thái gốc. Chứng cứ mới được ghi theo phạm vi
quan sát, với JUnit của từng vai trò và oracle hoặc điều kiện áp dụng.

| Điều khoản | Bằng chứng hiện hành và giới hạn |
| --- | --- |
| ACC-01 | Đã kiểm xong hash, ID, scope và liên kết artifact của năm manifest. Các trạng thái template và phạm vi cần authority được giữ theo sổ gốc. |
| ACC-02, ACC-03, ECO-08 | Bộ Mini L2 từ chối đủ 10 mutation, thiếu depth và suy đoán queue. Loader từ chối hai chế độ non-flat khi chưa có quyền thực thi. Những ca này chỉ bao phủ data admission. |
| T03, T40, CAU-03, CAU-04 | Ghim các ca 0,06/0,10, multiplier, TWAP thiếu ở deadline, BAR đóng và callback thấy fill tại receipt. Các liên kết giữ giới hạn fixture, gồm phần native algorithm và lịch HTF rộng hơn. |
| ACC-05, ACC-09 | Ghim 16 packet Q121 mỗi wheel và warm/cold A071 theo đúng artifact. Các witness công khai có oracle cụ thể. ACC-09 tổng thể vẫn cần per-clause cho các hàng mandatory còn lại. |
| ACC-12, R05 và R07 | Ma trận giữ riêng conformance, observed integration và calibration. Chữ ký scope, R05 same-work và phần áp dụng RC01–RC12 vẫn theo sổ owner. |

Năm hàm test khớp AST gốc qua hai diff chỉ thêm test. Mười tám ID
trong từng vai trò là các ID đã chạy trong A088 và được nối lại
với từng phạm vi. Lượt đầu của trình đọc A097 dùng khóa path tương
đối với danh sách đã ghim path tuyệt đối. Giữ log dừng và đọc lại
hai lượt trên đúng khóa với JSON trùng byte.
[Field register và manifest receipts](q121-16/convergence_current_field_join.json)

A096 xác minh RI:V11-01 theo đúng guide, gồm 31 operations ứng với
40 alias, 29 module và 47 định nghĩa gốc. Hai module Quick bổ sung
có năm định nghĩa riêng. Source, direct, sdist-built và sdist giữ
cùng bytes cho các module. Cả ba vai trò A088 có chín ID V11-01 và
12 ID Dynamic Grid đã chạy. Chứng nhận migration/Original, owner
adoption và 29 signoff tiếp tục theo bảng dưới.
[Biên nhận V11-01](ri/convergence-v11-01-readback-receipt.json)

### RC07 và RC12 audit hữu hạn trên 74afa05

A094 chạy 78 lượt audit intrabar qua wheel direct trên ELF A090.
Gồm ba đối chứng fresh, 72 lượt trên cùng owner/cache, ba lượt
phục hồi sau release. Cặp sdist-built được đối chiếu wheel, ABI,
ELF và từng thành phần cài đặt. Giữ ba lỗi chủ động sau native
dispatch và mọi packet gốc. Cold readback đối chiếu 390 bước
scorer gồm mốc mở đầu, 130 lệnh và 156 fill. Oracle bắt 234
mutation và đọc lại với 0 lần gọi tài chính mới.

RSS tại lượt audit 32, 48 và 64 cùng 186.736.640 byte. FD giữ 6,
một thread, 0 tiến trình con, và 24 tham chiếu input được giải
phóng khi release. Cleanup kiểm 3.190 hash và thu hồi 24.576 byte,
6 inode. Một agent độc lập đối chiếu raw receipts theo exact tuple.
RC07 và nhánh RC12 tương ứng đạt phạm vi owner audit hữu hạn.
R07 còn các scope khác. R05 giữ `INCONCLUSIVE` và cần comparator
cùng work có bộ đếm gốc hoặc disposition hợp lệ.
[Biên nhận tài nguyên hiện hành](q121-16/convergence_current_resource_receipt.json)

### Ranh giới báo cáo episode trên BAR mô phỏng

A098 chạy sáu ca V2 mỗi vai trò cài đặt trên ELF A090, gồm hai
chính sách feedback với lệnh đã khớp hết, lệnh còn sống và
phiên lành. Engine giữ fill, phí và cash. Hai nhánh đang chờ
công bố từ chối finalize ở `+4/+19 ns`. Tại `+20 ns`, phiên
đã khớp hết trả lỗi terminal và giữ partial ledger 20.018;
phiên lệnh còn sống công bố hủy và đóng vị thế ở BAR sau.

V2 yêu cầu `CarryBundle` tường minh, kể cả khi bundle rỗng.
Kết quả giữ `carry_schema=1`. Báo cáo episode thông thường
trả `unavailable` với lý do profile thiếu authority ở cả prefix
và phiên đã finalize. Đối chứng one-shot trên mỗi chính sách
và mỗi vai trò có báo cáo episode một currency hợp lệ. Cùng
oracle cho hai fill 1@100 và −1@120, tổng phí 2, net 18 và
reserve cuối bằng 0. Mở rộng báo cáo V2 hoặc profile funded cần
authority và ca kiểm riêng theo hợp đồng của profile.

A095 thiếu bundle tại ingress; giữ sáu ca dừng, không phát
sinh native owner. A098 chạy dưới 7 giây mỗi vai trò, dùng
tối đa 203.772 KiB RSS. Cleanup kiểm 1.874 hash và thu hồi
36.864 byte, 9 inode. Full BAR1M và observed venue vẫn cần
đầu vào theo sổ OMA.
[Biên nhận A095 và A098](oma/convergence-empty-carry-episode-boundary.json)

### Khôi phục checkpoint RI tiền nhiệm và đọc archive độc lập

A100 mở cùng checkpoint QBTFC002 36.356 byte từ `312f15e`
trên cả hai bản cài A090. Bút toán bán đã có tại 21 ns và client
nhận đúng receipt tại 24 ns. Hai vai trò giữ bốn fill kế thừa,
0 fill mới và account cutoff tại 24 ns. Membership trong archive
đọc được từ 25 ns. Hai nhóm
owned-spot giữ net `+18/−22` và phí `2/2`.

Process mới dùng core-only đọc population closed-action của
cả hai archive. Account-period và closed-trade giữ trạng thái
thiếu evidence trong cùng preflight. Đối chứng
từ chối grant thiếu, cutoff sớm, digest sai và sửa byte cùng
kích thước. Reader ghi 0 replay, 0 chuẩn hóa và 0 lần import
native. Lượt gọi wrapper đầu bị chặn trước runtime do truyền
cả dòng thông báo thay cho SHA của admission. Lượt đo
đúng SHA chạy bốn lệnh trong 14,219 giây, đỉnh 212.824 KiB.
Cleanup giữ 29 pin trực tiếp và thu hồi 11.583.488 byte,
914 inode. Phạm vi là synthetic owned-spot; Original, signed
cash thực và 29 signoff theo sổ owner.
[Biên nhận RI A100](ri/convergence-predecessor-archive-readback-receipt.json)

### RI imported cash, funding và membership trên hai bản cài

A101 đạt đúng 32 ID của A078 trên mỗi bản cài hiện tại,
gồm 11 ca imported cash, 15 ca membership, currency và receipt,
cùng sáu ca funding và typed evidence. Danh sách có giao rỗng
với JUnit A088 và A089. Các oracle kiểm cash có dấu, fee và
funding, các bên tham gia transfer, lệch receipt và quyền đọc,
cùng ca từ chối tiền tệ hoặc ownership ngoài phạm vi.

Direct và sdist-built lần lượt mất 99,003 và 98,375 giây
theo JUnit. Đỉnh RSS 224.840 KiB. Cleanup giữ hai site đọc,
kiểm 13 pin của lane và thu hồi 77.824 byte, 19 inode. Đây
là chứng cứ cho ledger và reader với fixture tổng hợp. Hồ sơ
signed cash/FX thực, membership độc lập và 29 signoff giữ
cổng owner.
[Biên nhận RI A101](ri/convergence-imported-cash-and-membership-receipt.json)

### RC10 checkpoint composition trên Rust hiện hành

A103 đạt 10/10 ca Rust standalone đã đăng ký cho sáu mốc
RC10. Các mốc gồm trước funding, fill leg chính trước hedge
feedback, pending cancel, sau accrual trước payment, official
fixing trước payment và caller report flush. Giữ các ca từ
chối nhầm market, codec, economics và restore target đã dùng,
cùng phép thử commit, flush và đồng hồ trên cùng owner. Oracle
hiện hành của funding và caller flush xác nhận `QBTSC003`.
68 định nghĩa còn lại có trong listing biên dịch.

A099 đã build thư viện đúng SHA, sau đó dừng trước test vì
hai bản sao phát sinh 117.284.864 byte, quá trần 96 MiB.
A103 ghim lại thư viện và phụ thuộc theo manifest A099
và link trực tiếp. Chạy 10,193 giây, đỉnh RSS tổng đo
331.022.336 byte. Cleanup xác minh 835 hash, giữ recipe
và hash executable, thu hồi 30.040.064 byte, 2 inode.
Cổng RC10 đạt theo phạm vi checkpoint Rust này. Public
resume, R07 rộng và 16.7–16.8 giữ các điều kiện riêng.
[Receipt A099 và A103](q121-16/convergence-current-rc10-composition-receipt.json)

### OMA package dùng chung tiền và phục hồi rủi ro mô phỏng

A102 đạt 31/31 ID trên mỗi bản cài. Gồm 9 ca contention,
9 ca risk actions và 13 ca recovery. A088 đã chạy 21 ID
Grid và bracket của bộ gốc. Hai trace package/risk trên
mỗi vai trò khớp byte với oracle đã ghim.

Package giữ nguyên chặn trần tiền nội bộ và mở phần reserve
đúng lúc hủy có hiệu lực. Recovery giữ các cặp effect/receipt
`9/12` và `14/17 ns`, free margin `10, −100, −20, −20, 10`.
Giới hạn depth chỉ đóng 4/10 lot. Ca zero-depth và ca thiếu
nguồn giữ vị thế và phí. Ca haircut ghi principal 600 và
deficit 152,5 theo hai trường độc lập.

Sáu lệnh chạy 30,01 giây, đỉnh 218.660 KiB RSS. Cleanup
kiểm 1.851 hash, thu hồi 106.496 byte và 27 inode. Bằng chứng
áp dụng cho phần modeled của PAK-06/08, INT-08 và LIQ-06.
Firm quote, finality, settlement và các quyền ngoài profile vẫn
theo 23 ID của sổ OMA.
[Biên nhận OMA A102](oma/convergence-modeled-package-risk-recovery-receipt.json)

### R04 · Nguồn gốc báo cáo của một lượt static financial window

A104 gọi đúng một lượt native từ cặp financial window và
`execute_window` trên direct. Request khớp từng byte với ca
tổng hợp đã đăng ký. Dữ liệu gốc lưu ba NAV ngày
`1.001, 999, 1.003`, không có fill. Tiền mặt giữ ở 1.000
USD. Khoản phải thu 5 và lãi phải trả 2 giải thích NAV cuối.
Sdist-built qua kiểm
thành phần cài đặt theo hash của A090.

Oracle lịch sử dừng ở bản ghi metric thứ tư sau khi dữ liệu
được lưu. Hợp đồng từ `9a918e6` gắn báo cáo đọc sau khi
task đóng vào nguồn vật lý đã tạo kết quả. A105 kiểm lại
cả bốn bản ghi, hash request, task, native dispatch và hai
bản báo cáo bằng packet đã lưu. Báo cáo thứ tư giữ đúng
nguồn gốc tài khoản đã đo, nội dung bằng báo cáo đọc trong task. Reader
không import native và ghi 0 native crossing. A104 giữ
`FAIL_RETAINED` và A105 có verdict riêng.

Phạm vi đạt là một static window và liên kết metric/report.
Đo lại metric trong controller A104 dừng trước khi thực
hiện. R04 toàn bộ và comparator hiệu năng R05 còn mở.
Cleanup A105 rehash 712 đầu vào và kết quả, thu hồi 4.096
byte, một inode.
[Biên nhận R04](q121-16/convergence-current-r04-report-provenance-receipt.json) ·
[Hợp đồng Q121 report provenance](q121-16/FINANCIAL_ORIGINAL_REPORT_SOURCE_REPORT.md)

### RI source-only archive và 130 ID kế thừa

130 ID archive source-only của A080 khớp nguyên roster A002.
Ba cây `src/quantbt`, `tests/q12116` và `tools/q121_runtime`
giữ nguyên giữa lượt thực thi đã ghi và candidate A090.
Process A080 nạp audit từ checkout với 0 native import.
Kiểm lại JUnit và 525 hash bảo toàn của cleanup. Ghi trạng
thái kế thừa theo source, 0 lượt chạy mới. Partition này
giữ riêng khỏi hai vai trò installed và hồ sơ Original.
[Biên nhận kế thừa](ri/convergence-source-archive-carry-forward-receipt.json)

### RI · Đủ roster local 501 ID mỗi bản cài và 130 source-only

A106 đạt 257 ca native và 206 ca reader trên từng bản cài
A090. Ghép theo ID sáu ca A088, 32 ca A101 và 463 ca A106
khớp đúng roster installed A002 cho mỗi vai trò. Sáu ID trùng
ở A089 chỉ tính một lần. Partition archive 130 source-only
tiếp tục theo biên nhận kế thừa A080.

Bốn shard chạy tổng 72,74 giây. Đỉnh 285.516 KiB RSS.
Cleanup giữ 540 fixture và kiểm 560 hash của lane, thu hồi
6.582.272 byte và 859 inode. Đo cuối ghi 535.638.016 byte
lưu bằng chứng dưới trần 512 MiB. Roster local đạt theo
CPython 3.12, fixture tổng hợp và đúng ELF. Original,
signed cash/FX thực và 29 signoff vẫn theo hồ sơ owner.
[Biên nhận phân vùng RI](ri/convergence-exact-installed-partition-receipt.json)

### Q121 FS-A01/02 · Đối chiếu cặp Mode 4 lịch sử

Đã ghim biên nhận đầy đủ của hai lượt public Mode 4, mỗi
lượt 28 fold và 128 đề xuất một fold. Có 7.168 đề xuất
trong hai lượt. Thời gian thân chương trình ghi 319,662
giây off và 366,730 giây active. Active thực thi thêm 462
observer task. Nhánh off giữ `FAIL_RETAINED` sau khi trả
kết quả. Dữ liệu đã lưu qua đọc lạnh trên cặp artifact
lịch sử, với core reader `8eeb1d3f`.

Ghi FS-A01 về sự tồn tại của cặp và số work đã đo. Ghi
FS-A02 ở phạm vi chi phí mô tả của hai workload khác
nhau. Source hiện hành có 119/640 file Python và 259/463
file Rust khác hash, gồm endpoint, walkforward, telemetry
và meta runtime. Chứng cứ giữ đúng artifact của lượt đo.
R05 `INCONCLUSIVE` vì thiếu bộ đếm comparator cùng work.
[Biên nhận áp dụng lịch sử](q121-16/convergence-historical-mode4-pair-receipt.json)

### R121-07 · Liquidation, reset và đối chứng owner mới

A107 đạt `step` và `step_typed` trên cả hai bản cài A090.
Thanh lý ghi equity 0. Reset đưa vị thế và pending về 0.
Lượt nhẹ sau reset khớp owner mới với equity 999,9, initial
margin 20 và vị thế một lot. Kết quả thanh lý giữ giá trị
gốc sau reset. Phạm vi đạt là fixture FFI tổng hợp này.

Cleanup ghi thu hồi 12.288 byte và 3 inode. Trường
`retained_bytes` trong biên nhận cleanup gốc lấy thư mục
A104 do tái sử dụng helper. Đo trực tiếp A107 là 90.112
byte, tổng gói 535.728.128 byte dưới trần 512 MiB.
[Receipt R121-07](q121-16/convergence-r12107-liquidation-reset-receipt.json)

### A108 · Xác minh lại đầu vào artifact và workflow

A108 đọc lại từng RECORD của ba wheel, 843 file lõi trong
mỗi bản cài, hai file native runtime mỗi bản và ELF.
Sdist có 848 file đầu vào trùng byte nguồn và bảy file
metadata sinh lúc build. So `74afa05` với `1d91f89` chỉ thấy
thay đổi tài liệu. Bản đọc lại ghim artifact A090, tree runtime
và tree đã kiểm. Hai lượt đầu của trình kiểm đọc sai kiểu
trường `native_members` trong receipt. Bản sửa so đủ map
path → hash của cả hai vai trò và cho kết quả đọc lại trùng byte.

Hai workflow khai báo tổng cộng sáu job theo matrix
CPython 3.11–3.13. Cả hai kiểm SHA checkout và dùng action
lưu đúng artifact khi chạy `workflow_dispatch`. Hai snapshot
`origin/main` và `origin/dev` cục bộ đều có khai báo dispatch.
Lượt PR thông thường có thể dùng cho review và test bổ sung.
Biên nhận artifact chứng nhận hiện được tạo ở lượt dispatch.
Kiểm tĩnh, 0 build, 0 chạy runtime, 0 thao tác remote.
[Receipt A108](convergence-ci-input-binding-receipt.json)

### A109 · Gắn bằng chứng hiện hành vào signoff RI và A121-21

Đã đối chiếu cả 29 hàng RI với register gốc. Cả 18 module
tham chiếu trong sổ đều có tập ID đạt giống nhau trên hai
bản cài. Gắn thêm receipt theo phạm vi kỹ thuật cho signoff
01, 11, 12, 19, 20, 27, 28 và 29. A100 chỉ đóng phần đọc lại
owned-spot closed action theo clock. 501 ID installed mỗi
vai trò và 130 ID source-only giữ đúng nguồn chứng cứ. Mọi
trạng thái authority và release được giữ với từng hàng. Bảy
mục cần đính CI có cột riêng. Cả 29 chữ ký vẫn mở.
[Bảng đính bằng chứng RI](ri/convergence-current-signoff-attachments.json)

A106 đã chạy đúng tám ca `A121-21` trên từng bản cài A090
qua `APFAccountAttribution.from_dict` và
`QuantBTDiagnostics.compare_joint_replays`. Oracle đối chiếu
PnL 80, phân bổ 75, phần dư 5. Phí giữ nguyên số lượng có dấu,
phần chưa phân bổ và không bị trừ hai lần khỏi PnL. Bộ ca
bắt phân bổ vượt mức, sai request và khai báo tiết kiệm thiếu
căn cứ. Ghim sáu module từ source vào cả hai site và giữ
0 lượt chạy mới. Điều khoản này bổ sung phạm vi conformance
cho ACC-09/12. Signed shared-sleeve ledger, dữ liệu quan sát,
hiệu chuẩn và scope review vẫn mở.
[Receipt A121-21](q121-16/convergence-a12121-supplied-attribution-receipt.json)

### A110/A111 · Chốt phần retirement guard và gắn hồ sơ OMA

A110 đạt đủ 12 ca mỗi vai trò trên A090. Cả ba dạng request
bare, typed và mapping đều trả lỗi đúng khi thiếu order bundle
hoặc risk plan, với isolated và pooled cross. Fixture có import
spy ở cấp request. Worker đã nạp native từ đầu để kiểm ELF.
Producer Q121 `f6b0151` đã có trong ancestry của candidate.
Group 10 có thêm guard và A100 synthetic closed-action readback.
Signed cash thực, membership, cutoff và disposition của owner
giữ cổng riêng.

A111 nối group 4 với ca spread mô phỏng 6:3 trên target 10:5,
parent còn 2/5 unit. Firm quote và settlement thực vẫn mở.
Group 7 còn thiếu đường producer công khai từ
`MinuteResolutionV1` tới native cho cadence, vai trò dữ liệu,
path nội phút và continuation. A069 dùng BAR đã khai báo theo
giới hạn của adapter hiện có. Group 9 đã có tape xác minh và pin
Nautilus 1.230.0 trong lock. Wheel comparator cần có bản gốc,
kiểm quyền dùng và duyệt phạm vi trước khi chạy differential.

A110 chạy 11,25 giây. Cleanup kiểm 42 hash, thu hồi 12.288
byte và ba inode. Trình dọn giữ cùng logic PID/FD/maps và
gắn phép đo dung lượng vào thư mục A110. A111 chỉ đối chiếu
chứng cứ. 23 hàng authority và 10 nhóm của OMA vẫn mở.
[Receipt retirement và OMA](oma/convergence-current-owner-component-bindings.json)

### A112 · Bút toán 120 ngày và APF trên hai bản cài A090

A112 đạt 26/26 ID trên mỗi bản cài, gồm tám ca chạy typed
native batch và 18 ca APF tổng hợp. Bốn điều khoản đã có
biên nhận gắn với runtime `74afa05`.

| Điều khoản | Kết quả trong fixture đã ghim |
| --- | --- |
| ACC-04 | Lịch 120 ngày giữ dư nợ gốc 100, lãi 12 và NAV 38 với lãi đơn. Khi vốn hóa, dư nợ đúng 112,74292487 và lãi chờ bằng 0. Cả hai lịch khớp ở score, compact và audit. Hai ca còn lại kiểm làm tròn từng bút toán và đổi lãi suất kèm trả một phần. |
| I72-02 | Nạp hoặc rút 100 tại ba mốc giữ nguyên chuỗi return, Pearson và Spearman trong oracle của panel. Tăng trưởng tiền vật lý vẫn thay đổi. |
| API-21 | Kiểm missing, stale, chưa niêm yết và trạng thái niêm yết không hợp lệ. Chuỗi flat hợp lệ giữ return 0. Segment trước niêm yết giữ missing và không nối qua ranh giới. |
| A121-08 | Public APF giữ đúng 60 khoảng chung và hệ số tương quan 1 cho clone gián đoạn. Lag, rolling và phân bổ đóng ở panel thiếu lịch. |

Tổng 12,55 giây, một worker. Cleanup kiểm 47 hash và thu hồi
12.288 byte cùng ba inode. Giữ nguyên JUnit, log và receipt
của hai vai trò. Kết quả ghi theo điều khoản tổng hợp, authority,
R05 cùng workload và CI còn mở.
[Receipt A112](q121-16/convergence-carry-and-apf-finite-clauses-receipt.json)

### A113 · V11-16 trên cùng tài khoản native và năm cutoff

Cả hai vai trò A090 tái tạo đúng request đã ghim. Một owner
native mỗi vai trò giữ chuỗi lots 10/20/10/10/10 qua cutoff
5, 8, 20, 21 và 25. Ba mẫu đủ điều kiện cho IM/MM 200/50,
400/100 và 200/50. Hai mẫu stale bị loại khỏi phép tính cực
trị. Phạm vi cực trị là ba mẫu hợp lệ. Đối chiếu đủ năm
trang cho mỗi vai trò theo chuỗi order/campaign, report và
posting gốc. Đây là phần kỹ thuật tổng hợp của V11-16.

A113 chạy 14,32 giây, không đọc Original hay holdout. Cleanup
kiểm 84 hash và thu hồi 32.768 byte, tám inode. Trường
`retained_bytes` gốc đo nhầm thư mục A104 do dùng chung helper.
Đo trực tiếp A113 sau cleanup là 466.944 byte. Hồ sơ venue,
grid layer, tài khoản, observer và RI-05 vẫn cần xác thực.
[Receipt A113](ri/convergence-v11-16-five-cutoff-current-receipt.json)

### A115 · EX1, SDK-09 và W6 trên hai bản cài A090

Hai bản cài đạt 24/24 ID trùng đúng hai JUnit lịch sử, với
sáu fixture trùng byte. Các ca chưa có trong A088 hoặc A102.
EX1 kiểm suffix sau khi parent sẵn sàng, hai path từ cùng
OHLC, hold qua cancel, chia sẻ capacity, atomic refusal,
mark/arrival và restore slot. SDK-09 kiểm từ chối backend
hoặc contract bracket ngoài phạm vi. W6 chạy ba biến thể
IOC/FOK/GTC với capacity sau thời điểm lệnh tới.

Tổng 69,14 giây. Cleanup kiểm 57 hash, thu hồi 12.288 byte,
ba inode. Lane giữ 135.168 byte gồm biên nhận cuối. Fixture
giữ chứng cứ EX1, SDK-09 và W6 theo phạm vi mô phỏng đã chạy.
[Receipt A115](oma/convergence-ex1-sdk09-w6-current-receipt.json)

Gói OMA-09–11 giữ `OMA-11/full-bar1m-route` ở cổng owner.
Quyết định cần chốt cho producer đầu tiên là hợp đồng SDK
gắn input phút đã xác minh vào `event_driven` và ExecutionPlan
hiện có. Ghim riêng cadence và giá signal của parent, giá
execution theo trade, các vai trò dữ liệu bắt buộc, economic
time, availability và cùng identity đi qua checkpoint. Oracle
A047 đã có parent close 110, trade 100, positive/zero volume
và report lệch 20 ns cho phần close-only tổng hợp.
Native v1 từ chối matcher availability sau economic close.
ADR phải giải quyết hợp đồng cho dữ liệu đến muộn trước khi
mở claim full producer. Full BAR1M và 23 authority ID giữ
điều kiện ở sổ owner.
[Cổng OMA-11](../../upgrade/QUANTBT_OMA_09_11_GOAL_APPROVAL_V1_2_VI.md)

### A114 · R121-05 qua callback thành công rồi lỗi

Một test mới trên FFI `ReactiveNumericRunnerCore` chạy hai
nhánh trên cùng owner, có reset giữa hai nhánh. Đối chứng
giữ `[false, true]` cho batch ban đầu. Cả hai nhánh thấy cùng
fill 1 @ 110, phí 0,11 và cùng chuỗi trạng thái đến bar 2.
Nhánh lỗi giữ nguyên exception, equity 1.009,89 và vị thế 1.
Lệnh mới chưa gửi bị loại, không còn pending hay scheduled
row và phiên giữ `poisoned` và incomplete.

Node mới đạt trên cả hai bản cài. Các byte test cũ giữ nguyên;
đối chiếu AST xác nhận đúng một test được nối thêm. Runtime
và đầu vào build giữ artifact `74afa05`. Bằng chứng này thuộc
FFI tổng hợp R121-05; các route công khai khác còn theo sổ.
Tổng 9,20 giây. Cleanup kiểm 34 hash, thu hồi 12.288 byte,
ba inode. Toàn gói giữ 536.829.952 byte dưới trần 512 MiB.
[Receipt A114](q121-16/convergence-r12105-compound-callback-receipt.json)

### ACC-01 · Liên kết bàn giao của năm manifest

Đã kiểm lại hash của năm manifest gốc và chín liên kết
successor. `acceptance_data_manifest` nay có liên kết
`final` dạng path/hash cho bốn phạm vi tổng hợp A112 trên
A090. Mỗi phạm vi ghim fixture và selector, nguồn, đơn vị,
clock, oracle và JUnit của hai bản cài. Đầu vào hiện hành
gắn với core wheel direct, wheel dựng từ sdist, sdist và
native ELF đúng runtime `74afa05`.

ACC-01 đạt ở phần metadata bàn giao này. Cả 310 hàng
`NOT_RUN` của coverage gốc, trạng thái template, giới hạn
authority và các khoảng trống từng manifest vẫn giữ nguyên.
`G-DATA-FINAL` được bổ sung cho bốn phạm vi đã kiểm.
`G-DATA-AXES`, ACC-09/12 và các phạm vi cần owner vẫn mở.
Đây là đọc lại hồ sơ, 0 lượt chạy hoặc đọc dữ liệu mới.
[Bảng liên kết ACC-01](q121-16/convergence-acc01-manifest-binding-receipt.json) ·
[Data manifest A090](q121-16/convergence-a090-acceptance-data-manifest.json)

### W04 và W03/P3 · Đối chiếu ca lịch sử với A090

Đọc lại 26 JUnit đã ghim, gồm 2.855 ID đạt duy nhất mỗi
vai trò A090. Trong tập bằng chứng đó, mỗi vai trò khớp
0/105 ID W04 và 0/10 ID W03/P3. Biên nhận giữ từng selector
của tám issue, kết quả A063/A067 và giới hạn đã ghi trong
issue register. Phần chạy lại đúng ca trên cả hai wheel
vẫn mở.

Trước A116, gói còn 40.960 byte dưới trần 512 MiB. Bốn
JUnit lịch sử chiếm 49.152 byte ở định dạng gốc, trước
log và cleanup. R05 và ACC-09/12 giữ điều kiện xét riêng
theo sổ nghiệm thu.
[Biên nhận W04 và W03/P3](q121-16/convergence-w04-w03-p3-final-applicability.json) ·
[Sổ issue](q121-16/issue_resolution_register.json)

A116 đã chạy lại đúng 115 ID mỗi vai trò A090. Cả direct
và sdist-built đạt 105 ca W04 cho tám issue và 10 ca W03/P3
cho Carry, APF và U08. Giữ phạm vi fixture và giới hạn owner
của từng issue. Chạy 127,27 giây với một worker, không build
lại wheel. Bản XZ 17.116 byte giữ nguyên JUnit, log, timing,
fixture và biên nhận. Đã đọc lại cả 65 hash, rà 167 tiến
trình và thu hồi 7.475.200 byte quan sát được. Gói giữ
536.866.816 byte dưới trần 512 MiB.
[Biên nhận chạy lại A116](q121-16/convergence-w04-w03-p3-a116-receipt.json)

### Q121 · Hai ca còn thiếu trong sổ hành vi

A114 gắn vào field 2 của R121-05. Cùng một fixture kiểm
reject theo từng lệnh, fill đã commit, exception gốc và một
lệnh mới bị bỏ khỏi batch khi callback lỗi. A107 gắn vào
field 2 của R121-07. Cùng owner sau thanh lý và reset trả
kết quả tiny run khớp owner mới qua `step` và `step_typed`.
Hai vai trò A090 đều khớp exact ID và hash của JUnit.

Hai follow-up cụ thể trong sổ đã có chứng cứ theo scope
đã chạy. Các route công khai rộng hơn của R121-05 và
phạm vi RNG, eligibility, funding/cursor của R121-07
tiếp tục theo owner. Phạm vi toàn bộ ACC-09/12 còn mở.
[Đối chiếu hai field Q121](q121-16/convergence-r121-behavioral-field-successor.json)

### Q121 · Đối chiếu đủ 19 follow-up hành vi

Sáu mục có chứng cứ theo phạm vi trên cả hai wheel A090,
gồm hai mục R121 ở trên và bốn mục A112. API-06 có A049
với core trùng byte, hai bảng sealed prefix và bốn đối
chứng từ chối. Multi-chunk chỉ xét nếu claim được mở.

Bốn mục LEG-05/06/09 và A121-21 có một phần chứng cứ
hiện hành. Chúng giữ phần còn thiếu về lifecycle/sweep,
next-leg sizing, cùng tổ hợp reject/fill qua partition
hoặc phân bổ shared ledger. Bảy mục giữ oracle lịch sử
và điều kiện áp dụng trên artifact cuối. CAU-11 giữ
guard đối với schedule chưa hỗ trợ. Từng hàng có pointer
gốc, phạm vi và exit còn lại. ACC-09/12 vẫn mở.
[Bảng 19 follow-up](q121-16/convergence-19-behavioral-followups-status.json)

### A118 · Phần còn thiếu của LEG-05 và LEG-09 đã qua hai wheel

LEG-05 giữ 495.000 count A có thể chi và 2.880.600 count C,
cả hai cờ lifecycle/sweep đều false. LEG-09 giữ hai fill
ở đối chứng funded. Ca thiếu vốn có một reject ở partition
thiếu currency, giữ fill order 100000 tại 5 và NAV 998.
Kết quả cash/fill/receipt khớp giữa direct và sdist-built.

Lượt 19,48 giây dùng một worker. Cleanup rà 187 tiến trình
và kiểm 45 hash, thu hồi 12.288 byte và ba inode. Lưu 126.976
byte cho lane. Unwind và các compound venue rộng hơn tiếp
tục theo scope riêng.
[Biên nhận A118](q121-16/convergence-a118-leg05-leg09-installed.json)

### A119 · APF và báo cáo public trên hai wheel

Cả hai bản cài A090 giữ bốn segment riêng và cảnh báo chống
stitch. Overlap có 32 quan sát chung, bốn block và một lineage.
Với 64 mẫu cash phẳng, Pearson, Spearman và Sharpe trả null.
A121-17 giữ trọng số đăng ký và trọng số sửa ở hai field audit,
gắn nhãn `EXPLORATORY_POST_OUTCOME_REVISION` và giữ quyết định
canonical trùng nhau qua API và CLI. Đối chứng materiality có
ngưỡng khai báo riêng giữ bằng chứng lịch sử.

Lượt 10,58 giây, đỉnh RSS 189.493.248 byte. Cleanup kiểm 149
tệp raw, rà 173 tiến trình và thu hồi thực đo 2.863.104 byte.
Giữ archive và biên nhận cleanup. Cash ký số và phân bổ từ
native ledger có exit riêng.
[Biên nhận A119](q121-16/convergence-a119-public-followups.json)

### A120 · Compound native HDA-03/05/06 và LEG-06

Hai vai trò khớp bytes request đã ghim và cùng đạt 18 ca.
Claim chuyển receivable 200.000 → 120.000 → 0 theo hai lần
trả. Hai đối chứng thiếu spendable dừng ở operation
3000/3001 và giữ trạng thái `INCOMPLETE` với NAV cuối null.
Inverse giữ basis 100 và đối chiếu lượng base cùng realized
cash. Hai option kink giữ NAV 1.000 với Greeks không có
nghiệm duy nhất. LEG-06 khớp phí, minimum và làm tròn về zero.

Cold readback xác minh 114 manifest mỗi vai trò với zero
lượt gọi native mới. 40 lệnh hoàn tất trong 176,48 giây.
Cleanup rà 174 tiến trình, kiểm 1.192 hash và thu hồi
28.672 byte. Giữ 4.259.840 byte cho lane.
[Biên nhận A120](q121-16/convergence-a120-native-compound.json)

### A122/A122B · Archive safe I/O và guard lịch không hỗ trợ

A122 direct đạt 16 ca. Đối chứng JSON dương dừng vì test
source-only yêu cầu đường dẫn `src/quantbt` trong khi reader
được nạp từ wheel. A122B chỉ thay kỳ vọng đường dẫn ở đúng
đối chứng này. Giữ nguyên kiểm tra identity và yêu cầu
không gọi pickle. Reader cài đặt khớp byte với source.

Hai wheel cùng đạt 17 ca. API-04 kiểm 15 ca đường dẫn,
symlink, định dạng archive và JSON hợp lệ. CAU-11 từ
chối `dynamic_refit` và `namespace_only` theo guard.
Lượt đạt chạy 9,31 giây. Cleanup rà 184 tiến trình,
kiểm 15 tệp raw và thu hồi 946.176 byte. Giữ A122 fail
cùng biên nhận riêng và A122B archive/adapter.
[Biên nhận A122/A122B](q121-16/convergence-a122-installed-guards.json)

### A123 · Cache rủi ro và reset sau lỗi callback

Hai wheel cùng đạt 10 ca R121-09 và một ca R121-05.
Tám biến đổi đầu vào, scenario giữ ID nhưng đổi nội dung
và ngân sách planner được đối chiếu với owner mới cùng
oracle. Ca callback giữ lệnh pending đã có, vô hiệu
handle cũ, từ chối owner lỗi trước reset và khớp owner
mới sau reset. Ca compound A114 giữ biên nhận riêng.

Lượt 8,59 giây, đỉnh RSS theo cây 205.172.736 byte.
Cleanup kiểm 13 tệp, rà 176 tiến trình và thu hồi
106.496 byte. Đo soak và retention dài theo sổ R07.
[Biên nhận A123](q121-16/convergence-a123-risk-callback.json)

### A124 · LEG-07 qua graph redemption bốn leg

Ở cutoff 20, 200.000 quote count nằm trong receivable.
Ở cutoff 32, cash đã ghi nhưng actor còn chờ report.
Cả hai cutoff giữ leg 4 chưa gửi lệnh. Payment có hiệu
lực tại 30, client nhận tại 35, gửi lệnh tại 35 và
khớp tại 40 trong ca hoàn tất. Ca đổi riêng currency của
resource trả lỗi rõ nguyên nhân, giữ 200.000 quote count,
0 command, 0 fill và NAV null với `CARRY_INCOMPLETE`.

Direct và sdist-built đạt bốn ca giống nhau. Lượt chạy
8,54 giây. Cleanup rà 173 tiến trình, kiểm 91 tệp và thu
hồi 536.576 byte cùng 107 inode. Toàn kho sau lượt này giữ
542.380.032 byte. Proof thuộc graph redemption mô phỏng
đã đăng ký và guard target currency trên đúng route.
[Biên nhận A124](q121-16/convergence-a124-leg07-installed.json)

### ACC-09/12 · Gắn 16 field hiện hành vào sổ Q121

Ghim pointer gốc, receipt và case ID của 16 field thuộc
bảy lane A118–A124. Cùng 60 mục kiểm trên mỗi wheel
giữ scope conformance tổng hợp. HDA/LEG có roster định
danh riêng. CAU-11 chỉ ghi hai refusal. A121-17 giữ
ngưỡng materiality có khai báo ở witness lịch sử.

Giữ sổ 310 clause, 734 field và 19 follow-up nguyên
trạng. ACC-09 vẫn cần route/oracle cho mọi điều khoản
bắt buộc. ACC-12 giữ scope review, observed integration
và calibration có thẩm quyền riêng.
[Bảng 16 field và pointer](q121-16/convergence-a118-a124-field-attachments.json)

### A127 · Ngưỡng materiality và trọng số sau khi xem kết quả

Mỗi wheel A090 đạt một ca public đổi ngưỡng từ 0,00005
sang 0,0001, tám đối chứng dùng khoảng cố định, và một
ca public mới giữ ngưỡng 0,00005 rồi đổi trọng số.
Hai wheel giữ canonical dossier cùng hash và phân loại
revision là exploratory. Lưu đủ JSON và Markdown. Lượt
public mới thuộc plan chưa yêu cầu contribution. Tám
helper kiểm logic khoảng tin cậy vượt ngưỡng.

A127 chạy 10,92 giây, đỉnh RSS theo cây 200.753.152 byte.
Cleanup kiểm 57 hash, rà 174 tiến trình, thu hồi 12.288
byte và ba inode. Giữ riêng 10 ca A127 và 60 mục kiểm
A118–A124. A131 dưới đây bổ sung ca contribution public.
[Biên nhận A127](q121-16/convergence-a127-materiality-audit.json)

### A131 · Contribution public với khoảng cắt 0 và ngưỡng

Trên hai wheel A090, seed `731` giữ khoảng mean-return
`[-0.0000513164716162002, 0.00010943231882025923]`
cho contrast new-minus-cash ở size 0,1. Khoảng cắt cả 0
và ngưỡng 0,00005. Oracle độc lập khớp hai cận. Khi chỉ
đổi trọng số endpoint, khoảng, verdict `INCONCLUSIVE`
và canonical numerics giữ nguyên. Audit ghi revision là
`EXPLORATORY_POST_OUTCOME_REVISION`.

Hai arm bỏ training tùy chọn, giữ tape, baseline, mandate
và recipe. Zero fit, optimizer và financial replay.
Lượt chạy 19,90 giây. Cleanup rà 177 tiến trình, giữ đủ
18 file trong archive và thu hồi 10.629.120 byte. Ca
public return screen này bổ sung field A121-17.
[Biên nhận A131](q121-16/convergence-a131-public-contribution-crossing.json)

### Q121 · Parent control và clock nguồn BAR

ATM-10 có bốn ca Rust A090 về partial/cancel, replace total,
retry và client commit tới sau hủy. Ca hủy giữ ba unit đã
khớp, kết thúc bảy unit còn lại. A121B bổ sung C02/C04/C07
trên hai bản cài A090, khớp lượng 8/8, 5/10 và 3/10.
Phí 6/4/2 count và NAV 19999,94/19999,96/19999,98 khớp
giữa hai bản. C02 xác minh chín mảng snapshot chỉ đọc,
giữ dữ liệu sau khi bỏ tham chiếu endpoint và native owner.
Giữ log A121 do harness so nhầm origin dừng trước mở account.
A121B chạy sáu ca trong 10,35 giây, cleanup rà 179 tiến
trình và kiểm 165 hash. Toàn bộ ATM-10 và authority venue
giữ exit riêng.
[Biên nhận A121/A121B](oma/convergence-a121-atm10-installed.json)

G-DATA-AXES có ba ca native cho clock nguồn và một ca
preflight mỗi wheel. Với BAR close 20, availability 21
bị từ chối ở root, append và durable validation. Append
hợp lệ giữ receipt 25. Observed integration và empirical
calibration vẫn cần nguồn được cấp quyền.
[Biên nhận ATM-10 và clock nguồn](q121-16/convergence-parent-and-source-clock-attachments.json)

### R07 · Đối chiếu 12 phạm vi tài nguyên

Đã nối 12 hàng RC01–RC12 với thẻ gốc và biên nhận hiện
hành. A094 đóng phần audit direct của RC07 và phần RC12
phụ thuộc, với sdist-built đã đối chiếu danh mục cài đặt.
RC10 có 10 ca Rust qua sáu mốc và 16 packet Q121 mỗi wheel.
RC11 có thêm một ca cache APF trên mỗi wheel, giữ default
và thống kê gốc sau khi đính attribution. Ca kiểm ghi năm
lượt chuẩn hóa, 15 cache hit và 0 lượt gọi tài chính.

Số đo soak và giới hạn của các owner vẫn theo đúng bộ
đã chạy. Toàn bộ R07 chưa có kết luận về plateau trên
artifact cuối. R04 cần hồ sơ gốc cho lượt shadow đầu.
R05 tiếp tục ở `INCONCLUSIVE` với điều kiện cùng workload.
[Đối chiếu 12 hàng R07](q121-16/convergence-r07-resource-dispositions.json)

### A132 · Vòng đời APF, StudySink và Native Event score

Mỗi wheel A090 đạt năm ca APF/StudySink và bốn ca Native
Event. APF kiểm giải phóng panel, giới hạn cache và giữ
snapshot. StudySink kiểm release sau finalize hoặc COMMIT
lỗi cùng phần bằng chứng cần giữ. Roster Native Event
chạy 42 lượt score theo fixture, gồm guard giữ queue và
hai ngưỡng allocation Python qua `tracemalloc`.

Lượt chạy 30,09 giây, RSS theo cây cao nhất 199.335.936 byte.
Đây là số đo peak của worker. R07 toàn phạm vi vẫn cần
plateau trên các owner đã đăng ký. Cleanup rà 171 tiến
trình, kiểm 55 hash và thu hồi 782.336 byte cùng 239 inode.
[Biên nhận A132](q121-16/convergence-a132-resource-lifetime.json)

### R05 · Điều kiện nhận comparator cùng workload

Đã nối đúng hai ELF gốc B0 và ENTRY/B1 với 84 lượt Mode 1
trong hồ sơ lịch sử. Cả hai ELF thiếu export WorkCapture
và `execute_typed` chỉ nhận `self`. 84 lượt giữ đầu ra tài
chính và lineage khớp, đạt các ngưỡng warm đã đo. Số lần
khởi tạo account và bước chấm điểm thực tế của hai arm
vẫn thiếu. R05 giữ `INCONCLUSIVE`.

Q121 và custodian cần biên nhận từng lần gọi, gồm work
đã thực hiện và phần lỗi/dở, trên đúng roster gốc.
Nếu bộ đếm gốc không tồn tại, cần đăng ký phép đo mới
với comparator có WorkCapture hoặc disposition có chữ
ký theo guide. Ngoại lệ local hiện có giữ điều kiện.
[Biên nhận intake R05](q121-16/convergence-r05-comparator-admission.json)

A126 đối chiếu ba bộ lịch sử, mỗi bộ 84 mẫu. Bộ cuối
khớp từng raw sample với 18 protocol và roster thứ tự.
N04 gốc thiếu callback, fill và command thực đo. Hai bộ
tiếp theo ghi sáu bộ đếm `UNAVAILABLE`. Số 0 khi prepared
policy tắt chỉ thuộc đường prepared/retention. Mỗi mẫu
vẫn có 60 fallback row trong 11 batch. Hai cold witness
cũ hữu ích cho successful-start và final account trong
scope riêng, còn scalar scoring và work lỗi/dở chưa đo.

Phản ví dụ reducer tổng quát cho thấy thay số account
start hoặc scored bar vẫn giữ `work_qualified`. Bộ giảm
Mode 1 của lần chạy lịch sử giữ `INCONCLUSIVE`. Ghi kết
luận `INCONCLUSIVE_BENCHMARK` theo guide. Cổng performance
cần comparator capture-capable đã đăng ký hoặc disposition
có chữ ký. Lượt đọc lại có zero tài khoản và optimizer.
[Biên nhận A126](q121-16/convergence-a126-r05-cold-readback.json)

### Bằng chứng kỹ thuật dùng chung giữa RI và OMA

A115 đính hai ca cap và restore slot cho `RI:ALC-05` cùng
hai ca conditional giờ→phút cho `RI:INT-09` trên từng wheel.
Cặp cùng vốn A053 vẫn thuộc artifact lịch sử. Tại cutoff 25,
native đã hết hiệu lực ở 23 và actor còn đợi receipt 26.
RI-10 giữ gate cho cặp hiện hành và resource feedback gốc.
Các tuple rộng của INT-09 cần producer và profile được duyệt.

A113 đính vào nhóm OMA 10 vết order, campaign, fill và posting
của năm cutoff tổng hợp. Ba cutoff đủ điều kiện quan sát
margin IM/MM. Retirement guard của Q121 `f6b0151` đã vào
ancestry A090 và A110 đạt 12 ca trên mỗi wheel. Nhóm 10
vẫn cần signed cash, membership, cutoff và quyết định của
owner. Sổ giữ 29 signoff RI và 23 dòng authority OMA mở.

V11-16 có thêm đối chiếu ba ID A088 ở mỗi wheel cho fixed-fact
valuation. Đổi lưới mẫu giữ identity execution, dữ liệu sai
nguồn bị từ chối và mark stale trả `UNAVAILABLE`. Ba ca Rust
A090 xác nhận committed risk xét clock, revision và tuổi mark.
DG-E0 và DG-R0 vẫn chờ Original đúng account, campaign, layer,
fill, native margin và observer có custody.
[Biên nhận RI/OMA](convergence-ri-oma-technical-attachments.json) ·
[Đối chứng valuation và committed risk](ri/convergence-v11-16-fixed-fact-and-risk-attachments.json)

### RI/APF · Cash, membership và archive trên A090

Đã nối A089/A100/A101 vào RI signoff 09/19 và nhóm OMA 10.
A100 đối chiếu sale có hiệu lực tại 21, receipt tại 24 và
archive sẵn sàng tại 25. Hai package có net `+18/−22` và phí
`2/2`. Cold reader giữ bốn fill kế thừa với zero suffix fill
và zero replay. Dùng mẫu A100 nguyên vẹn cho số liệu dương.
Mẫu A089 bị sửa có chủ đích chỉ chứng minh reader từ chối.

A106 nối RI signoff 17 với signed funding và shared cost
mô phỏng. Tổng leg 37, điều chỉnh −5, net 32. A112 bổ trợ
signoff 04/17 bằng 18 ca APF về thời điểm dòng vốn, missing,
listing và cohort. Cùng một ca dùng lại ở nhiều signoff
được giữ một lần trong roster. Owner vẫn cần audit page
Original, cash theo quantum, census và cutoff đã ký, FX
vintage, grant và phân bổ shared sleeve từ ledger producer.
[Biên nhận cash và membership](ri/convergence-typed-cash-membership-cross-owner-attachments.json)

### RI signoff 20 · Đọc archive trên đúng phạm vi

Đối chiếu A122B với 15 ID APF directory trên mỗi wheel,
gồm JSON, format, đường dẫn và decoder. Sáu ID RI reader
A106 cung cấp quyền/cutoff, tamper, CLI/export và giới
hạn catalog qua route RI riêng. A080 có 13 ID liên quan
trong phân vùng 130 ca source-only cho dialect, binding,
nguồn bắt buộc và census. A100 giữ phạm vi readback gốc.

Các ID A106/A080 đã nằm trong roster RI. Lượt đối chiếu
giữ 501 installed mỗi wheel và 130 source-only. Đường
APF API/CLI của A119 hỗ trợ #10 và #28 theo đúng fixture.
29 signoff còn mở. #20 cần signed inventory, grant,
cutoff và readback production đúng scope.
[Biên nhận đính archive](ri/convergence-apf-archive-signoff-attachment.json)

### A129 · Quyền đọc opportunity trên hai wheel A090

Bốn ca V12-05/06 đã đăng ký từ `/120` đạt trên cả hai
bản cài A090. Cả đọc cold và đọc warm từ chối grant dùng
cho selection hoặc independent validation trước khi catalog
đọc hay tính lại hash. Grant diagnostic hợp lệ đọc được
fixture và giữ zero financial replay.

Giữ biên nhận preflight từ chối Python hệ thống 3.10 trước
admission. Lượt dùng Python dự án 3.12 hoàn tất 15,02 giây.
Cleanup kiểm 596 hash, rà 174 tiến trình, thu hồi 94.208
byte và 23 inode. Đính vào #20 và #24 theo scope kỹ thuật.
29 signoff giữ mở và RI-F giữ zero looks.
[Biên nhận A129](ri/convergence-a129-opportunity-purpose.json)

### OMA · Dynamic Grid mô phỏng trên hai wheel

Khớp đủ 23 ID đã đăng ký ở cả direct và sdist-built A090.
Gồm 14 ca chính DG-E1–E6 và DG-R1–R3, ba ca feedback/cutoff,
hai đối chứng DG-E7 và bốn ca hold/carry/protection. Đối chiếu
bảy fixture với source và JUnit gốc của A088/A115. Mục chờ
parity trên hai vai trò của bộ mô phỏng đã có bằng chứng.

Alpha/data owner vẫn giữ Original D0/DG-E0/DG-R0. Venue giữ
xác thực exclusivity của DG-E7. Cả 23 mục authority OMA
giữ theo sổ. Full BAR1M giữ exit riêng theo từng route.
[Biên nhận Dynamic Grid](oma/convergence-dynamic-grid-installed-parity.json)

### OMA · Policy, RFQ và recovery theo phạm vi mô phỏng

Đã ghim chín ca Rust A090 cho nhóm 2, 4 và 6. Các ca
xác nhận tier và hai clock của policy, quote giữ riêng
public depth qua rollback/restore, và planner từ chối bỏ
hedge khi shortfall dự kiến là 45. A102 có đủ ba ca
LIQ-06 trên từng wheel, gồm khoản nợ còn lại khi restore
và close thiếu vốn giữ cash, vị thế và phí.

Đường policy hiện chỉ chấp nhận scope `synthetic`.
`PackageQuote` giữ fidelity `modeled`. Venue và Q121 cần
chốt đường nhận profile, firm quote, settlement và PM có
authority nếu đưa các tuple đó vào chứng nhận. Số 23 mục
authority mở giữ theo sổ.
[Biên nhận policy, RFQ và recovery](oma/convergence-policy-rfq-settlement-current-scope.json)

### A125/A125B · Nguồn cho cell BAR1M C1.1

Ghim parent A047 giá 110 tại C2 và suffix độc lập C3 giá
101 với volume 3 và zero. Kiểm hai prefix A047, sáu
refusal, clock nguồn và khác biệt giữa grid thực thi với
interval nhận close label. Giữ receipt A047 null. A125B
khớp dữ liệu của A125 sau khi sửa biến hash của harness.
Cả hai lượt có zero strategy callback, native call và
account. Cleanup giữ lỗi A125 cùng bằng chứng đã ghim
và kiểm 46 hash ở A125B. Public producer, continuation
và path nội phút giữ các exit riêng.
[Biên nhận A125/A125B](oma/convergence-a125-c11-source-input.json)

### A128 · Oracle C3 trên hai bản cài native

Dùng đúng bytes C3 đã ghim và adapter thủ công qua
`QuantBTEndpoint.event_driven(...).simulate`. Hai wheel,
hai feedback mode và ba nhánh capacity cho 12 ca khớp
oracle. GTC gửi C2, tới C2+1, không khớp trên BAR C2.
Nhánh dương khớp 3 lot ở 101 tại C3, nhận fill report
ở C3+20. Cash quote còn 19.697, base 3 và NAV 19.997
theo FX cố định. Hai nhánh capacity zero giữ reserve
303, zero fill và NAV 20.000. Prefix client trước
C3+20 khớp giữa ba nhánh theo từng feedback mode.

Lượt chạy 9,80 giây, đỉnh RSS theo cây 203.300.864 byte.
Cleanup kiểm 77 hash, rà 171 tiến trình và thu hồi
16.384 byte cùng bốn inode. Public producer phải chạy lại
oracle này với source lowering và warm/cold đã chốt.
[Biên nhận A128](oma/convergence-a128-c3-manual-native.json)

### A130/A130B · Hai mốc tiếp tục native V2 của C3

A130B đọc lại **16 packet** theo hai wheel, hai policy,
phạm vi dương/zero và hai cutoff. Tại C2+20, stream giữ lệnh
đã nhận và reserve, chưa nạp suffix C3. Tại C3+19, ca dương
đã ghi fill vào ledger. Client giữ prefix trước receipt
và nhận đúng một fill tại C3+20. Cold restore trong tiến
trình khác giữ caller-state, tiền, vị thế, postings và
clock khớp warm append. Dùng lại tám whole V2 đã lưu.

Lượt A130 giữ lỗi harness đọc nhầm tên trường và dữ
liệu đã ghi. Lượt A130B đạt trong 21,98 giây. Cleanup
rà 173 tiến trình, kiểm 188 hash, thu hồi 16.384 byte
và bốn inode. Scope vẫn là native V2 với adapter thủ công.
Producer công khai và path nội phút giữ cổng riêng.
[Biên nhận A130/A130B](oma/convergence-a130-c3-stream-continuation.json)

### Thu hồi tài nguyên và đối chiếu custody ba nhánh

Đối chiếu năm biên nhận handoff/build Q121, RI, OMA và
A090 với tám biên nhận A118–A123, gồm hai lượt thử lỗi.
Cả tám thư mục scratch của các lượt này đã được dọn.
Kho giữ 542.302.208 byte, tăng 5.431.296 byte so với
mốc 512 MiB, trong trần 16 MiB tăng thêm đã duyệt.

Bốn worktree detached OMA vẫn khớp commit/tree trong
Git registry. Hai consumer A090 giữ custody để tái lập
nghiệm thu. Các root lịch sử có tên scratch vẫn theo
inventory của owner, gồm 13 preimage lịch sử OMA chờ
đối chiếu. Lượt rà này thu hồi thêm 0 byte.
[Biên nhận đối chiếu cleanup](convergence-cleanup-custody-readback.json)

### Review độc lập của bằng chứng kỹ thuật local

Hai reviewer kiểm trên checkout `bb16131`, tree `b47af2f`,
với runtime `74afa05`. Đã đọc lại hash của hai core wheel,
sdist, native wheel, ELF và danh mục cài đặt. API native 0.4
và core ABI 0.5 khớp trên hai vai trò. A116 khớp đủ 115 ID,
36 đầu vào và 65 tệp giữ lại. A110 đạt 12 ca mỗi vai trò.
A071/A089 khớp warm/cold, gồm ledger đã commit và lỗi
công bố đúng clock. A117 có review riêng cho thay đổi workflow.
Authority của venue, Original, signed cash và CI giữ gate riêng.
[Biên nhận review độc lập](convergence-independent-local-review.json)

### Quyết định của owner trước CI

| Owner | Cần chốt theo scope chứng nhận |
| --- | --- |
| Q121 và APF | ACC-01 có metadata bàn giao cho năm manifest. W04 và W03/P3 đã đạt đúng ca đăng ký trên hai wheel. 16.7–16.8 còn `ACC-09/12`, các data tuple ngoài bốn phạm vi A112, hồ sơ shadow đầu của R04 và plateau toàn phạm vi R07. R05 cần comparator cùng work có counters gốc hoặc disposition đúng guide. A121-21 đã có attribution recipe-exclusive cho scope Carry, còn shared sleeve/netting phải có phân bổ từ ledger owner. |
| RI và custodian | Chốt các phạm vi owner của `RI:ALC-05`, `RI:INT-02`, `RI:V11-01`, `RI:V11-16`. V11-01 đã có bản đồ source, artifact và các ID local trên 74afa05; còn adoption và migration theo sổ. Đính tệp Original đúng hash hoặc disposition theo path được phép. Chốt signed cash/FX gốc và scope transport hoặc pilot được yêu cầu. Giữ `TAG-08` disabled và `INT-09` profile-gated cho các tuple chưa đủ authority. |
| OMA và owner profile | OKX/Binance snapshot đã đủ để kiểm bậc margin và quota mô phỏng. POL-03/POL-08 có bằng chứng hành vi từ chối khi thiếu giờ kích hoạt hoặc kênh được xác minh. Phạm vi exact venue/account, Original, WFO đại diện, Nautilus và signed RI/APF cash giữ cổng theo 10 nhóm trong sổ. Full BAR1M còn cần producer công khai nối cadence, dữ liệu theo vai trò, path nội phút và continuation với hồ sơ dữ liệu đã cấp quyền. |

Owner bàn giao artifact, hash, quyền đọc và oracle cho claim
bắt buộc. Guard của profile có thể chứng minh hành vi từ chối,
cùng disposition được ký theo guide. RI-10 production giữ
`PLAN_ONLY` ở tuple joint chưa đủ điều kiện. RI-F giữ zero
looks và outcomes theo gate riêng. ALC-05 và các claim
execution được đưa vào scope chứng nhận giữ exit tương ứng.
OMA 7, 8 và 10 vẫn cần quyết định owner theo scope ghi trong
sổ dù không góp hàng vào số đếm 23. Scope thu hẹp cần
maintainer duyệt, kèm lỗi đã ghi và hướng xử lý tương thích.
[Danh sách đầu vào theo owner](convergence-owner-evidence-join.json) ·
[RI-F protocol](ri/ri-confirmation-protocol.json)

Gói duyệt lượt kế tiếp ghim các ca local còn thiếu với
16 MiB lưu thêm trong trần 640 MiB đã duyệt. Hồ sơ nêu
oracle và nguồn runner cho từng lane, đầu vào RI tối
thiểu, và hai quyết định riêng về BAR1M và Nautilus.
[Gói duyệt lượt kế tiếp](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md)

### Điều kiện gửi CI

RI signoff 01, 12 và 29 dùng A117 cho bước kiểm pin local.
A108 giữ bằng chứng artifact của nó. Đối chiếu lại 501 ID
installed ở mỗi wheel và 130 ID source-only. Tập source
không giao tập installed. Sáu ID chung A088/A089 tính một
lần. Cây nguồn archive khớp lượt chạy gốc, không nạp native.
[Liên kết RI trước CI](ri/convergence-pre-ci-signoff-evidence-successor.json)

Trước dispatch, hoàn tất cổng kỹ thuật local và ghi disposition
có thẩm quyền cho các điều kiện bắt buộc của owner. Xin người
dùng duyệt riêng commit, tree, scope và hai workflow. Kết quả CI
được đính vào các phần phụ thuộc run của RI signoff 1, 11, 12,
19, 27, 28 và 29 sau dispatch. Release giữ quyền quyết định
riêng. Cổng gồm `CI` và
`Native Event API 0.4 Gate` trên CPython 3.11, 3.12 và 3.13.
Ref được đề xuất là `integration/q121-ri-oma-convergence`.
Khi dispatch, cả hai workflow nhận `expected_commit` và
`expected_tree` từ gói đã duyệt. Bước chung so pin với
checkout và `GITHUB_SHA` trước setup, rồi kiểm lại trước
lưu artifact. `checkout.txt` có hash và ghi cả pin được
duyệt lẫn pin thực tế. A117 đạt 11 ca local cho wiring của
hai workflow, ca input thiếu hoặc sai, và hai layout
artifact. Chưa xác minh dispatch từ xa của khai báo mới.
Mỗi job giữ đúng core wheel, sdist, native wheel, SHA/tree đã
checkout, Python và kết quả kiểm source/installed. Bước local
đã qua hai layout và bốn đối chứng thiếu hoặc sai vết nguồn.
Workflow CI chính tách hai suite capture chronology và giữ capture
tổng hợp theo matrix. Chứng nhận dùng lượt dispatch có archive
đúng SHA và tree. So SHA/tree của từng job với pin được duyệt.
Original, Nautilus và hai roster W04/W03/P3 cài đặt giữ biên nhận
riêng của lane tương ứng. Nếu không dispatch được, ghi tình trạng và
giải quyết đường giữ artifact trước khi đóng cổng. Release và
publish cần các đường dẫn capture riêng khi tới gate phát hành.
Chỉ push ref, mở draft PR hoặc khởi chạy CI sau phê duyệt riêng
của người dùng.
[Điều kiện và hồ sơ cần giữ](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_GOAL_APPROVAL_V1_VI.md#e--ci-thực-trên-ứng-viên-đạt-exit)
[Biên nhận A117](convergence-ci-dispatch-pin-receipt.json)

### Lưu và xác minh sáu archive của cổng CI

Chốt nơi lưu và pin cùng gói duyệt E. Mốc trước A118 giữ
536.870.912 byte. Một bộ ba gói A090
chiếm 12.831.420 byte. Sáu bộ cùng cỡ cần 76.988.520 byte
trước log. Đây là ước lượng từ build local CPython 3.12.
Dùng kích thước thực tế của từng archive trước khi tải
và duy trì dự phòng 5 GiB. Trần 640 MiB đã duyệt giữ
112 MiB riêng cho sáu archive và log CI. Comparator Nautilus
cần nơi lưu riêng hoặc tăng trần theo gói C2.

| Gate | Hồ sơ xác minh mỗi job |
| --- | --- |
| CI | Artifact `quantbt-ci-cp<version>-attempt<N>` cho 3.11, 3.12 và 3.13. Kiểm layout với native riêng và giữ chronology capture theo workflow. |
| Native Event API 0.4 Gate | Artifact `quantbt-native-event-cp<version>-attempt<N>` cho cùng ba phiên bản. Kiểm layout có native trong staged verification. |
| Cả hai | Ghi repo/ref, event, run ID, job, attempt và kết quả. So `head_sha`, pin và checkout thực tế trong `checkout.txt`. Xác minh `SHA256SUMS` bao đủ ba gói, hai receipt và `checkout.txt` với mỗi file đúng một dòng. So tiếp gói đã build với staged và installed receipt, gồm ELF. Giữ log terminal và các lỗi/rerun được chọn làm chứng cứ. |

Gói dispatch chỉ đề nghị đúng hai workflow trên ref hội tụ.
Draft PR vào `dev` có thể kích hoạt thêm workflow QMS hoặc
Native Platform theo đường dẫn thay đổi. Trình quyền cho
PR trong lần duyệt tương ứng. Các giới hạn trên là đối
chiếu source và kích thước local, số byte hosted còn chờ
run được duyệt.
[Bước lưu archive](../../.github/actions/retain-ci-gate-evidence/action.yml) ·
[Trình xác minh gói](../../tools/check_ci_gate_artifacts.py)

### A133 · APF renderer và vòng đời opportunity trên hai bản cài A090

Direct và rebuilt đều đạt năm ca Q121 W03/M07 và 18 ca RI.
Biểu đồ APF kiểm NAV theo đơn vị và tiền thực, drawdown 125%,
điểm đứt khi thiếu giá hoặc đổi segment, và trạng thái thiếu
dòng tiền. Hai ảnh sáng/tối 2.100 × 1.350 trùng từng byte giữa
hai role, dùng Agg và font DejaVu Sans đã ghim. Giữ đủ bốn
ảnh trong archive. Phạm vi ảnh này bổ sung M07. SVG/PDF và
các family kết quả khác giữ điều kiện riêng.

RI kiểm mẫu số theo toàn bộ opportunity, fill trước hiệu lực
hủy nhưng báo về muộn, từ chối fill ở hoặc sau điểm hủy và bảo
toàn protective unwind. Hai ca giới hạn báo cáo đạt ngưỡng
25.915 và 62.216 byte. Đính evidence tổng hợp cho signoff 20/24.
Sổ 501 installed và 130 source lịch sử giữ scope riêng. ALC-05
Original và 29 signoff vẫn mở, RI-F zero looks.

Một worker tuần tự, 42,53 giây, RSS cao nhất quan sát
325.926.912 byte. Cả hai nhóm giữ zero native import, financial
replay, optimizer và holdout. Cleanup kiểm archive ảnh, hash và
chỉ thu hồi scratch A133.
[Biên nhận A133](convergence-a133-render-and-opportunity.json)

### A134 · Reader VALUATION_ONLY từ chối clock mẫu hợp lệ

Cặp A090 từ chối cả tám lần đọc W6/END-08 trên hai chế độ
feedback và hai arm. Native đã trả observation history hoàn
chỉnh. Khôi phục tám checkpoint giữ được raw observation của
cả hai arm và xác nhận ledger cùng report khớp A130B. Tại C2,
row đầu xung đột có identity `[1,71,1]` và bốn clock
`[120000000000,120000000000,120000000000,120000000020]`
theo thứ tự sampled, economic, available và received.

Ở C3, nhánh dương có hai microstep cùng clock. NAV từ 20.000
xuống 19.997 ở microstep match và client nhận fill 3 @ 101
tại C3+20 ns. Nhánh zero giữ NAV 20.000 và reserve 303.
Validator adapter chấp nhận mẫu tại availability. Reader
dùng chung lại đòi sample ở hoặc sau client receipt. Giữ
cả hai clock và nguyên byte evidence khi sửa.

| Requirement và route | Symbol và owner | Thứ tự, phép thử và exit |
| --- | --- | --- |
| OMA W6/END-08 `result.fixed_fact_valuation`; Q121 WFO và kiểm downstream RI/APF | `metrics/_financial_wfo_evidence.py::_validate_rows` thuộc Q121 financial metrics. OMA giữ định nghĩa fixed-fact và clock oracle, RI/APF rà tác động readback. | Q121 và OMA ghi xác nhận trong phase report. Đồng nhất kiểm thứ tự clock theo adapter, giữ kiểm causal boundary của capital. Rerun A134 từ checkpoint đã ghim trên hai core wheel, control từ chối mẫu trước availability hoặc receipt tới trước availability, SDK/valuation, WFO và reader RI/APF. Ghi core/native tuple, raw clocks, hồi quy và cleanup. |

Checkpoint nhánh nguồn tại lần rà gồm Q121 `95d4679`
với `upgrade/implement.md` đang sửa và một guide RI
untracked, RI `3000958` sạch, OMA `26aaa56` sạch. Merge
base của mỗi nhánh với hội tụ là chính HEAD nêu trên.
Runtime vẫn là `74afa05`. Chờ xác nhận scope owner cho
shared reader. Biên nhận giữ cả lỗi constructor A134,
lỗi reader A134B, lỗi biến cục bộ A134C sau khi đã thu raw
dương, và đối chứng zero A134D. Cleanup kiểm và thu hồi
scratch của cả bốn lần. W6/END-08 hiện có lỗi sản phẩm
được tái hiện. [Biên nhận A134–D](oma/convergence-a134-fixed-fact-clock-refusal.json) · [Quy tắc owner](../../upgrade/QUANTBT_PARALLEL_OMA_HANDOFF_V1_2_VI.md#5-giao-thức-phối-hợp-ba-nhánh)

### RI · Bảng điều kiện cho 29 signoff

Đối chiếu từng dòng với Step 58 và guide V1.2 §13.3.
Bảng ghi điều kiện và bằng chứng trước CI, phần phụ thuộc
kết quả của bảy signoff, cùng owner cần ký cho phạm vi phát
hành. A129/A133 được đính theo đúng scope local. Tất cả 29
signoff giữ trạng thái OPEN. RI-10 production giữ PLAN_ONLY.
RI-F giữ zero looks theo hồ sơ riêng.
[Bảng điều kiện RI](ri/CONVERGENCE_SIGNOFF_GATES.md)

### A135 · SVG/PDF và ca carry không có fill của APF

Cả hai wheel A090 dùng public APF producer và
APFResult.plot trên hai fixture tổng hợp đã đăng ký.
Ca dòng tiền sáng giữ NAV theo đơn vị, tiền thực và
drawdown của A133. Ca carry tối giữ NAV 900 → 930,
PnL 30, không có dòng tiền ngoài, TWR 1/30 và drawdown
5/932. Chỉ số dựa trên giao dịch trả null. Phần ghi
sổ native thuộc phạm vi nghiệm thu riêng.

Desktop một trang 1.008 × 648 pt. Mobile hai trang
518,4 × 792 pt giữ đủ panel. Kiểm artwork SVG qua XML
và kích thước của từng trang PDF qua Poppler đã ghim.
Các lần thử ghi đè trả lỗi và giữ nguyên file cũ. Đã
giữ 10 tệp SVG/PDF, kết quả APF, log và hash. Cả hai
role khớp số liệu và cấu trúc. M07 có thêm phần APF
SVG/PDF và no-fill trên A090. Các family kết quả
financial/WFO vẫn cần biên nhận theo scope cuối.

Một worker, 28,07 giây, RSS cao nhất 275.939.328 byte.
Cleanup chỉ thu hồi scratch A135.
[Biên nhận A135](q121-16/convergence-a135-apf-vector-exports.json)

### A136 · Archive và generation Quick/Research trên A090

Mỗi bản cài đạt sáu case từ roster RI lịch sử. Quick
giữ số liệu, refs và partial coverage khi đọc archive
directory. Cold reopen kiểm budget, hash, symlink và
từ chối ghi đè. Hai ca Quick/Research kiểm export
gắn đúng generation khi thư mục cha bị dời. Research
từ chối request sai hash hoặc trường lạ trước render.

Một worker, 18,10 giây, RSS cao nhất 188.563.456 byte.
Cleanup rà 173 tiến trình, kiểm 626 hash và thu hồi
2.166.784 byte cùng 429 inode. Giữ hai JUnit, role
origin, log và receipt. Đính signoff 20/28 theo scope
tổng hợp. Publication retry qua CLI, Research CLI và
quyền đọc production giữ phạm vi nghiệm thu riêng.
[Biên nhận A136](ri/convergence-a136-archive-transport.json)

### A137 · CLI thật của Quick publication và Research

Mỗi wheel đạt hai ca CLI đã đăng ký. Quick giữ CURRENT
trong lúc ghi ngắn hoặc gián đoạn, đọc đúng generation
sau retry và từ chối marker sai. Research đọc request
đã seal và xuất đúng các byte JSON, Markdown, manifest
và COMMITTED của API. Bốn tiến trình CLI kiểm exact
core/entrypoint origin trong chính tiến trình con.
Stdout và từng payload archive khớp giữa hai role.
Giữ hash riêng cho từng ZIP, kèm manifest theo file.

35,01 giây, một owner và tối đa một CLI con đồng thời.
Peak RSS theo cây 370.290.688 byte. Cleanup rà 174
tiến trình và kiểm 656 hash, thu hồi 1.404.928 byte
cùng 259 inode. Bổ sung signoff 20/28 theo scope
tổng hợp. Production custody, Original và chữ ký
RI giữ điều kiện trong bảng signoff.
[Biên nhận A137](ri/convergence-a137-installed-cli-transport.json)

### Q121 · Gắn bằng chứng A127–A135 theo từng field

Đã đọc lại 74 tham chiếu file và khớp bốn field với
dòng guide, pointer của sổ hiện hành và hai wheel A090.
A121-17 ghép đúng ca contribution công khai với các
đối chứng ngưỡng. A121-24 gắn tính bất biến và số liệu
renderer APF. R121-16 và ACC-08 gắn giới hạn sở hữu
hữu hạn cùng checkpoint committed của StudySink khi
ghi lỗi. Hai field tài nguyên dùng chung biên nhận
A132 và chỉ tính ca thực thi một lần.

Sổ giữ nguyên 310 clause, 734 field, 96 work package
và 19 follow-up. Cổng đầy đủ ACC-09/12, so sánh
portal/score, profile OOM và R07 soak vẫn theo scope
đã đăng ký. R05 giữ INCONCLUSIVE_BENCHMARK.
[Đối chiếu bốn field](q121-16/convergence-a127-a135-field-attachments.json)

### E · Đọc default ref và định danh workflow trước khi trình duyệt

Origin xác nhận default là main ở d0e6bf8 và dev ở
a443138. Tại lần đọc, ref hội tụ chưa xuất hiện trên
origin. Hai file workflow có workflow_dispatch trên
default. Bản trên nhánh hội tụ có hai input bắt buộc
expected_commit và expected_tree, khớp byte với A117.
Cả hai workflow giữ CPython 3.11, 3.12 và 3.13.

GitHub yêu cầu file workflow hiện diện trên default và
cho chọn ref để chạy thủ công. Gói E vẫn cần xác nhận
hai workflow hoạt động trên đúng ref sẽ duyệt, rồi giữ
metadata và checkout receipt của sáu job. Lượt này chỉ
đọc ref qua Git. Hosted CI có 0 lượt dispatch.
[Biên nhận ref](convergence-ci-ref-readback.json) · [GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_dispatch) · [Tham số dispatch](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)

### A138 · Financial terminal và WFO qua renderer cài đặt

Cả hai wheel đọc packet CLAIM_PAID đã niêm phong của
A120 và chạy quick_plot. NAV 218, giá trị sau điều chỉnh
collateral −382, các số dư theo currency, vị thế, nghĩa
vụ đã trả và receivable bằng 0 khớp dữ kiện gốc.
Biểu đồ giữ trạng thái TWR không khả dụng vì packet
thiếu panel lợi suất. Một ca financial có 10 trang mỗi role.

Hai bản cài cũng render graph WFO lịch sử 2 × 19 ở hai
theme và hai kích thước, 14 trang mỗi role. Đã kiểm
fold, tham số và giá trị IS/OOS/decay, artist, bảng và
geometry. Dữ kiện artist khớp từng byte giữa hai role.
Graph vẫn thuộc producer lịch sử. Cần riêng chứng cứ
producer WFO trên artifact cuối theo scope chứng nhận.

Một worker, 48,24 giây, peak tree RSS 337.223.680 byte.
Zero native import, tài khoản mới và optimizer. Giữ
JSON artist, provenance và log, cleanup kiểm 84 hash
và thu hồi 53.248 byte.
[Biên nhận A138](q121-16/convergence-a138-cold-result-renderer.json)

### A139 · PnL native theo cent và census cohort RI

Mỗi wheel đạt hai ca fill_replay công khai trên account
tổng hợp. Sáu fill tạo ba episode +1 tỷ, +0,01 và −1 tỷ.
Cả cửa sổ full và carry-in giữ PnL ròng 0,01, số dư
available 1.600 → 1.601 cent và hai trên ba episode
thắng. Profiler đếm đúng hai native batch mỗi role.

Tiến trình RI riêng dùng reducer canonical giữ campaign
chưa hoàn tất và từ chối cohort thiếu thành viên đã đăng ký.
Đính hai phạm vi kỹ thuật vào signoff 04/19. Chứng cứ
same-account signed cash, FX và census thực tế vẫn cần
hồ sơ của ledger owner và custodian.

23,46 giây với một worker tuần tự, RSS cao nhất
206.733.312 byte. Giữ JUnit và origin/call receipts.
Cleanup kiểm 635 hash, thu hồi 20.480 byte và năm inode.
[Biên nhận A139](ri/convergence-a139-native-cents-and-ri-cohort.json)

### A140 · SDK legacy và ABI trên cặp cài đặt A090

Probe A058 trên mỗi wheel xác nhận 50 chữ ký, 571 export,
9 public import và 16 lượt backtest coarse qua bốn kiểu
gọi. Kết quả default/funded và report khớp predecessor.
Trong các phép gọi legacy, không phát sinh lower-bar
read hoặc preparation. Mỗi role đọc live ABI một lần
sau probe, khớp descriptor và ELF đã ghim. Zero native
account và zero dữ liệu thị trường mới.

Trong 244 module đã đối chiếu, bundle và execution_trace
có delta. Đối chứng parent và minute được khai báo biết
trước close trả BAR_KNOWN_BEFORE_CLOSE. Trace giữ 38 hàng ở đối chứng bằng nhau và bắt sai khác
NAV cùng biến thể thiếu một hàng. Scope đóng witness local của SDK-02/14
cho các route legacy đã đo. Review migration và artifact
cuối vẫn theo cổng owner.

Lượt preflight đầu lưu lỗi guard do hai fixture CI ngoài
scope A140 đã đổi. Sau khi xác minh đúng hai path, lượt
chính đạt trong 23,20 giây với peak RSS 308.248.576 byte.
Cleanup rà 172 PID, kiểm 610 hash và thu hồi 1.368.064 byte
cùng 51 inode. Giữ raw probe, kết quả trace và descriptor.
[Biên nhận A140](oma/convergence-a140-sdk-compatibility.json)

### A142 · Funding qua native capture và APF trên cùng request

Hai wheel đạt hai ca registered recorded-fill accounting
và từ chối gắn kết quả vào request sớm hơn. Mỗi role
thực thi đúng hai batch native, hai fill/account.
Entitlement giữ clock economic 10, available 20,
received 21 trên request. Native dùng −2 lot tại
entitlement và ghi khoản payment +20 cent tại 22.
APF giữ NAV 1.000,2 đúng cutoff 30 cùng digest request.

Biên nhận tách NAV terminal khỏi ledger đầy đủ.
APF trả financial_reconciliation=false và từ chối
ghép với request cutoff 20. Luồng rộng nối debt/FX
và census có chữ ký với cùng tape RI vẫn mở.
Giữ raw native carry trace, APF projection và JUnit.

16,32 giây, peak RSS 209.870.848 byte. Cleanup rà 173
tiến trình, kiểm 620 hash và thu hồi 12.288 byte.
[Biên nhận A142](q121-16/convergence-a142-native-apf-funding.json)

### A141 · Hedge partial, phí, funding và restore cùng tape

Mỗi wheel A090 đạt 26 ca public native của OMA INT-06.
Vị thế hedge cuối là −29.700 lot khi trừ phí bằng base
và −30.000 khi trừ phí bằng quote. Entitlement tại 21
giữ đúng −20.000 lot. Late fill có effect tại 22, client
nhận 24. Funding ghi một lần tại 23, +20.000 quote count.
Cancel có effect tại 24, client nhận 26. Đối chứng đổi
funding tương lai giữ nguyên prefix, payment thành 40.000.

Mỗi role đạt bốn ca warm, bốn checkpoint mới và bốn
checkpoint nguyên byte của A060 trên tiến trình detached.
Ở mỗi lần restore, giữ ba fill inherited và đúng một
fill suffix. Oracle độc lập khớp ledger, phí và clock.
Kết quả áp dụng INT-06 và VAL-01/05 cho tape đã đăng ký.
Debt/FX và hồ sơ đồng nhất tài khoản RI/APF giữ cổng
authority riêng.

53,75 giây, một worker, peak RSS 224.604.160 byte.
Archive giữ nguyên byte của raw JSON và checkpoint
sau giải nén. Cleanup rà 177 tiến trình, kiểm 655 hash
và thu hồi 3.162.112 byte cùng 36 inode.
Reviewer RI kiểm độc lập 19 archive và 47 file đã bảo
vệ. Tám packet mới trùng hash packet A060 tương ứng,
16 kết quả detached khớp theo cặp. Các bucket nợ trong
fixture đều bằng 0, nên debt/FX có cổng scope riêng.
Đã gắn đúng tám SHA đó vào RI /135. Funding, cancel,
số fill và đối chứng sửa event lịch sử khớp từng hàng
với A141. Đây là cùng tape và receipt của lượt rà RI
lịch sử. Reader RI/APF hiện hành giữ cổng riêng.
[RI /135](ri/ri-full-closure-p12-oma-joined-hedge-cold-readback-135.json)
[Biên nhận A141](oma/convergence-a141-hedge-funding-and-restore.json)

### A145 · Restore nguyên checkpoint /79 có nợ ngoại tệ

Hai wheel A090 cùng đạt isolated và pooled cross.
Tám tiến trình độc lập dùng packet và imported prefix
nguyên byte. Cut giữa giữ hai fill kế thừa và thêm
hai fill. Cut cuối giữ bốn fill kế thừa, nhận receipt
tại 36 và zero fill mới. Tổng tám lần restore và tám
lần append, zero chạy lại tiền tố.

Scope-23 giữ available 890, nợ quy đổi 72 và baseline
818. Lãi bốn đơn vị ngoại tệ có FX 8 lúc accrual
và 4 lúc payment. Hai action giữ +111 tại receipt 36
và −99 tại 33. Kết quả và clock khớp hai luật margin
của route recorded V6. Đối chiếu RI/APF signed cùng
account và các profile khác vẫn cần hồ sơ owner.

66,43 giây, một worker, peak RSS 221.384.704 byte.
Cleanup rà 173 PID, kiểm 662 hash, thu hồi 32.768 byte
và tám inode. Biên nhận giữ nguyên packet và receipt.
[Biên nhận A145](q121-16/convergence-a145-foreign-debt-detached-compatibility.json)

### A144/A144B · Nợ ngoại tệ và FX trên route public

A144 chạm giới hạn 65 giây ở mỗi wheel với profiler
toàn tiến trình, trước khi có JUnit. Đã giữ cả hai
biên nhận timeout và cleanup. A144B giữ nguyên bốn
selector, fixture và assertion, gỡ profiler và thêm
stack trace có timeout. Cả hai wheel đạt đủ bốn ca.
Lần chạy lại ghi giới hạn call theo fixture, chưa đo
lại từng invocation. A145 giữ số đo detached riêng.

Hai ca restore giữ phụ thuộc giữa principal, interest,
FX vintage và clock nhận payment trên isolated/pooled
cross. Ca FX stale từ chối dùng quote tương lai cho
accrual cũ. Ca rounding dùng đúng holding ròng theo
currency và giữ available 436, debt 24, baseline 412.
Điều kiện ký RI/APF cùng tài khoản và tuple venue thực
tiếp tục theo hồ sơ owner.

56,71 giây, peak RSS 221.626.368 byte, một worker.
Cleanup A144B kiểm 87 hash, thu hồi 4.096 byte và
một inode. Giữ JUnit, origin, log và các receipt lỗi.
[Biên nhận A144/A144B](q121-16/convergence-a144b-foreign-debt-causal-fx.json)

### D · Rà độc lập biên nhận nợ ngoại tệ

Reviewer RI đối chiếu đủ 863 thành phần mỗi bản cài
A090, core ABI 0.5, Native API 0.4 và ELF đã ghim.
Đã so bảy tệp fixture với /79 và khớp 12 đường dẫn
packet/sidecar. A144 giữ cả hai timeout. Hai JUnit
A144B xác nhận bốn ID đạt mỗi vai trò. A145 xác
nhận tám tiến trình detached và receipt payment tại 36.

Ba cleanup giữ trạng thái custody với 72/87/662 hash
theo lane. Phạm vi review là fixture recorded V6 trên
hai luật margin. A144B giữ số lần gọi thực tế ở
NOT_CAPTURED. Signed readback cùng tài khoản, các
profile restore khác và chứng nhận CI còn exit riêng.
[Biên nhận rà độc lập A144B/A145](q121-16/convergence-foreign-debt-independent-review.json)

### A146 · MARKET tại Open và OCO khi hai mức đều chạm

Hai vai trò A090 cho 14 ledger Rust giống nhau. V3 với
Open 100, Low 99 thoát tại 100. Low 60 thanh lý trước
lệnh. V4 giữ fill OPEN 100 ở cả hai Low và thanh lý
đúng OPEN khi giá mở giảm xuống 60. OCO V3 đổi winner
theo thứ tự nhập. V4 OHLC thắng TP 105 và V4 OLHC
thắng SL 95, độc lập với thứ tự nhập, phí .082/.078.
PnL ròng +4,918/−5,078 trên cùng IM. Cảnh báo V2/V3
nêu rõ thứ tự matcher, V3 nêu thêm ảnh hưởng của
liquidation trên cả nến. Giữ route chrono khai báo
clock mở và path cho các yêu cầu này.

Source đạt 23 ca đầu và 19 ca disclosure sau góp ý.
Cleanup giữ lỗi prelaunch, giữ raw và tháo 528 pyc
phát sinh trong hai site do chạy Python `-I` thiếu
`-B`. Đã xác minh lại đủ 863 thành phần có hash trên
mỗi vai trò, quan sát thu hồi 12.066.816 byte. Receipt
Original 10.000 nến không có ở đường dẫn được cung cấp.
Phạm vi fixture 3 nến giữ claim theo từng mô hình.
[Biên nhận A146](q121-16/convergence-a146-open-oco-causality.json)

### A147B · Sửa reader fixed fact A134 trên source

Q121 metrics và OMA cùng rà bản sửa tại
`_financial_wfo_evidence._validate_rows`. Maintainer
duyệt sửa local trên lane hội tụ. Giữ
`economic <= available <= received` và `available <= sampled`.
Một mẫu exchange có thể đi trước receipt của client.
Sentinel, thứ tự mẫu, boundary và guard capital giữ
theo typed schema. Lượt đầu thiếu fixture path khi
collection. A147B đạt đủ 85 ca trên source với ELF
A090, gồm ca exchange hợp lệ và hai ca từ chối sai
clock. Exact A134 từ checkpoint trên hai wheel mới
và adoption phía owner giữ biên nhận riêng.
[Source A147B](oma/convergence-a147-a134-source-reader.json)

### A143–C · Mode 4 cùng fixture và kết quả đọc lại

Hai vai trò A090 chạy đúng một lần trên 366 bars tổng hợp,
hai fold, hai đề xuất mỗi fold. Tổng 8 đề xuất. Direct lưu
bảng fold, lineage và công việc thực đo. Codec chưa lưu hai
alias của cùng research audit artifact. Rebuilt giữ toàn bộ
graph có typed artifact, rồi worker dừng trước render vì
decoder nhận tuple từ object thay vì list từ JSON. Giữ cả
hai lỗi trong biên nhận. A143C nạp đúng gzip JSON có hash,
khôi phục identity của hai alias và 10 bảng audit. Bảng fold,
work và ba trang artist khớp phần direct đọc lại được. Các
lượt đọc lạnh ghi zero lượt WFO hoặc đề xuất mới. Chứng cứ
direct chưa đủ cho parity toàn object và render trên object
đang sống. Giới hạn fixture Mode 4 giữ riêng với R05 Mode 1.
[Biên nhận A143–C](q121-16/convergence-a143-mode4-producer.json)

### A149 · Core mới và restore A134 trên artifact

Ứng viên source `076a486`, tree `3d5df51`. Hai core
wheel giống từng byte, 843 tệp package, 848 RECORD
mỗi wheel. Sdist trực tiếp là nguồn của wheel dựng lại.
Giữ thêm sdist phụ do hook cũ tạo. ELF A090 và ABI giữ
theo pin. Lượt build đầu thiếu setuptools. Đã dùng
đúng backend offline từng được ghim ở A090. Hai wheel
đạt 104 ca installed mỗi vai trò.

A149 lưu 8 raw restore trước khi trùng tên file ghi
valuation. A149B dùng output riêng, giữ FAIL cũ và đạt 8
restore trên đúng packet, hai feedback mode, zero fresh
root. NAV dương 20.000 → 19.997 ở hai microstep tại C3
với receipt đến C3+20. Zero volume giữ 20.000. Chain,
grid và finalization sai giữ typed refusal. Đã thu hồi
145.063.936 byte và 6.398 inode ở cleanup parent. Các
consumer tạm cần cài lại khi kiểm tiếp. C1.1 và Original
giữ exit riêng.
[Biên nhận A149/A149B](oma/convergence-a149-a134-installed-reader.json)

### A150/A151 · Retire V3 tại SDK và planning

Ứng viên `06aa0eb`, A090 ELF. V3 canonical, alias,
engine version, numeric/typed clock trả `EVENT_V3_RETIRED`.
V2 vẫn là close mặc định đã công bố. V4 dùng profile
với giờ mở UTC và OHLC/OLHC khai báo. Archive V3 còn
đọc được đúng identity và chuyển tape qua công cụ hiện có.

Source A150 đạt 62 ca SDK/prepared và 5 ca V4, hóa đơn
cuối 29 ca gồm E08. Giữ lượt đầu lỗi. A151 dựng hai
wheel giống từng byte. Mỗi vai trò đạt 4 từ chối ngay
tại facade và 10 ca khớp V4, gồm open exit, true open
maintenance và OCO. JSONL hai vai trò trùng byte.
Thu hồi 133.668.864 byte và 5.506 inode, giữ artifact,
raw, FAIL và dependency. Hosted CI và release còn gate
riêng. Các selector V3 lịch sử sẽ được phân loại theo
migration hoặc artifact gốc khi chốt CI.
[Biên nhận A150/A151](q121-16/convergence-a150-a151-v3-retirement.json)

### A152 · Hồi quy theo phần thay đổi sau retire V3

Dùng lại core A151 `06aa0eb` và A090 ELF. Mỗi wheel đạt
37 ID giống nhau, gồm 25 Q121, bốn RI và tám OMA.
Chuyển bốn module P0/Phase 52a sang clock hiện hành
cho các invariant accounting, trace, preparation và
planning. Giữ assertion, clock lịch sử và các oracle
đặc thù V3. RI chạy native event V5 và native target
với fixture tổng hợp. OMA chạy retained valuation,
late mark, feedback và checkpoint. A149B giữ cold
evidence A134 trên tuple trước.

Direct 14,16 giây, rebuilt 9,72 giây, RSS cao nhất
242.324 KiB. JIT tắt cho oracle local, native Rust
thực chạy. Giữ 103 file fixture mỗi vai trò trong
archive giống từng byte. Reviewer RI đối chiếu riêng
ID, nguồn tổng hợp, artifact và file hash. Cleanup thu
hồi 57.442.304 byte
và 2.200 inode. Phase 78 và architecture source đạt.
Lượt này không dựng lại artifact và không tiêu ngân
sách benchmark hoặc optimizer. Hai workflow và các
chữ ký mandatory trước E giữ điều kiện theo plan.
[Biên nhận A152](convergence-a152-retirement-delta.json)


### A153 · Chọn test hiện hành và lịch sử sau retire V3

Hai workflow dùng danh sách theo từng ID. 26 file có 922
ID, gồm 233 hiện hành và 689 lịch sử. Roster giữ 136
Native Event, 450 Mode 5, 102 reactive/WFO và một numeric
visible-row. File và ID có hash, kiểm coverage nguyên bộ,
giao rỗng, shard toàn lịch sử và shard thực sự rỗng.
[Roster](../../tests/v3_history_roster.json)

A153 đạt 807 ID hiện hành riêng biệt trên source tương đương
A151 `06aa0eb` với A090 ELF. Test đòi dispatcher dùng JIT.
Fixture SPI V2 dùng các giá trị phí, funding và slippage biểu
diễn chính xác ở hệ nhị phân, giữ exact summary assertion.
Lưu lượt lỗi và timeout. A151/A152 giữ bằng chứng installed
hai vai trò trên đúng artifact. Core, Rust, ABI và packaging
giữ cùng nội dung.

Lượt A090 dùng CPython 3.12 cô lập và kiểm hash toàn bộ
package members trước và sau. Năm ca lịch sử đạt. Với A090
chỉ dùng selector Native Event hoặc numeric visible-row đã
đăng ký trong roster. Chạy `tools/run_v3_history.py --help`
từ môi trường đã ghim với `python -I -B` để truyền hai wheel,
site cài, danh sách ID và đường dẫn outputs mới. Các nhóm
Mode 5 và reactive/WFO còn lại dùng custody của từng lượt
gốc. Không cộng 689 ID vào số test đã chạy lại. [Công cụ replay](../../tools/run_v3_history.py) ·
[Mode 5 producer](../mode5/M5_11_CONTINUOUS_EVENT_PROVIDER.md) ·
[Mode 5 transaction](../mode5/M5_11_6_NATIVE_TRANSACTION_CLOSURE.md)

Cleanup đối chiếu 187 PID, giữ 241 file fixture trong archive và
thu hồi 4.743.168 byte cùng 309 inode. Các lượt giữ 1.393.864
byte, dùng 195,64 giây tiến trình và RSS đỉnh 379.832 KiB. A153
đạt exit local của roster và delta bị ảnh hưởng. Gói B2
ghi Q121 R05, OMA C1.1 và RI V11-01/INT-02 chờ chữ ký hoặc
đầu vào nguồn đủ quyền. Gate E và review release giữ bước
riêng. [Biên nhận A153](convergence-a153-v3-roster.json) ·
[Hồ sơ ký trước CI](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b2--gói-xác-nhận-phạm-vi-và-hồ-sơ-mandatory)


### A154 · Xác minh hồ sơ owner trước CI

A154 kiểm hai lần 160 file và đối chiếu register 714
requirement trên checkpoint `754156f`. Core, sdist,
native và ELF khớp các pin A151. Đầu vào runtime và
packaging giữ nguyên. Review đọc lại 36 đầu vào lưu của
A096 và xác minh A152/A153. Sổ giữ 29 signoff RI, bảy
hàng cần kết quả E khi áp dụng và 23 ID OMA ở 10 nhóm
authority. Không có scratch phải dọn. [Biên nhận A154](convergence-a154-owner-evidence-readback.json)

A154 hoàn tất readback kỹ thuật. Quyết định R05, phạm vi
OMA và V11-01 cùng custody INT-02 còn theo B2–B3.
[Hồ sơ xác nhận](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b3--kiểm-hồ-sơ-b2-trên-ứng-viên-hội-tụ)


### A155–A157 · Kiểm theo scope trên A151

RI đạt 9 ID mỗi vai trò A151, nối đúng cửa sổ V11-01
và cold controls từ A096. Giữ fail budget cài đặt đầu
và đạt rebuilt khi dùng lại bản cài đã xác minh.
[Biên nhận RI](ri/convergence-a155-v11-01-installed-readback.json)

Q121 đạt hai ID ACC-09 mỗi vai trò. OMA đạt ví dụ V4
Rust/OLHC và archive APF V1 mỗi vai trò. Ca reset raw
A157 đạt hai biến thể với clock V2 trên ELF đã ghim.
Tất cả cleanup đã kiểm hash và giữ raw. Hồ sơ scope
và authority bắt buộc tiếp tục theo gói B2–B3.
[A156/A157](convergence-a156-acc09-sdk15-installed.json)


### A158 · Chốt phạm vi Q121, OMA và RI

Đã áp dụng chỉ thị maintainer trên `736da76` và cặp
A151/A090. Q121 giữ R05 `INCONCLUSIVE` và giới hạn
claim hiệu năng. OMA giữ phạm vi mô phỏng và loại C1.1,
full BAR1M. RI tiếp nhận V11-01 readback hẹp theo
A096/A155. Review xác minh lại hai lần 90 đầu vào, giữ
artifact và bằng chứng đã chạy. [Biên nhận A158](convergence-a158-owner-scope-dispositions.json)

Custody của A01, A04, A06 và Regime Lab giữ từng mục
cho Step 58 #02. Các điều kiện áp dụng của ACC-12,
16.7–16.8 và phần signoff từ CI giữ trạng thái theo
sổ. [Quyết định và điều kiện mở lại](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b4--quyết-định-phạm-vi-theo-chỉ-thị-maintainer)


### A159–A161 · Pre-CI guard, OMA scoped rollback and Q121 cold restore

A159 ran the existing checkout guard offline. The exact commit, event
and tree passed, and four wrong-pin controls were refused. Both workflow
definitions bind required inputs on Python 3.11–3.13.
[Offline guard](convergence-a159-offline-checkout-guard.json)

A160B cold-restored both sealed Q121 paid-expiry packets on each A151
wheel and matched A093. Retains the first failed envelope, no replay of
the prefix, and actual cleanup. Prior rollback remains on its exact
predecessor pair. [Q121 receipt](q121-16/convergence-a160-paid-expiry-readback.json)

The independent OMA technical reviewer qualified the declared modeled
scope. A161 sealed the two existing modeled sealed-feedback cuts on A151
and restored both on A090 with exact continuation, three fills, NAV 20,000
and a wrong-policy refusal. The RI intake retains four open Original
decisions and checks authority before payload access. Hosted gate E
remains open. [OMA review](oma/CONVERGENCE_MODELED_INDEPENDENT_REVIEW.md) ·
[A161 rollback](oma/convergence-a161-sealed-feedback-rollback.json) ·
[RI intake](ri/convergence-int02-source-intake.json) ·
[B5](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#b5--hồ-sơ-original-review-độc-lập-và-kiểm-cổng-trước-ci)


### A162–A164 · First installed checks of the approved B6 scope

A162C verified both fixed-fact checkpoints from A151 on A090. The
complete readbacks agree on retained observations, clocks, admission,
audit header and result identity. Both earlier failed attempts remain
sealed. [A162 and cleanup](oma/convergence-a162-fixed-fact-rollback.json)

A163B passed six public P1 and three native-to-Quick checks per A151
role. Both authentic and both adverse archive payloads match across
roles. A164 passed four modeled venue policy controls and three coarse
SDK-05 checks per role, with exactly eight Optuna proposals and zero
minute preparation per role. The fixtures and raw failure evidence are
retained. [A163B](q121-16/convergence-a163-p1-quick-installed.json) ·
[A164](oma/convergence-a164-modeled-policy-coarse-sdk.json)

The B6 worklists retain applicability and explicit missing-input
status. RI #02 remains pending source authority. Hosted gate E remains
separate. [Q121](q121-16/CONVERGENCE_B6_APPLICABILITY.md) ·
[OMA](oma/CONVERGENCE_B6_APPLICABILITY.md) ·
[RI](ri/convergence-b6-applied-gates.json)


### A165 · Recorded V6 foreign-debt and FX on A151

Both A151 roles passed all four installed tests. Isolated and cross
restore retain the original fixing for principal and interest. Future
repricing is refused when the fixing is stale. Each owner's net foreign
cash is rounded once. Membership and evidentiary authority for actual
accounts retain their existing scope. A145 detached compatibility is
bound to its predecessor tuple. The role installs and exact native ELF
were verified before and after the tests. Host cleanup removed the
two inactive sites and recorded 87,355,392 bytes and 1,828 inodes
recovered. [A165 raw index and cleanup](q121-16/convergence-a165-foreign-debt-a151.json)

The remaining A–D gates are tracked in one checklist under the approved
B6 Goal. Four source authority decisions are still pending at RI Step 58
#02. The hosted workflow package follows the final A–D review and
has a separate exact-checkout approval.
[Remaining B6 checklist](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#danh-sách-chốt-b6-trước-khi-trình-ci)


### A166–A167 · Installed issue, report and legacy SDK checks

The direct and sdist-built A151 roles each passed 119 selected cases:
105 from W04, 10 from W03/P3 and four from the native funding/APF and
Quick FX cutoff boundary. The exact A116 selection has no overlap with
the V3 historical roster. The results retain nine OHLCV warnings per
role and cover their declared fixture scope.
[A166 and role selections](q121-16/convergence-a166-issues-examples-a151.json)

Each role separately passed 16 legacy SDK calls, 50 signature checks,
571 export comparisons and nine public import checks. Legacy calls
performed zero native imports and zero minute work. A separate ABI
read matched the pinned ELF. The allowed signature delta is
`prepare_execution_plan` timing default V3 to V2. Actual fixed-fact,
V4 and profile behavior retains the separate receipts in B6.
[A167 and candidate SDK snapshot](oma/convergence-a167-legacy-sdk-a151.json)

Two reviewed role removals include both attempts' scratch. Total
observed recovery was 96,206,848 bytes and 2,122 inodes. Reuse of
one staged site per role kept the offline install count at two.
Both executions use `dcf490c` and A151/A090. The remaining B6
checklist records scope and owner authority before E.
[Unified plan and B6 exit](../../upgrade/QUANTBT_THREE_TRACK_CONVERGENCE_NEXT_ACT_V1_VI.md#danh-sách-chốt-b6-trước-khi-trình-ci)


### A168–A169 · Exact installed delta and candidate evidence join

A168 passed the same six selected tests on both A151 wheels with the
A090 ELF. It qualifies the named multiplier cases, TWAP deadline, two
modeled campaign cap/restore controls and the V2 static ABI-0.5
endpoint path. The current scope excludes whole-clause promotion from
those fixtures. The two exact host cleanups recovered 87,359,488 bytes
and 1,828 inodes. [A168](q121-16/convergence-a168-public-clause-campaign-a151.json)

A169 audited all 714 namespaced guide entries and 734 Q121 field
pointers. All 843 source members match the exact wheel/sdist artifacts.
The old A159 Bash guard accepted the checked local commit/tree and
refused four wrong pins with identical workflow input hashes. The
independent A167 review normalized the retained SDK results only in
the approved timing default. A149B and A113 keep their recorded
predecessor tuples and named direct dependency evidence.
[Candidate readback](convergence-a169-candidate-input-audit.json)

The Q121, OMA and RI successors bind the latest tests to their clause
and claim scope, with explicit missing authority and release conditions.
RI INT-02 has zero of four sources admitted. Gate E remains gated on
applicable A–D closure and a separately approved exact SHA/tree.
[Q121](q121-16/convergence-b6-q121-issue-clause-join.json) ·
[OMA](oma/convergence-b6-final-scope-review.json) ·
[RI](ri/convergence-b6-a166-signoff-successor.json)


### A170–A172 · Bounded clause tests, RI partition and local handoff

Both A151 wheels passed the registered common-lattice helper and
parent-reserve controls in A170. The former refuses the 0.40
sequential rounding before execution. The latter retains the 3,000
reserve and the late-fill and replacement facts through 90 filled
and 10 terminal unfilled lots. A170 cleanup recovered 87,359,488
bytes and 1,828 inodes. [A170](q121-16/convergence-a170-lattice-parent-reserve-a151.json)

A171 passed the 130 exact source-only archive IDs with a fresh
isolated source process and zero native imports. It reconciles the
501-ID installed roster per role, including four A152 checks affected
by A151 ingress changes and 497 predecessor observations within
their named paths. A171 cleanup recovered 3,235,840 bytes and 856
inodes. [A171](ri/convergence-a171-rerun-partition.json)

A172 records the internal OMA modeled review, revalidates 277 evidence
references and binds both workflow matrices and retained artifact
metadata. The exact approval target remains pending A–D closure.
RI INT-02 has zero of four admitted source dispositions and other
applicable owner requirements remain tracked. Gate E and release
require their respective decisions.
[A172 dossier](convergence-a172-pre-ci-dossier.json)


### A173–A174 · Recorded cold continuation and Mode 4 evidence

A173 qualified the archived Q121 /79 packets on both A151 wheels using
the A090 ELF. The eight independent cold processes matched the A145
records excluding process identity and installed location. The four
middle cases add two physical fills each. The terminal cases have four
inherited fills and zero new fills. Receipt clocks, net reporting,
principal, interest and original FX fixings match the exact modeled
isolated and pooled-cross oracles. Both cleanups recovered 87,384,064
bytes and 1,834 inodes. The scope is /79 → A151 cold continuation.
[A173](q121-16/convergence-a173-foreign-debt-detached-a151.json)

A174 verified the current A164 fixed Mode 4 producer assertions and
the retained A143B/C cold fold, work, proposal, sampler and artist
parity. The retained A143 direct audit is incomplete. Whole live
public-result and renderer parity remain conditional on claim scope
and admitted workload. The A174 indexer kept its original failure
record and used zero new proposals or renders.
[A174](q121-16/convergence-a174-r06-component-join.json)

The A172 dossier retains Gate E conditions. RI INT-02 still has
zero of four accepted source authority records.
[A172](convergence-a172-pre-ci-dossier.json)


### A175 · Rollback of the exact A151 foreign-debt exports

Both A151 wheel roles exported a checkpoint for each named V6
isolated and pooled-cross scenario. The worker restored the sealed
/79 root, applied the admitted middle suffix and preserved the
1 MiB caller state. Each of four independent A090 processes then
read the matching new bytes and applied only the terminal suffix.
The installed role pairs produced byte-identical exports per margin
law. All eight results match the modeled A145/A173 receipt, debt,
FX and fill oracles for their stages. Each predecessor read inherits
four fills, returns receipt 36 and adds zero physical fills.
[A175](q121-16/convergence-a175-foreign-debt-a151-rollback.json)

Four host cleanups recovered 174,768,128 bytes and 3,668 inodes.
The four exported packets remain sealed. This result adds the
A151 → A090 rollback direction to W05 for these two exact profiles.
Current A–D and source-authority limits remain with the A172 dossier.
[A172](convergence-a172-pre-ci-dossier.json)


### A176 · Rollback of the exact A151 paid-expiry exports

A176 joins the two registered /148 paid-expiry cases to W05/ACC-05
on the A151 → A090 direction. Four A151 writer processes exported
the generation-one checkpoints with the original caller state.
Four independent predecessor readers consumed the matching new bytes
and appended the recorded terminal suffix through 37. Direct and
rebuilt produce byte-identical exports for each case.

Terminal book, positions, FX, claims, clocks, net PnL and cash match
A093/A160B for both modeled cases. Each reader records two suffix
fills and checks zero duplicate position settlements and zero
remaining reservation resources. The initial dependency preflight
failure and its corrected pin are retained. Four host cleanups
recovered 174,764,032 bytes and 3,668 inodes. Source authority and
the separate hosted approval remain open.
[A176](q121-16/convergence-a176-paid-expiry-a151-rollback.json)

### A177–A178 · Public receipt cutoff and remaining A–D evidence

A177 ran the named CAU-05 two-symbol fixture on both A151 wheels with
A090 native. On the current public ingress the callback at 39 sees
only symbol 0, and the callback at 41 sees both after receipt 40. Both
fresh installations and their cleanup are sealed. This attaches a
specific witness to ACC-09/W01. [A177 receipt](q121-16/convergence-a177-cau05-received-quotes-a151.json)

A178 reconciles Step 58 and Q121 RC01–12 on checkout `c22c5d5` and tree
`81463c4`. Technical inputs match the A172 review checkpoint, so the
OMA modeled review, fixed facts and sealed feedback remain available for
final candidate binding. The Step 58 overlay preserves the original
runtime tuples and all 29 release signoff states. INT-02 has zero of
four authority records. The exact approval target for Gate E remains
open. [A178 evidence and limits](convergence-a178-b6-local-proof-successor.json)
