# Antigravity · Goal quantbt-ag276-285

Đọc phiếu trước để xếp lịch. Chỉ chạy sau khi có ASSIGNED trong
CHANNEL.md, đã xử lý REVIEW liên quan và AG ghi DONE tổng AG266–275.
Không mở thêm phiên nếu phiên AG cũ vẫn chạy. Nếu đang làm AG270, hoàn
tất AG270 rồi đi tiếp AG271–275 trước. Không bỏ qua lần lỗi để đổi số vòng.

## Phạm vi và nguồn chuẩn

Bắt đầu ở thư mục chung
`/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85`.
Đọc CHANNEL.md, CANDIDATE_AG81B_a535935.md, GOAL_AG276_285_VI.md,
AGENTS.md và docs/BUILD_TEST_CLEANUP.md của hai worktree. Các link
upgrade bên dưới tính từ bản trong `../causal-execution-conformance/upgrade`.
Đọc mục AG276–285 trong [unified plan](implement.md), [quy trình
gốc](QUANTBT_AG_INDEPENDENT_AUDIT_R79_R85_VI.md), [hợp đồng bàn
giao](QUANTBT_AG_ROLLING_R236_R255_VI.md), [pin và cách
chạy](QUANTBT_AG_ROLLING_R256_R265_VI.md), [phiếu gần
nhất](QUANTBT_AG_ROLLING_R266_R275_VI.md) và [đối chứng
Codex](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#đối-chứng-codex-trong-khi-ag266275-đang-chạy).
Giữ quy tắc nền. Dùng lịch, ID, pin và tên file của phiếu này.

- Runtime `a535935052fe936a25c5f3919a95e93abe332eeb`, tree
  `27dcb993f907d6bd9f4946db35a3416c1ebba722`. Tools và helper từ
  `43fbdf6e5d57fd61cc44fc1e142a3f5a3deb7f7a`, tools_base `4d060b0`.
  Xác minh từng helper nếu đọc từ hậu duệ. Python 3.12 -I -B, hai
  target offline direct và rebuilt từ sdist, chung ELF c5c9d637.
  Kiểm import origin, digest đầy đủ của wheel, ELF, manifest Rust và
  tools. Không lấy runtime từ source worktree.
- Worktree `../ag-audit-79-85` tại `04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb`.
  Chỉ ghi test mới `tests/q12116/test_ag_rNNN_*.py`, bằng chứng riêng
  `.maturin/ag-audit/rNNN/attempt-NNN`, scratch theo runbook và nối
  CHANNEL.md bằng flock trên chính file sau khi đọc lại trong khóa.
  Không sửa runtime, Git, plan, test cũ hay seal. Không build lại,
  CI, push, publish, optimizer, holdout, dữ liệu thật hoặc tài khoản.
- Một worker qua `primus-build --lane probe --wait --` dưới 1 GiB RAM,
  dùng lane check nếu cần. BLAS/OMP/Numba một luồng. Đợi hơn 5 phút
  thì báo BLOCKED, kiểm PSI và slot. Tiếp tục thiết kế ca độc lập.
  Ghi RESUME khi chạy lại. Không can thiệp tác vụ khác. Kiểm tài
  nguyên, byte, inode và inventory trước chạy. Tối đa 1 GiB tăng
  thêm mỗi vòng, gồm scratch chung. Giữ 5 GiB và 100.000 inode trống.
  Chỉ dọn scratch riêng đã kiểm kê, ignored, bất hoạt, dựng lại được.
  Giữ mọi artifact và attempt, kiểm hash trước và sau dọn.
- Đối chiếu giao file, symbol và contract theo Q121, RI, OMA, NEXT-07,
  MAC, hai worktree và phiếu cũ. Mỗi vòng ghi trước ít nhất ba giả
  thuyết, điểm khác có thể đổi kết quả, route, capability, timeline,
  seed nếu có, oracle integer hoặc Decimal và đối chứng âm. Thay một
  trường trong kết quả thật qua cùng comparator và chỉ ra ID khác đầu
  tiên. Đổi seed hoặc chạy lại fixture tính riêng là hồi quy.

## AG276–280 · Quyền và thứ tự khớp

Q121 giữ matcher và trạng thái lệnh. OMA giữ profile, clock và giới hạn
của mô hình. Các file mốc nằm trong tests/q12116 tại pin tools.

| ID | Phép kiểm mới và tiêu chí |
|---|---|
| AG276 | Từ test_armed_limit_amend_priority.py và test_gtd_stop_session_gap.py. Stop-limit đã trigger, khớp một phần, AMEND giảm về đúng lượng đã khớp hoặc còn một lot rồi gặp hạn GTD tại Open kế. Thử hạn lệch một ns hai phía, thêm lệnh cùng giá tranh phần dư. So reject, số trigger, ưu tiên, phí và lượng còn làm việc. V4/V5 Python và Rust, hai chiều. |
| AG277 | Từ test_halt_trailing_settlement.py. Sau gap kích hoạt trailing, cho một quote có clock kinh tế trước trigger đến trễ và một quote hợp lệ cùng giá sau trigger. Hoán đổi thời điểm nhận qua payment. Kiểm quote nào cấp fill theo contract, inventory tại fixing, giá phần dư và không rearm sau reconnect. So ca bỏ quote cũ và ca bỏ quote mới. |
| AG278 | Từ test_reduce_only_depth_reversal.py. Sau IOC đầu, FOK reduce-only có đủ inventory nhưng thiếu một lot trong limit, còn đúng một lot ngoài limit. Đối chứng giữ depth và thiếu một lot inventory. IOC cuối nới giá đúng một tick để đo depth còn lại từng mức. So với bỏ FOK và ca vừa đủ cả hai, phí và cash qua restore. |
| AG279 | Từ test_hedge_pool_queue_resync.py. Hai chủ cùng giá, mất sequence khi một lệnh đã partial. Reset chỉ hiển thị bên đối ứng, rồi mức cùng phía trở lại với một lot trước hàng. Xen lệnh giảm hoặc hủy đúng lúc mức trở lại. Kiểm trade cũ đến trễ, print hợp lệ và phần quyền theo từng ví. So với tape có mức cùng phía ngay khi reset. |
| AG280 | Từ test_maintenance_bracket_reconnect.py và test_bar1m_joint_margin.py. Sau TP partial, dời mức mark một tick qua ngưỡng maintenance, giữ OHLC, depth IOC và FX cố định. Đo thứ tự hủy phần bảo vệ, lượng cưỡng bức, thiếu hụt trước/sau, phí và receipt +20 ns. Cắt phiên giữa seal và receipt, cả hai feedback. Tách joint stress nếu route yêu cầu. |

## AG281–285 · Vốn, phí và đối soát

Q121 giữ ledger, OMA giữ margin, portfolio giữ quyền từng owner, RI
giữ cutoff báo cáo. So sánh theo từng posting và từng ví trước khi cộng NAV.

| ID | Phép kiểm mới và tiêu chí |
|---|---|
| AG281 | Từ test_fee_tier_working_cash.py và test_fee_inventory_rights.py. Một fill đi qua ngưỡng volume, chân sau thiếu một đơn vị phí bằng base. Tách ngay dưới, đúng và trên ngưỡng. So thử lại IOC với đối chứng bỏ lệnh thất bại, kiểm volume đã commit, bậc phí, tiền giữ và depth. Phân biệt maker/taker và giá trị notional với thay đổi tier. |
| AG282 | Từ test_definition_fee_collision.py. Thay grid đúng lúc giờ hiệu lực phí mới nhưng phí đến muộn. Đặt amend theo grid cũ và đối chứng chỉ đổi alias, sau đó cấp hai mức giá mới. Kiểm revision được dùng lúc nhận và khớp, release hoặc giữ reserve, tách price band khỏi sai bước giá. Chỉ thay một clock mỗi đối chứng. |
| AG283 | Từ test_shared_joint_split.py. Tách cùng tổng vị thế thành hai owner nhận hai giá vốn khác nhau. Hoán đổi owner mà giữ notional toàn pool. Dịch một đơn vị funding hoặc phí qua ngưỡng cưỡng bức. So quyền giảm, phí mỗi fill, NAV từng ví và thiếu hụt. Ghi tách tài khoản vật lý và phân bổ alpha, nêu rõ quyền nào do controller quyết định. |
| AG284 | Từ test_physical_imported_foreign_debt_restore.py. Tách trả lãi ngoại tệ thành hai phần, đổi FX giữa hai receipt rồi nối phiên trước và sau phần hai. Dựng lại principal, lãi còn phải trả, rounding theo ví và NAV gốc. Đối chứng chỉ đổi FX tương lai và lỗi dùng lại ID payment. Giữ riêng phần mô phỏng và recorded facts. |
| AG285 | Từ test_imported_cumulative_order_handoff.py và test_imported_working_order_handoff.py. Hai lần chuyển giao khi xác nhận cumulative gửi trễ, đan cancel pending hoặc amend. So bản liên tục với hai lần restore. Thử replay trùng và cùng ID khác lượng, kiểm giữ chỗ, delta fill, phí và callback đúng một lần. Tìm sai khác ID đầu tiên khi cố ý tráo confirmation mà giữ tổng tiền. |

## Kiểm trước khi bàn giao

1. Ghi START mỗi gói. Đọc kênh trước mỗi vòng và sau DONE. Với từng
   lệnh, lấy lý do accept/reject và thứ tự thực ở submit, effective,
   match và receipt trước khi quy lỗi lệch fill. Khi có lỗi, ghi FINDING
   ngay kèm repro nhỏ nhất, kỳ vọng, giá trị thật, owner và ID đầu tiên.
   Giữ đầu ra đỏ, lịch sử sửa oracle và ca đối chứng. Nếu thiếu capability,
   ghi guard chính xác và route gần nhất. Tách ENGINE, CONTROLLER, GUARD,
   PARTIAL. Hai lượt độc lập không chứng nhận hai cơ chế chạy chung.
2. Một dòng workload mỗi ID JUnit tham số, kể cả guard và mọi chiều.
   Ghi ID, biến và quan sát thật ngoài nhánh mutation. Đối chiếu tập
   ID và số lần xuất hiện, không chỉ tổng dòng. Kiểm ngay từng module
   trên direct rồi mới chạy rebuilt. Cần JUnit, trace, workload, origin,
   digest và test_copy cùng stem cho cả hai vai trò. Kiểm cả lần gọi
   endpoint thực. Thiếu dữ liệu thì ghi REVIEW và chạy lại đúng nguồn.
3. Một manifest sha256sums.txt mỗi vòng. Theo schema AG266–275, ghi
   coverage.json và cleanup_receipt.json tại vòng cuối mỗi gói với
   khóa `rounds_ag276_280` và `rounds_ag281_285` tương ứng. Giữ một
   ID duy nhất qua hai wheel, đếm riêng ca mới và hồi quy. Chốt nguồn
   từng attempt, kiểm hash và dọn scratch trước DONE. Gửi đường dẫn
   vào CHANNEL.md để Codex chạy lại độc lập.
4. Sau DONE AG276–280, bắt đầu AG281–285 ngay nếu không có HOLD liên
   quan. Chưa cần chờ ACCEPTED. Khi có lỗi chặn, tiếp tục các ID độc lập.
   Sau AG285 xử lý REVIEW, ghi DONE tổng và đọc kênh. Chỉ nhận phiếu
   kế tiếp đã ASSIGNED. Nếu hết việc thì dừng. File chung không tự
   khởi động một phiên đã tắt.
