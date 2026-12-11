# MAC V0.5 · A · Đóng lỗi và nghiệm thu local

**Exit `LOCAL_PASS_READY_FOR_HOSTED_CI`.** Cặp core **1.4.0** và
native **0.4.6**, scope P00, trên nguồn nghiệm thu
`2bf43a0fb9b48bee647f7e3b98d69c3d6333083a`, tree
`48458283cbdd2a2b14b74867e8e164b97f018b48`. Commit hồ sơ A
chỉ ghi báo cáo, biên nhận và unified plan. Ghim SHA/tree mới khi chạy
Core CI và Native Gate theo phê duyệt B.
[Gói đã duyệt](pre_release_audit.md#gói-xin-duyệt-một-lần-mac-v05-audit-to-release)
· [Biên nhận](release_a_receipt.json).

| ID | Sửa và bằng chứng |
| --- | --- |
| **MAC-R01** · Q121/MAC | Xem risk gross trên vị thế và tiền đã giao cùng mark/FX đủ quyền tại client frontier. Commitment và admission ở ledger native riêng với view policy. Cặp fill 2/4 lot giữ cùng view tới receipt t10. Funding −4/−8 giữ cash policy 998 qua t15 và phân kỳ từ t16, kể cả cold restore t13. Hai vintage mark cạnh tranh giữ đúng thứ tự nguồn và mốc nhận. |
| **MAC-R02** · SDK/WFO | Dùng cùng bộ giữ quyền callback giữa direct, WFO, single-alpha và restore. Từ chối trước mở tài khoản khi strategy hoặc capital policy factory tái dùng mutable state. Claim batch có đối chứng thất bại toàn bộ và hai run độc lập đồng thời. Python actor dùng slots cần weak reference. |
| **MAC-R03** · Release owner | Ghim version ở metadata, uv/Cargo lock, registry, current-source guard và consumer roster. Hai core wheel trùng cả **880** runtime members, đúng pin companion và cùng ELF. Cài ngoài checkout, `pip check`, thử core mới ghép ELF PyPI cũ và cài rollback đúng cặp **1.3.0/0.4.5** đều đạt theo kỳ vọng. |

Hai bản cài đạt **501 ca mỗi role**, gồm 12 ca mới, 88 MAC, 173
chronology/lifecycle/funding/WFO guards, 180 package/identity và 48
ca cho các route của issue #70/#71. Ví dụ public giữ cash 996 và
NAV 1.026. Rustfmt, Clippy và 10 source gate đều đạt.
Giữ log Clippy lần đầu lỗi kiểu ID mark/FX. Roster local sau đó
phát hiện hai test stand-in WFO thiếu trường `portfolio` và tài liệu
cài native ghi bản cũ, đã sửa và chạy lại đúng các nhóm đó trên cùng
wheel. Báo cáo giữ evidence lần đầu cùng lượt đã qua.

Native ELF `83362c384d5aa883bcd18fdbf66f7d13a13be66566fa300a3417ced154e0bfe1`.
Core wheel `f1aa648f7eda472d1d9cec3d9e25375b8f7061aef3dcc27bca5eae1aebb1f84a`.
Sdist `301f4637322c5b0f0714c2d37e8cb1eddba27c66362a893d315ee28e98ef4f53`.
Native wheel `199e20bd0cf9634eda96990732fb96eb51f78ebcbea47d330aee2a84bea926b4`.
Cleanup thu **1.657.208.832 byte**, **39.272 inode** và xác minh lại
**145 tệp** giữ lại. Raw evidence ở `.maturin/mac-v05/gate-s/release-a`.

Issue #70 tiếp tục theo route native net-output và legacy spec.
Issue #71 giữ điều kiện Original và hành vi legacy đã ghi. Hai issue
có ca hồi quy trên candidate và phần còn mở theo nội dung public.
[Rà soát issue](pre_release_audit.md#phạm-vi-công-bố-và-issue).
