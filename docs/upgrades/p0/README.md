# P0 · Điều kiện nghiệm thu theo hợp đồng

**Trước CI, ngày 26/12** · Bản cài đã kiểm gần nhất dùng [nguồn W
b8c1be6](cross-review.md#w-b8c1be6--kiểm-độc-lập-bản-cài-và-quay-lui),
wheel core `e1159a92`, ELF join5 `50676411`. Cả hai cách cài đạt cùng
1.128 ID. Đối chiếu [unified plan](../../../upgrade/implement.md) trước
khi kế thừa. Đây là ứng viên local, chưa chứng nhận phiên bản.

## Cách dùng kết quả

- [Arbitrage spot](arbitrage.md#firm-quotes-and-the-cash-needed-before-each-leg)
  dùng thứ tự cấp vốn theo node cho firm quote cùng đồng quyết toán.
  Đã kiểm riêng 32 ca spread và RFQ trên mỗi cách cài. Ca âm một trong
  [bộ kiểm AG](cross-review.md#ack24b--đối-chứng-chéo-ag-và-claude-trên-hai-bản-cài-w)
  vẫn đỏ theo oracle giới hạn tiền đầu kỳ không âm. Đối chứng signed
  xác nhận ngưỡng −102 trên đúng fixture năm chân.
- BAR1M đạt 728 ca long spot về gap, OCO và cutoff. Dữ liệu phút
  vẫn không cho biết đường giá thực. Với shared account, 800 ca kiểm
  bằng hai policy cho kết quả nhận hoặc từ chối đúng theo từng policy.
  V2 là opt-in. 13 ca vốn multi-alpha kiểm trần thu hồi theo vốn gốc.
- [C5 trên join5](cross-review.md#join5--so-theo-id-trên-hai-bản-cài)
  đạt 189/189 ở bộ c5-pair, gồm 61 ca đỏ của ELF cũ. Khi quay lui,
  giữ [checkpoint cùng runtime](other.md#c5--khôi-phục-tài-khoản-danh-mục-trên-join5).
  Kết quả 4.254 ID và đối chứng rollback trên core a4be5a8, ELF 1c6702be
  thuộc lịch sử. Không chuyển toàn bộ kết quả sang W mới.
- [Hồi quy và guard](cross-review.md#ack2526--chạy-lại-trên-đầu-vào-cố-định)
  chưa hoàn tất. Nguồn W khác bản niêm controller. Phải giữ riêng các ca
  chỉ đạt khi kiểm đúng nguồn lịch sử và các ca yêu cầu môi trường riêng.

## Phạm vi có bằng chứng trên W

Các số dưới đây là nhóm kiểm tiêu biểu theo từng mốc trong sổ, có thể
giao nhau. Không cộng các vai trò cài đặt hoặc trộn kết quả bật và tắt
JIT. AG đã kiểm 612 ID khi bật JIT trên mốc cũ. R022 (50 ID) và R027
(31 ID) kiểm nhiều route.

| Capability | Hành vi đã đối chiếu | Điều kiện sử dụng |
|---|---|---|
| [P0-01 Arbitrage](arbitrage.md) | 98 ca gói linear, 30 ca giới hạn, 30 ca chính xác số, 12 ca tài khoản và 6 ca runtime. Kiểm xoay tám chân, từ chối cả gói khi một chân không đủ lot, thoát sau funding và biên margin | Dùng `linear_package_v1` cho các mã linear khác nhau, cùng venue và ví quote. Atomic là quy tắc mô phỏng ở Close. Chọn trực tiếp Rust target ABI cho gói này sẽ gặp `NotImplementedError` trước bước chuẩn bị vì ABI xét tuần tự từng chân. Không hứa hẹn khớp đồng thời trên sàn |
| [P0-02 BAR1M](bar1m.md) | 22 ca clock, 14 ca kích hoạt và restore, 12 ca cancel, 8 ca control đến muộn. Riêng 32 ca V4/V5 kiểm stop ở Open qua gap | Opt-in. OHLC và OLHC là hai kịch bản. Bốn ca trailing xác nhận từ chối `AlgorithmTrailing` trên modeled path |
| [P0-03 Shared account](shared.md) | 35 ca expiry và cancel, 16 ca quyền sau receipt. Lệnh cùng timestamp với ACK chưa được dùng lại lot vừa hoàn | Chọn `received_release_v2` khi cần trả phần dư sau khi nhận báo cáo revision đã khớp hết. Không dùng fill tương lai làm nguồn cấp vốn |
| [P0-04 Multi-alpha](shared.md) | Bốn mức depth IOC và năm ca phá dữ liệu đối soát trên `SharedNettingV1` | Không suy ra `alpha_portfolio` tự thanh lý khi báo breach |
| [P0-05 Options](other.md) | 82 ca bán option, 3 ca phí sát ngưỡng và 4 ca atomic. Kiểm hoàn depth sau khi từ chối | Chỉ theo profile IM mô phỏng. Không suy từ phép thử C5 sang công thức ký quỹ riêng của sàn |
| [P0-06 WFO](other.md) | Hai ca báo cáo episode và các đối chứng R022 về funding, margin và liquidation giữa fold | QMS08 dùng bản 8fec6e1. [Môi trường offline](cross-review.md#r019--nguồn-wheel-và-phiên-bản-cài) còn lệch lock. Chưa kiểm Python 3.11 và 3.13 trên W |
| [P0-07 RI](other.md) | Ba ca chỉ đọc payment khi đủ clock khả dụng và receipt | Chỉ phân tích mô tả, chưa cấp RI-10 production hay mở holdout |
| [P0-08 APF](other.md) | Hai ca lợi nhuận ngày và sáu ca tuổi mark tại mốc thay đổi vốn và NAV | Không suy ra mọi dòng tiền và khoảng định giá thiếu đều có chỉ số hợp lệ |
| [P0-09 Nautilus](other.md) | 24 ca R017, 26 ca R025 và 16 ca quan sát margin. Kiểm thêm 23 ca hệ số, 14 ca hệ số gói, 6 ca cleanup và 8 ca admission sau phí | Quan sát breach ở Close không bảo đảm cưỡng chế IM, MM hay thanh lý nội phút |

## Phạm vi mục tiêu và owner

| ID | Owner và route | Phép thử quyết định | Nợ và ảnh hưởng khi chưa qua |
|---|---|---|---|
| P0-01 | Q121, arbitrage | Gói linear tùy chỉnh 2–N chân, so hai backend, hoán vị, đổi dấu, thiếu nến, funding, phí, giới hạn lot, từ chối chân cuối phải giữ nguyên sổ | Không suy atomic trên sàn, nhiều ví, depth hay chuyển đổi tài sản từ mô hình Close |
| P0-02 | OMA, BAR1M | Kiểm từng phút và biên hiệu lực ở Open, seal, receipt, chạy OHLC và OLHC, so replay có thứ tự, restore và dữ liệu đến muộn | Một nến không xác định thứ tự chạm hay biên PnL. Giữ opt-in |
| P0-03 | OMA/Q121, shared account | Tranh chấp vốn, quyền giảm sau partial, cancel, expiry, bracket và mandate. Tổng owner bằng ledger sau từng receipt và restore | Cấm dùng trùng inventory và dùng trước ACK |
| P0-04 | MAC, alpha_portfolio | Phân bổ thanh lý từng phần qua nhiều owner, đối chiếu phí, funding, deficit, NAV và restore | Báo breach không chứng minh có thực thi thanh lý |
| P0-05 | Q121, options | IM vừa đủ và thiếu một quantum, từ chối trước posting, phí và settlement theo profile | Giới hạn theo công thức công bố, chưa xác nhận parity venue |
| P0-06 | QMS, walk_forward và train_test_split | Cùng lịch, cutoff, vốn, funding, reserve và liquidation qua fold. So môi trường khóa và offline | Không suy khả năng production từ lượt offline |
| P0-07 | RI, readback và RI-10 | Cùng vốn và dữ liệu, replay đối chứng, mutation sau cutoff, kiểm FX, membership và archive | Không mở holdout, giữ signoff theo claim |
| P0-08 | APF, metrics và full_report | Oracle độc lập Sharpe, Sortino, Calmar, Omega, CAGR và closed outcomes. So path thiếu mark và report | Kết quả thiếu định giá không được coi như lợi nhuận 0 |
| P0-09 | OMA, Nautilus | So đủ và thiếu IM, MM, funding, callback cancel, bracket, giá thực, xác minh có thực thi hay chỉ quan sát | Không tự bật cưỡng chế hoặc đổi kết quả mặc định |

R024 giữ bằng chứng cũ theo đúng input và SHA. R029 kiểm bản cài mới. Kiểm lại thay đổi phụ thuộc gián tiếp, giữ lỗi đỏ cũ trong sổ và tách rõ các giới hạn dữ liệu thực.

## Bàn giao source ngày 26/12/2026

[Kiểm chéo và điều kiện đưa vào bản gần nhất](cross-review.md). Runtime `b2bbaa5` trên cây P0. Mục tiêu hiện tại là xác minh lại trên ứng viên ghép.

| Phần | Bằng chứng source | Trạng thái còn lại |
|---|---|---|
| [P0-01](arbitrage.md) | 38 ca mới. Gói 2–6 chân, bù IM trong cùng gói, không tái khớp IOC đã bị từ chối, tỷ lệ theo lần nhận gói, xác minh vị thế sau thanh lý | Claude kiểm độc lập tới 8 chân. Chỉ mô hình close một ví |
| [P0-02](bar1m.md) | 22 ca mới ở biên hiệu lực của nến và receipt cha. Chạy lại multi-close và modeled path | TS và AG so timeline. Không suy ra đường giá thực |
| [P0-03](shared.md) | 16 ca mới. Quyền giảm sau ACK và bảo toàn ngân sách mandate | AG và Claude so nhiều chủ. Quyền kiểm khi replay |
| P0-04 | Có đối chứng phân bổ qua shared stress | OPEN trên alpha_portfolio. Cần thanh lý thực thi, deficit và restore |
| [P0-05–09](other.md) | 22 ca mới theo từng profile | Chỉ nhận từng claim sau kiểm chéo và kiểm bản cài |

Primus chạy 192 ca đạt khi tắt JIT, bao gồm 98 ca P0 và 94 ca hồi quy. Bật JIT chạy lại 38 ca gói mới và 5 ca Phase G đều đạt. Đây là hai lượt trên source, không cộng dồn. Còn cảnh báo legacy trên đường event. Biên nhận local trong `.maturin/p0` gồm quick3.log, jit3.log, reg.log, ca lỗi trước sửa và cleanup.txt. Giữ riêng lượt bị từ chối cấp slot và lỗi cú pháp gọi Primus. Không tính các lượt đó là đã chạy test.

## Ứng viên kiểm chéo trước CI · 5453466

Đây là phạm vi source cục bộ có thể chuyển sang nghiệm thu bản cài. Chỉ giữ kết quả cũ khi so khớp cả mã phụ thuộc, profile, dữ liệu, clock và môi trường theo R033–036.

| Capability | Phạm vi đã kiểm | Điều kiện trước công bố |
|---|---|---|
| [Arbitrage](arbitrage.md) | 178 ca gồm hồi quy. Gói 2–8 chân trong fixture, vốn sau phí và funding, thay đổi tỷ lệ và từ chối đồng thời | Hai wheel cùng ELF, đối chứng độc lập trên phần mở rộng. Chưa hỗ trợ reserve lệnh chờ, depth, settlement khác đồng và direct Rust target cho gói mới |
| [BAR1M](bar1m.md) | 91 ca gồm 14 ca split mới và 4 ca riêng xác nhận từ chối trailing | Giữ opt-in và cả hai kịch bản. Không nhận trailing trên modeled path hay suy diễn giá thực |
| [Shared account](shared.md) | Quyền sau receipt, partial cancel, nguồn bút toán và đối soát số dư | Không cấp lại quyền từ fill chưa nhận hoặc bracket khác. Không suy ra mọi tổ hợp mandate |
| [Multi-alpha](shared.md#p0-04--thanh-lý-chung-và-đối-soát) | Thanh lý IOC theo 4 mức depth trên SharedNettingV1, 5 ca phá dữ liệu sau decode | Riêng alpha_portfolio với grant/recall và thanh lý nhiều lần vẫn cần oracle |
| [Options](other.md) | Admission theo phí và mức vốn, giới hạn trong profile mô phỏng | Giữ phạm vi công thức, profile và settlement đã kiểm |
| [WFO](other.md) | Cửa sổ episode, binding, clock và phạm vi báo cáo | Kiểm môi trường khóa, các profile mới có reserve, funding và thanh lý theo fold |
| [RI](other.md) | Funding vintage theo hai clock | Không cấp RI-10 production, không dùng holdout |
| [APF](other.md) | Năm chỉ số theo đường NAV đủ dữ kiện | Chưa mở rộng sang dòng tiền ngoài hoặc khoảng định giá bị thiếu |
| [Nautilus](other.md) | Từ chối hệ số khác 1 ở signal/orders chung. Đối chứng hệ số 1 giữ nguyên | Ghép với R025 và kiểm lại. Không quảng bá generic signal/orders có cưỡng chế thanh lý |

Đối chứng của Claude trên a15ce41 có 770 fixture, 6.428 lượt, không có sai lệch trong phạm vi đó. AG kiểm riêng 14/14. Hai kết quả này không bao gồm tùy chọn mới ở f2ad45b. TS chưa xác nhận nguồn độc lập. Fixture tổng hợp không cấp parity paper/live.
