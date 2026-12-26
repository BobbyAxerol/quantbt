# P0 · Điều kiện nghiệm thu theo hợp đồng

[Unified plan](../../../upgrade/implement.md). Chín hàng dưới đây là phạm vi cần kiểm. Kết quả thử trên source không tự cấp chứng nhận phát hành.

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
