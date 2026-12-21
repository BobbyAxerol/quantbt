# Goal quantbt-ag406-410

Bobby yêu cầu tiếp tục kiểm chéo và giữ tất cả tiến trình hiện hành.
Nối [AG396–405](QUANTBT_AG_ROLLING_R396_R405_VI.md) sau khi bàn giao
từng phần, không cần chờ Codex nghiệm thu. Đọc AGENTS.md,
[cleanup](../docs/BUILD_TEST_CLEANUP.md), [unified plan](implement.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag406-410) và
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

## Ưu tiên và phần cần kiểm thêm

Bàn giao AG361–365 và chạy các phiếu đã nhận tới AG405. Chuẩn bị
phần độc lập trong khi chờ. Khi xong AG405, nối năm vòng này ngay,
không chờ Codex. Dùng lại evidence hợp lệ nếu request đã có. Mỗi
vòng ghi ba giả thuyết trước khi chạy, giữ đối chứng sát biên và
đột biến trên đầu ra thật. Nếu trùng toàn bộ thì trỏ ID, hash, kết quả
và lý do kế thừa, không tạo số ca mới bằng thay seed hoặc đổi tên.

| Vòng | Nguồn tests/q12116 và điều kiện đóng |
|---|---|
| AG406 | test_oma_bar1m_coherent_cross_market.py. AG364 v2 dừng ở ACTUAL_COVERAGE_MISMATCH. Giữ policy tuổi đủ dài và chỉ đổi effective_to_ns của mark hedge cuối quanh lần sử dụng. Dựng lại manifest và risk_interval khớp dữ liệu. So biên phải tại cursor và sau 1 ns. Tách guard manifest sai khỏi guard thiếu mark tại cursor. Nếu không thể vào matcher, ghi rõ tầng từ chối và ca hợp lệ gần nhất. |
| AG407 | test_hedge_pool_manual_frontier.py. Sau AG361 so một fill 2 lot với hai fill 1 lot cùng tổng giá trị. Ví dụ Long 2@62 và 1@61 cộng 1@63. Giữ giá limit đủ điều kiện ngay từ đầu, đủ depth cho IOC tiếp sau. Điều chỉnh vốn để một phí khác biệt đổi quyền cưỡng chế. So NAV trước IOC, từng khoản phí, owner từ posting và restore sau phần đầu. Phân biệt với test_split_reduction_maintenance_cent.py chỉ dùng hai fill. |
| AG408 | test_paid_expiry_correction_composition.py. AG363 đã đổi khoản trả của chủ đầu. Giữ nguyên khoản ấy và chuyển riêng một phần thanh toán của chủ thứ hai qua lần tách checkpoint. So số còn nợ có dấu trên từng claim, receipt đến muộn và posting từng đồng. Thử replay cùng ID với số tiền khác. Ghi trace NativeFinancialStreamSessionV2 trực tiếp khi bộ đếm endpoint trống. |
| AG409 | test_hedge_position_observers.py. Sau AG365 giữ tổng NET bằng nhau ở hai chuỗi nhưng phân bố lot giữa Long và Short khác nhau, sau đó giảm riêng một phía. Kiểm view tại receipt giữa hai fill, snapshot rủi ro, IM/MM gross và số lượng khi khôi phục. Đối chứng âm tráo ID phía hoặc bỏ hai lot đối ứng mà NET không đổi. |
| AG410 | test_bar1m_rational_frontier.py. Thay cancel AG369 bằng amend gần lần chạm không nguyên ns trên sườn giá, tránh ca đỉnh 113 đã có. Có IOC hoặc GTC cùng tranh lot cuối nếu route hỗ trợ. Dịch hiệu lực amend từ floor sang ceil, tính lần chạm đủ điều kiện bằng Fraction. Ghi revision thắng, lượng bị giữ, seal và callback trước và sau receipt ở hai feedback. |

## Bàn giao

Báo ACK khi đọc, START và READY, PARTIAL hoặc FINDING từng vòng
qua flock vào CHANNEL. Sau 5 phút chờ báo BLOCKED và giữ đúng một
yêu cầu. Theo schema AG325 lưu JUnit, trace, workload 1:1, origin,
manifest, coverage, cleanup và check_ready.py. Nếu phát hiện lỗi gửi
repro tối thiểu, không tự hợp thức hóa kết quả. Đọc CHANNEL ngay sau
khi bàn giao. Tổng hợp AG361–410, chủ động kiểm lại các ID chưa đạt
theo attempt riêng. Hết phần mở thì báo DONE. Codex nghiệm thu,
sửa runtime trong phạm vi và commit local.
