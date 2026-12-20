# Antigravity · Goal quantbt-ag266-275

Bobby đã giao kiểm định cuốn chiếu. Chỉ bắt đầu sau DONE tổng AG256–265,
xử lý REVIEW AG265 và thấy ASSIGNED trong CHANNEL.md. Hai gói độc lập
với phần Codex đang nghiệm thu. Sau AG275 ghi DONE tổng, đọc lại kênh
và dừng nếu chưa có phiếu tiếp. Không tự mở AG276.

## Quyền, giới hạn và cách nghiệm thu

Đọc [quy tắc nền](QUANTBT_AG_ROLLING_R236_R255_VI.md) và mục “Kỷ luật
và pin” của [phiếu trước](QUANTBT_AG_ROLLING_R256_R265_VI.md). Giữ
nguyên quy tắc ghi file, budget, cleanup, công cụ và artifact. Phiếu này
thay ID, lịch, tên file và yêu cầu kiểm. Từ thư mục chung
`/home/bobby/pool_alpha/quantbt/upgrade/local/ag-coordination-79-85`
đọc CHANNEL.md, CANDIDATE_AG81B_a535935.md, GOAL_AG266_275_VI.md,
AGENTS.md của cả hai worktree, runbook và mục AG266–275 của unified
plan trong `../causal-execution-conformance`. Các link guide tính từ
upgrade trong worktree này. Kiểm giao với các nhánh theo quy tắc cũ.

- Chỉ ghi test mới `tests/q12116/test_ag_rNNN_*.py` và bằng chứng riêng
  `.maturin/ag-audit/rNNN/attempt-NNN` ở `../ag-audit-79-85` tại 04e38c7.
  Chỉ nối CHANNEL.md bằng flock sau khi đọc lại trong khóa. Ghi START
  và DONE từng gói. Ghi FINDING ngay khi tái hiện. Không sửa seal, Git,
  engine hay plan. Không build, CI, push, release, holdout hoặc dữ liệu thật.
- Runtime a535935052fe936a25c5f3919a95e93abe332eeb, tree
  27dcb993f907d6bd9f4946db35a3416c1ebba722. Helpers và tools từ
  43fbdf6, tools_base 4d060b0, tools_commit SHA đầy đủ của 43fbdf6.
  Kiểm từng file nếu dùng helper trên hậu duệ. Hai target offline riêng
  direct và rebuilt từ sdist, ELF c5c9d637, Python 3.12 -I -B.
- Một worker qua primus-build, lane probe khi dưới 1 GiB, check nếu cần.
  Lập inventory trước chạy, tăng tối đa 1 GiB đĩa mỗi vòng, giữ trống
  5 GiB và 100.000 inode. Báo chờ trên 5 phút. Chỉ thu hồi scratch riêng
  đã kiểm kê, ignored, bất hoạt. Kiểm lại hash. Giữ mọi attempt và log.
- Ghi ba giả thuyết trước chạy mỗi vòng. Mỗi giả thuyết cần điều kiện
  đầu, kết quả tính độc lập, ca âm chỉ đổi một trường dùng cùng bộ so,
  bằng chứng gọi thật và ID đầu tiên khác. So với test cả hai worktree.
  Tách ENGINE, CONTROLLER, GUARD, PARTIAL và hồi quy. Ghi rõ khi hai
  cơ chế ở hai lần chạy riêng. Không tính warm bằng cold là oracle.
- Mỗi vòng giữ JUnit, workload, trace, origin, hash và test_copy
  đúng nguồn từng lượt. Mỗi gói seal 5 manifest sha256sums.txt,
  cleanup_receipt.json và coverage.json ở vòng cuối. Dùng khóa
  rounds_ag266_270 và rounds_ag271_275. Sau DONE gói đầu nhận gói hai
  ngay nếu không có HOLD. Không cần chờ Codex kiểm lại gói đầu.

## AG266–270 · Quyền khớp tại điểm đảo chiều

Đọc các test dẫn dưới đây trong tests/q12116. Q121 giữ matching và
posting. OMA giữ profile bảo vệ, độ sâu và clock. Chốt ưu tiên theo
hợp đồng của từng route trước khi tính oracle.

| ID | Phép phân biệt |
|---|---|
| AG266 | Từ test_trailing_split_parent_recovery.py, chia entry hai mức giá rồi đảo chiều ngay sau fill thứ hai. Dời ACK qua cực trị. Tách giá neo, giá kích hoạt và giá fill sau gap. Đổi phía và kiểm restore. |
| AG267 | Từ test_trailing_gap_cap_clock.py và test_owned_amend_trigger_boundary.py, cho AMEND tới sau khi trailing đã trigger nhưng chưa khớp vì hết capacity. So với trước trigger một tick. Đối chứng V4/V5 Python/Rust ở route hỗ trợ. |
| AG268 | Từ test_oco_capacity_replacement.py, cho hai owner cùng tên nhóm, một bên bị REPLACE từ chối bởi post-only hoặc FOK thiếu một lot. Kiểm lot gốc và ưu tiên trước IOC bên kia, đổi chiều, so ca đúng đủ. |
| AG269 | Từ test_bar1m_activation_reversal.py, cho cha tăng sau khi TP đã cam kết và stop vừa thiếu lot. Xen AMEND hoặc cancel đúng mốc công bố. Đối chiếu dấu vết từng child, hold và receipt cả hai feedback. Nếu không hỗ trợ, kiểm guard cụ thể. |
| AG270 | Từ test_hedge_pool_close_rights.py, một chủ co GTC đúng lúc chủ khác chiếm mức giá đầu. Chỉ đổi phí ở mức thứ hai. Đảo thứ tự, tính quyền đóng từng side, reserve và phí sau từng IOC. |

## AG271–275 · Quyền dùng vốn và tính lại rủi ro

Q121 và OMA giữ tài khoản, funding và mandate. Portfolio giữ phân bổ.
RI giữ thời điểm có thể đọc báo cáo.

| ID | Phép phân biệt |
|---|---|
| AG271 | Từ test_hedge_pool_funding_reconnect.py, funding đổi dấu đúng mốc GTC bị từ chối sửa. Giữ lượng, dời receipt qua restore. Kiểm IM, MM, fee hold và thiếu hụt theo đơn vị nhỏ nhất. |
| AG272 | Từ test_delayed_hedge_pool_race.py và test_repeated_mandate_fx_frontier.py, partial ở mandate đầu, FX vừa hết hạn trước lần thứ hai. Đổi riêng mốc hết hạn, kiểm số lot còn quyền, sizing lần hai, cash từng ví và guard. |
| AG273 | Từ test_inflight_shared_capital.py, hai alpha cùng mã, một bên xin giảm sau fill chưa có receipt, bên kia giành depth cuối. Đảo owner và cắt phiên ở hai phía receipt. Kiểm phân bổ từng owner và tổng phí từ ledger. |
| AG274 | Từ test_fee_wallet_late_fx_stream.py và test_imported_fx_opening_continuity.py, invalidation sau phí âm khi ví chưa về zero. Khôi phục trước và sau invalidation, dời thời điểm FX thay thế. So NAV và trạng thái tại từng cutoff, không lọc trước theo as_of. |
| AG275 | Từ test_carry167_packed_archive.py, đóng rồi mở lại vị thế cùng mã giữa hai bill bằng tiền nhau. Đọc epoch mới từ archive. Đổi parent hoặc entitlement giữa hai bill, giữ correlation và NAV. Chứng minh phát hiện dòng sai đầu tiên. Tách ca manifest hỏng khỏi mutation sau đọc. |
