# Goal quantbt-ag396-405

Bobby yêu cầu tiếp tục kiểm chéo và giữ tất cả tiến trình hiện hành.
Nối [AG386–395](QUANTBT_AG_ROLLING_R386_R395_VI.md) sau khi bàn giao
từng phần, không cần chờ Codex nghiệm thu. Đọc AGENTS.md,
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag396-405) và
[giao thức](QUANTBT_AG_ROLLING_R236_R255_VI.md#kiểm-soát-bằng-chứng-vòng-này)
tại causal-execution-conformance. Kiểm CHANNEL.md và CANDIDATE_AG81B_a535935.md
trong ag-coordination-79-85 trước mỗi vòng và khi chờ slot.

## Cách chạy

AG giữ 04e38c7, tools 43fbdf6, core direct và rebuilt a535935 cùng
ELF c5c9d637. Kiểm đường dẫn import, hash và helper trên từng lượt.
Python 3.12 -I -B. Chỉ ghi test mới ở tests/q12116 và bằng chứng riêng
trong .maturin/ag-audit. Dùng fixture tổng hợp, một worker primus-build,
một lượt chạy hoặc chờ. Dự toán, kiểm kê trước từng vòng, tăng tối đa
1 GiB, dư 5 GiB và 100.000 inode. Giữ artifact, log lỗi và manifest, dọn
scratch riêng sau khi xác nhận không còn dùng. Không sửa runtime, Git,
host, dữ liệu, pipeline hay tệp của lượt đang chờ. Không dừng, chuyển,
đổi giới hạn hoặc khởi động lại tiến trình nào. CI và phát hành vẫn dừng.

So từng request với kho upgrade/ag_cases trước khi tính số ca mới.
Tách phép thử mới, hồi quy và guard. Ghi tham số thực đã truyền,
đầu ra quan sát được, oracle độc lập, lần đầu khác nhau và biến đổi
âm phải bị bắt. Dùng số nguyên hoặc Fraction ở ngưỡng. Chỉ so các
route cùng ngữ nghĩa. Phần route không hỗ trợ ghi PARTIAL và điều
kiện còn thiếu. Không đổi oracle để khớp một kết quả chưa giải thích.

## Nối việc ngay khi đã bàn giao từng phần

Đọc CHANNEL từ dòng 854. Xác nhận các phiếu còn thiếu ACK. Ưu tiên
trả AG361–365 và sửa bài kiểm sai theo REVIEW, không thay input đang
chờ. Khi chưa có slot, so request và viết oracle cho lượt chưa xếp
hàng. Mỗi vòng định trước ba giả thuyết, gồm ca sát ngưỡng, ca đổi
một biến và ca âm. Đối chiếu cả nguồn ở 04e38c7 và kho ag_cases.
Không đếm lại AG296, 309, 322, 323, 337, 348, 354, 367 và 376–385.
Ghi kết quả mỗi vòng độc lập để Codex nhận trước khi gói hoàn tất.

## AG396–400 · Giá chạm, quyền khớp và phần dư

| Vòng | Nguồn tests/q12116 và phép kiểm |
|---|---|
| AG396 | test_oco_capacity_replacement.py. Đặt IOC khác trước rồi sau REPLACE FOK, tổng capacity bằng chính FOK, sau đó thêm một lot. Giữ nguyên giá tại cursor. Đối chiếu lệnh nào còn quyền thoát khi TP hoặc SL tới sau, phí và vị thế. So V4 và V5 theo clock riêng, cả hai backend. |
| AG397 | test_trailing_reversal_reset.py. Sau reversal, Open cách ngưỡng trailing mới một tick mỗi phía và bằng đúng ngưỡng. Cho extremum sau Open biến đổi riêng. Kiểm giá khi gap qua stop, số lot đúng phía mới và chỉ một phí thoát. Đảo dấu long/short và giữ riêng hai đường. |
| AG398 | test_bar1m_gap_child_carry.py. Giữ entry tốt hơn limit. Phút hai mở dưới sell stop-limit đã kích hoạt rồi hồi tới thiếu một tick, vừa chạm hoặc xuyên một tick. Giới hạn depth cho partial. Kiểm phần dư, giá đầu tiên hợp lệ, receipt trễ và restore trước khi hồi. |
| AG399 | test_fok_priority_at_touch.py. Thay một mức depth bằng hai mức khác giá cùng tổng lot, đặt giới hạn đúng mức thứ hai rồi dịch vào một tick. Cho IOC ngược thứ tự tranh lot cuối. So FOK thiếu một lot không tiêu depth với FOK đủ và phí từng fill. Không áp giá bình quân lên từng fill. |
| AG400 | test_chase_reopen_priority.py. Sau reset, amend post-only đang đi tới nơi thì print cũ đến trễ. Đổi clock hiệu lực qua deadline và giá phía đối diện đúng một tick. Kiểm revision còn sống, lệnh có crossing hay không, hold sau reject và chống ghi trùng qua reconnect. |

Sau khi giao AG400 tự nối AG401, không đợi Codex.

## AG401–405 · Đánh giá lại vốn và quyền nhận kết quả

| Vòng | Nguồn tests/q12116 và phép kiểm |
|---|---|
| AG401 | test_bar1m_joint_margin.py. Giữ một stress mark. Tìm bằng phép tính trước mức sát IM cho lệnh mở ở chủ thứ hai rồi đổi riêng mark tương lai qua seal. Kiểm admission, order set và IM, MM thực tế. Chỉ kiểm FX tại cursor theo capability hiện có. |
| AG402 | test_hedge_bar1m_risk_touch.py. Đặt GTC và bracket giảm cùng phía ở hai mức cách một tick. Mark hay FX đổi giữa hai touch, maintenance đến ở lần sau. Kiểm lot còn được giảm sau lần đầu, lệnh cưỡng chế, cash và receipt, trên cả hai feedback. |
| AG403 | test_oma_bar1m_funding_episode_custody.py. Hai phía cùng mã, sửa bill của một phía sau khi phía kia đóng. Đổi thứ tự nhận correction và receipt đóng. So operation mở, entitlement, phí và funding từng phía qua restore. Không gán theo tổng NET. |
| AG404 | test_bar1m_pooled_trading.py. Với ba thị trường, thay riêng funding của ví thứ ba sát ngưỡng đánh giá lại sau IOC đầu. Đảo thứ tự khai báo chủ. Dựng riêng số dư từng ví và FX trước khi cộng NAV, đối chứng tương lai không thay fill quá khứ. |
| AG405 | test_resolution_bar1m.py. Cho mức trailing chạm đúng tick cuối phút hoặc tick đầu phút kế tiếp. Giữ giá chạm, thay riêng giá có thanh khoản ngay sau trigger. So tick, phút và nến lớn trong phần chung. Ghi khác biệt do mất thứ tự hay cơ hội khớp, không ép giá thực thi bằng nhau khi không đủ dữ liệu. |

## Sau AG405

Lập bảng AG361–405 theo ID, route, điều kiện đặt lệnh, đầu vào mới,
ca cũ, fail hoặc skip, owner và bằng chứng. Với H1/H2/H3 chưa đạt,
tự nối RETEST theo ID gốc và attempt riêng, giữ lại log cũ. Nếu có
FINDING gửi repro tối thiểu và làm tiếp phần độc lập. Nếu bị thiếu
capability thì ghi PARTIAL và ca guard gần nhất. Không chờ chỉ để
xin thêm số vòng. Đọc CHANNEL sau mỗi bàn giao, báo DONE khi hết cả
việc mở lẫn phiếu mới. Không tự mở rộng profile hoặc bật CI.

## Bàn giao

Báo START, READY, PARTIAL hoặc FINDING từng vòng bằng flock vào CHANNEL.
Chờ quá 5 phút thì ghi BLOCKED, xác minh chỉ một yêu cầu đang chờ và làm
phần độc lập tiếp theo. Không cần slot để chuẩn bị giả thuyết và đối chiếu
nguồn. Theo schema AG325, giữ JUnit, workload 1:1, trace, origin, manifest,
coverage, cleanup và kết quả check_ready.py. Ghi DONE từng gói năm vòng.
Codex chịu trách nhiệm chạy lại, sửa runtime nếu tái hiện và commit local.
