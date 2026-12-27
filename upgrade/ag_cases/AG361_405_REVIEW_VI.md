# AG361–405 · Đối chiếu từng vòng

[Guide](../QUANTBT_BACKTEST_EXECUTION_AUDIT_GUIDE_VI.md#ag401-local)
· [Nguồn đã ghim](sources.json). Mỗi dòng liên kết bài kiểm và biên nhận.
Owner là bên phụ trách đối soát chính. Q121 quản sổ tiền, OMA quản
thứ tự lệnh, MAC quản quyết định portfolio. RI đọc theo thời điểm nhận.

Đối chiếu hai bộ JUnit với nhật ký đầu vào trên a535935, sau đó kiểm
số ID trong biên nhận ứng viên e2d27fc. Trên từng vai trò có **1.172
ID đạt, 0 lỗi, 0 bỏ qua** ở lần được nhận. AG gắn 980 nhãn mới và 192
hồi quy. Cùng một kịch bản kinh tế có thể được kiểm bằng nhiều ID.
AG362 kế thừa 54 ID cùng artifact. AG368 chỉ tính 22 ca gốc, xem
[12 ca kiểm lại và 12 bổ sung](verification-366-375.json) riêng.
Giữ nguyên các lần lỗi trước. Các giới hạn ghi trong bảng áp dụng kể
cả khi toàn bộ ID được nhận đều đạt.

| Vòng và nguồn | Route và điều kiện kiểm | Owner | Mới | Hồi quy | Đạt mỗi wheel |
|---|---|---|---:|---:|---:|
| [AG361](test_ag_r361_hedge_pool_manual_partial_second_level_breach.py) | Hedge pool, giảm thủ công từng phần trước breach mức hai | Q121 | 26 | 4 | [30](verification-361-365.json) |
| [AG362](test_ag_r362_funding_without_depth_second_rate_sign_flip.py) | V4/V5, funding đổi dấu trong lúc hết depth | OMA | 50 | 4 | [54](verification-codex-362-369.json) |
| [AG363](test_ag_r363_paid_expiry_owner_paid_shift_second_detach_old_rev.py) | Native expiry, điều chỉnh sau khi tách owner | Q121 | 14 | 2 | [16](verification-361-365.json) |
| [AG364](test_ag_r364_bar1m_cross_market_hedge_mark_expiry_permutation.py) | BAR1M hai market, mark giáp hạn | OMA | 22 | 4 | [26](verification-361-365.json) |
| [AG365](test_ag_r365_hedge_zero_net_both_sides_open_vs_one_way_flat.py) | Hedge ledger, hai phía cân bằng so với NET phẳng | Q121 | 14 | 2 | [16](verification-361-365.json) |
| [AG366](test_ag_r366_limit_bracket_open_shift_marketable_vs_retrace.py) | V4/V5 bracket, Open chạm limit và hồi giá | OMA | 36 | 16 | [52](verification-366-375.json) |
| [AG367](test_ag_r367_oco_tp_partial_replace_fok_vs_ioc_capital.py) | V4/V5 OCO, TP partial rồi REPLACE với FOK hoặc IOC | OMA | 66 | 4 | [70](verification-366-375.json) |
| [AG368](test_ag_r368_seeded_trailing_partial_stop_anchor_shift_ckpt.py) | Native trailing, đổi thời điểm tạo đỉnh rồi restore | OMA | 18 | 4 | [22](verification-366-375.json) |
| [AG369](test_ag_r369_bar1m_rational_frontier_cancel_clocks.py) | BAR1M, cancel quanh thời điểm chạm phân số | OMA | 30 | 8 | [38](verification-366-375.json) |
| [AG370](test_ag_r370_hedge_bar1m_gap_exit_owner_restore.py) | BAR1M hai bracket, gap và owner của lệnh thoát | OMA | 18 | 4 | [22](verification-366-375.json) |
| [AG371](test_ag_r371_definition_grid_reset_maker_partial_amend.py) | Native depth, reset lưới khi amend sau partial | OMA | 19 | 6 | [25](verification-366-375.json) |
| [AG372](test_ag_r372_reduce_only_reversal_timing_fok_vs_ioc_depth.py) | Native depth, reduce-only khi đảo chiều và FOK thiếu lượng | OMA | 26 | 4 | [30](verification-366-375.json) |
| [AG373](test_ag_r373_fee_tier_working_cash_starvation.py) | Native quote và depth, phí theo bậc sát tiền khả dụng | Q121 | 26 | 4 | [30](verification-366-375.json) |
| [AG374](test_ag_r374_hedge_pool_stale_print_economic_shift_resync.py) | Hedge pool, giảm lượng và print cũ sau resync | OMA | 18 | 4 | [22](verification-366-375.json) |
| [AG375](test_ag_r375_portfolio_weight_nav_vs_price_shift_ownership.py) | Portfolio, trọng số theo NAV và giá. Chỉ controller | MAC | 19 | 3 | [22](verification-366-375.json) |
| [AG376](test_ag_r376_gap_linked_stop_limit_recovery_and_tp_passed.py) | V4 stop-limit qua gap, con TP đã bị vượt | OMA | 36 | 8 | [44](verification-gap-376.json) |
| [AG377](test_ag_r377_gap_stop_fok_vs_ioc_competition.py) | V4 hai stop cạnh tranh, FOK và IOC | OMA | 36 | 4 | [40](verification-gap-376.json) |
| [AG378](test_ag_r378_minute_partial_tp_gap_zero_then_one_volume.py) | BAR1M TP partial, phút trống rồi có một lot | OMA | 18 | 4 | [22](verification-378-383.json) |
| [AG379](test_ag_r379_trailing_two_entries_extreme_order_restore.py) | Native trailing, hai lần vào và thứ tự cực trị | OMA | 18 | 4 | [22](verification-gap-376.json) |
| [AG380](test_ag_r380_halt_trailing_rate_sign_funding_restore.py) | Native halt, trailing và funding đổi dấu | OMA | 34 | 4 | [38](verification-378-383.json) |
| [AG381](test_ag_r381_sibling_fee_fok_boundary_tier_priority.py) | Native FOK, bậc phí của lệnh cùng nhóm | Q121 | 26 | 4 | [30](verification-378-383.json) |
| [AG382](test_ag_r382_shared_fee_currency_rebate_ioc_order.py) | Native IOC, rebate dùng chung đồng phí | Q121 | 22 | 12 | [34](verification-378-383.json) |
| [AG383](test_ag_r383_reserve_release_shrink_vs_cancel_late_print.py) | Native reserve, shrink và cancel trước print trễ | Q121 | 26 | 4 | [30](verification-378-383.json) |
| [AG384](test_ag_r384_order_funding_two_revisions_amend_delta.py) | Native funding, amend giữa hai revision | Q121 | 14 | 4 | [18](verification-384-385.json) |
| [AG385](test_ag_r385_maintenance_bracket_ioc_depth_boundary_reconnect.py) | BAR1M bracket, maintenance và IOC giới hạn depth | OMA | 26 | 8 | [34](verification-384-385.json) |
| [AG386](test_ag_r386_physical_expiry_receipt_order.py) | Physical expiry, thứ tự nhận report theo owner | Q121 | 14 | 2 | [16](verification-386-390.json) |
| [AG387](test_ag_r387_physical_expiry_boundary_shift.py) | Physical expiry, dịch cutoff qua biên | Q121 | 20 | 2 | [22](verification-386-390.json) |
| [AG388](test_ag_r388_physical_fx_correction_receipt_order.py) | Physical FX, correction và thứ tự nhận | Q121 | 14 | 2 | [16](verification-386-390.json) |
| [AG389](test_ag_r389_physical_hedged_expiry_delayed_payable.py) | Physical hedge, khoản phải trả tới trễ sau expiry | Q121 | 10 | 2 | [12](verification-386-390.json) |
| [AG390](test_ag_r390_physical_foreign_debt_fx_age_rounding.py) | Nợ ngoại tệ, tuổi tỷ giá và làm tròn | Q121 | 6 | 2 | [8](verification-386-390.json) |
| [AG391](test_ag_r391_inverted_correction_fee_roundtrip.py) | Native correction, đổi thứ tự nhận phí | Q121 | 18 | 4 | [22](verification-391-395.json) |
| [AG392](test_ag_r392_recorded_cumulative_bust_fee_frontier.py) | Recorded bust, phí và vốn. Confirmation sau correction còn mở | Q121 | 12 | 5 | [17](verification-391-395.json) |
| [AG393](test_ag_r393_shared_spot_batch_swapped_delayed.py) | Shared spot, hoán vị batch và receipt trễ | Q121 | 18 | 4 | [22](verification-391-395.json) |
| [AG394](test_ag_r394_shared_spot_lot_step_base_fee.py) | Shared spot, bước lot và phí base | Q121 | 18 | 4 | [22](verification-391-395.json) |
| [AG395](test_ag_r395_spot_fee_debt_minimum_quantum.py) | Spot, mức phí tối thiểu và nợ. Đã bổ sung ngưỡng tier riêng | Q121 | 14 | 6 | [20](verification-391-395.json) |
| [AG396](test_ag_r396_oco_capacity_ioc_order.py) | V4/V5, IOC và REPLACE FOK cùng capacity | OMA | 34 | 4 | [38](verification-396-400.json) |
| [AG397](test_ag_r397_trailing_reversal_threshold_shift.py) | Trailing, đảo chiều rồi chạm tại Open | OMA | 38 | 6 | [44](verification-396-400.json) |
| [AG398](test_ag_r398_bar1m_gap_child_partial_recovery.py) | BAR1M, stop-limit hồi giá và partial | OMA | 18 | 4 | [22](verification-396-400.json) |
| [AG399](test_ag_r399_fok_split_levels_priority.py) | Native FOK, hai mức giá trong hoặc ngoài limit | OMA | 18 | 4 | [22](verification-396-400.json) |
| [AG400](test_ag_r400_chase_reopen_deadline_duplicate.py) | Native chase, deadline và print trùng sau reset | OMA | 20 | 0 | [20](verification-396-400.json) |
| [AG401](test_ag_r401_bar1m_joint_margin_stress_sweep.py) | BAR1M joint stress, admission kiểm riêng bằng vốn sau phí | Q121 | 14 | 2 | [16](verification-401-405.json) |
| [AG402](test_ag_r402_hedge_bar1m_risk_touch_stale.py) | BAR1M hedge, mark trễ. Thiếu hai touch cách một tick | OMA | 10 | 2 | [12](verification-401-405.json) |
| [AG403](test_ag_r403_oma_funding_episode_custody_split.py) | BAR1M funding theo side. Thiếu sửa bill sau khi phía kia đóng | Q121 | 8 | 0 | [8](verification-401-405.json) |
| [AG404](test_ag_r404_bar1m_pooled_three_market_wallets.py) | BAR1M ba market, ưu tiên IOC. Thiếu hoán vị khai báo giữ nguyên ưu tiên | Q121 | 10 | 2 | [12](verification-401-405.json) |
| [AG405](test_ag_r405_resolution_bar1m_vs_coarse_walks.py) | BAR1M, TP/SL cố định. Thiếu trailing ở ranh giới phút | OMA | 8 | 6 | [14](verification-401-405.json) |

## Phần kiểm thêm của Codex tại AG386–405

Tách riêng 125 ID mỗi wheel, gồm [18 FX](verification-owner-fx.json),
[43 phí](verification-fee-collisions.json), [36 khớp sát biên](verification-protected-touch.json),
[12 IM](verification-joint-frontier.json) và [16 funding](verification-third-wallet.json).
Không cộng các lần đổi giá tương lai hay rate trong một ID thành ID mới.
AG401 và AG404 đã có đối chứng riêng. Các lần nộp tiếp theo của AG
dùng attempt riêng. Chỉ nhận các tổ hợp đã chạy và giữ trạng thái
PARTIAL cho yêu cầu chưa có dữ liệu kết hợp.
