# Claude · CL140–179 · Kiểm định chéo theo vòng đời vị thế

Claude ACK lúc 15:05:27 UTC ngày 22/12/2026. Từ worktree
`/home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438`
đọc AGENTS.md, [handoff](QUANTBT_CLAUDE_EXECUTION_HANDOFF_VI.md),
[quy tắc song song](QUANTBT_CLAUDE_EXECUTION_CL60_CL99_VI.md),
[phiếu trước](QUANTBT_CLAUDE_EXECUTION_CL100_CL139_VI.md),
[guide](QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#cl140-cl179),
[unified plan](implement.md#cl140-cl179), [cleanup](../docs/BUILD_TEST_CLEANUP.md)
và [execution validation](../docs/execution_validation.md).

## Quy trình

- Sau READY đọc REVIEW_OWNER.md và CHANNEL.md trong ../ag-coordination-79-85 trước mỗi lượt.
  Điều phối tối đa bốn trợ lý theo bốn nhóm bên dưới. Mỗi ID một người.
  Claude giữ khóa, kiểm tra, niêm phong và nối dòng CHANNEL dưới flock.
  Báo START, giao từng ID khi xong, tổng hợp mỗi năm ID. Báo khi còn năm ID.
  Nếu vướng một ID, ghi nguyên nhân và làm ID độc lập tiếp theo.
- D=.maturin/claude-review-01. Giữ pin b0da76d4 và ELF 078bb6e2 theo D/pins.sha256.
  Chỉ làm CL140–179 trong đợt này. CL01–139 giữ bộ chạy cũ. Lập
  D/tests/test_CL140.py và D/tests/CL140-01.plan.md tương ứng trước mỗi lượt.
  Dùng attempt 01–99 mới. Chạy từ worktree trên.

```bash
bash upgrade/ag_cases/claude_queue/claude_next.sh CL140 01 probe
```

- Một probe và tối đa một quick độc lập đã đo RSS dưới 768 MiB, một worker mỗi lane,
  qua Primus. Giữ mọi tiến trình đang chạy. Không thêm lượt chờ trùng.
  Giới hạn 1 GiB tăng thêm mỗi attempt, dự phòng tổng 5 GiB và 100.000 inode sau dự toán.
  Chỉ dọn scratch riêng đã kiểm và ngừng sử dụng. Dùng D/seal4.py, kiểm hash
  launcher_copy.sh, roles_copy.sh, plan_copy.md, test_copy.py với inputs.sha256,
  cả hai exit, JUnit, import origin, ELF, trace, manifest và cleanup.
  Không sửa seal cũ, runtime, Git, host, dữ liệu, không CI, push hoặc phát hành.
- Dùng ca cũ trong D/receipts làm đầu mối để viết kiểm tra mới qua route công khai.
  Mỗi ID ghi rõ khác biệt, hợp đồng và symbol, oracle độc lập (Decimal hoặc Fraction
  cho tiền), ca đối chứng, cutoff, kết quả từng phía, cả trạng thái sau restore nếu hỗ trợ.
  Tách quan sát, yêu cầu có căn cứ và đề xuất chính sách. Test mô tả hành vi
  có thể xanh khi phát hiện sai khác. Guard đúng chỉ chứng minh từ chối.
  Nếu thiếu capability, ghi PARTIAL cùng điều kiện đóng. Giao FINDING ngay với
  phản ví dụ tối giản, trace và pin. Codex kiểm và ký riêng.

## Bốn nhóm chạy song song

| ID | Đầu mối | Thay đổi độc lập và phép kiểm |
|---|---|---|
| CL140 | CL103 F7 | Hai lần flat rồi mở lại cùng mã với 1/3/7 lot, đẩy trigger ±1 tick, truy số lot cũ còn sống. |
| CL141 | CL103 | Dời riêng receipt của fill đóng sang hai phía trigger. Tách snapshot client, inventory tại khớp và lệnh đang gửi. |
| CL142 | CL128 | Spot BAR1M đóng ngoài một phần rồi thêm lot, đo mức bracket bán vượt phần gốc còn sống. |
| CL143 | CL128 | Hai parent nối tiếp có cùng giá vào, khác ID và khối lượng. Đảo thứ tự chạm TP/SL sau lần flat. |
| CL144 | CL103 | Đảo qua zero bằng một fill và so hai fill đóng rồi mở, so lượng trailing khi quay lại phía ban đầu. |
| CL145 | CL126 | DCA owned_actual_fill_v2 làm đối chứng, chia fill vào và đóng ngoài xen giữa hai lần thêm vốn. |
| CL146 | CL103 | Mở lại trong thời gian retry, đổi riêng order ID và tài khoản đối chứng để tìm khóa gắn protection. |
| CL147 | CL128 | Cold restore trước và sau lần flat, so event ID, quyền hủy sibling và lot thoát sau khi vào lại. |
| CL148 | CL103 | Hai alpha cùng mã, một alpha còn vị thế trong khi bên kia flat. Kiểm hợp đồng NET và quyền riêng nếu có. |
| CL149 | CL128 | Đóng ngoài ngay sát seal và reconnect trước receipt, so hai feedback trên cùng thứ tự sự kiện sàn. |
| CL150 | CL49 F5 | Cho giao dịch trở lại trước, đúng và sau retry cuối. Đếm quyền còn lại ở từng đồng hồ. |
| CL151 | CL100 | Tách halt và thiếu depth trên cùng đường giá, đo số reject và thanh khoản bị dùng. |
| CL152 | CL105 | Sát dung lượng bảng order, thêm một lệnh khác mã đã terminal. So slot khả dụng với lịch sử. |
| CL153 | CL105 | Hai stop kích hoạt cùng tick, chỉ một mã halt. Đảo ID và kiểm lệnh của mã còn lại. |
| CL154 | CL101 | Cancel ACK của entry đến sau khi stop chạm, restore giữa hai mốc, kiểm retry trùng. |
| CL155 | CL102 | Halt xen giữa hai partial fill, mở lại sau đổi giá. Đối chiếu remaining, fee và reserve. |
| CL156 | CL117 | Tiền sát 5n+2, so max 3/4 với depth 3/4, phân biệt clip theo mandate với bác nguyên yêu cầu. |
| CL157 | CL117 | Hai IOC tranh cùng depth, lượt đầu không đủ tiền. Kiểm depth và phí còn lại cho lượt sau. |
| CL158 | CL117 | Thay riêng phí cố định bằng phí tỷ lệ cùng tổng tại n=3. Tính ngưỡng và thứ tự cấp vốn. |
| CL159 | CL117 | Restore giữa hai mandate khi funding vừa ghi. Kiểm đánh giá lại pool và không lặp bill. |
| CL160 | CL136 F6 | Quét vốn quanh lũy thừa hai đầu tiên bị lệch, giữ nguyên fill. So PnL và phần dư đơn vị hạch toán. |
| CL161 | CL136 | Mua nhiều mức cho basis 100.8 hoặc 100.75, đổi thứ tự khi chưa bán. Đối soát từng posting. |
| CL162 | CL83 | Đóng 1+2 hoặc 2+1 với cùng giá, so tổng realized và số episode hợp lệ khi hết lot. |
| CL163 | CL136 | Đảo chiều qua zero kèm maker rebate. Kiểm phân bổ phí giữa episode cũ và mới. |
| CL164 | CL83 | Đóng nhiều phần rồi correction sau flat, kiểm win rate và PnL tại hai cutoff. |
| CL165 | CL106 F1 | Giảm vị thế trung tính sau tách fill, đổi riêng thứ tự cộng margin của mã phụ. |
| CL166 | CL107 F2 | NAV=IM và ±1 quantum khi reprice pending. Giữ đúng IM kinh tế với hai cách biểu diễn lot. |
| CL167 | CL108 F4 | Scale đồng thời vốn và notional, đo shortfall thực khác 0 ngay sát biên để bắt tolerance quá rộng. |
| CL168 | CL111 F3 | Lệnh đóng đã nhận, lệnh thêm tiêu phần phí, hủy lệnh thêm trước match. Đối soát quyền theo thời điểm. |
| CL169 | CL112 | Chia phí lệnh đóng thành hai lần fill, đảo priority lệnh thêm cùng tick, đối chiếu tiền từng owner. |
| CL170 | CL138 | Archive hai episode cùng giá khác mã, hoán đổi parent rồi ghim lại. Phân loại integrity và economic linkage. |
| CL171 | CL138 | Dùng lại trade ID ở mã khác, đọc page theo hai kích thước. Đối chiếu duplicate và tổng cash. |
| CL172 | CL138 | Chia page đúng giữa fill và fee, archive rồi đọc ở cutoff nhận phí. Kiểm clock và số lần ghi. |
| CL173 | CL116 | FX TTL ±1 ns khi mark không đổi, thay receipt lúc reconnect và kiểm tính khả dụng của NAV. |
| CL174 | CL116 | Hai ví có FX hết hạn lệch nhau một tick. Xác định ví nào ảnh hưởng admission và snapshot. |
| CL175 | CL116 | Đổi riêng FX tương lai sau lần đóng cuối, so pnl trước cutoff và terminal valuation. |
| CL176 | CL128 | V4 và BAR1M trên đường giá đơn điệu từng đoạn, tách trường hợp cùng OHLC nhưng quay đầu sau entry. |
| CL177 | CL103 | Trên phần giao trailing so gap qua trigger với chạm đúng tick rồi hồi. Tách trigger và execution price. |
| CL178 | CL117 | Oracle depth FOK thiếu một lot rồi IOC khác chủ, so với hai IOC và kiểm tài sản sau reject. |
| CL179 | CL136 | Replay liền và restore sau từng lần đóng, đối soát account, episode, archive và win rate cùng cutoff. |
