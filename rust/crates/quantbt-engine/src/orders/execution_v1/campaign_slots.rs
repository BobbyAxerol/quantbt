//! Pre-submit policy over native order states and delivered execution reports.

use super::{OrderDemandV1, OrderExecutionStateV1, OrderPlaceV1};
use crate::{
    account::native_currency::{FinancialErrorV1, FinancialResult},
    orders::lifecycle_v1::LifecycleV1,
};
use quantbt_domain::ids::AccountId;
use std::collections::BTreeMap;

pub const CAMPAIGN_ENTRY_SETUP_EVENT_ID: u64 = (1 << 56) + (3 << 48);

#[derive(Clone, Copy, Debug, Eq, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct CampaignEntrySlotsV1 {
    pub account: AccountId,
    pub symbol: u32,
    pub maximum: usize,
    pub entry_side: i8,
}

#[derive(Default)]
struct CampaignCommitment {
    received_open: i128,
    received_close: i128,
    close_bound: i128,
    entry_unresolved: bool,
}

impl CampaignCommitment {
    fn occupies_slot(&self) -> bool {
        self.entry_unresolved || self.received_open > self.received_close
    }
}

pub(super) struct CampaignSlotPreview {
    policy: CampaignEntrySlotsV1,
    campaigns: BTreeMap<u64, CampaignCommitment>,
    occupied: usize,
}

impl CampaignSlotPreview {
    pub(super) fn from_orders(
        policy: CampaignEntrySlotsV1,
        state: &OrderExecutionStateV1,
    ) -> FinancialResult<Self> {
        let mut campaigns = BTreeMap::<u64, CampaignCommitment>::new();
        for (_, order) in state.orders.iter() {
            let place = &order.place;
            let OrderDemandV1::Lots(total) = place.demand else {
                return Err(FinancialErrorV1::InvalidInput("campaign lot identity"));
            };
            let mut delivered_fills = 0_i128;
            let mut unresolved = !matches!(order.lifecycle.lifecycle(), LifecycleV1::Terminal(_));
            if let Some(ids) = state.report_ids_by_order.get(&place.order_id) {
                for id in ids {
                    let pending = state
                        .reports
                        .get(id)
                        .ok_or(FinancialErrorV1::InvalidInput("campaign report identity"))?;
                    if pending.delivered {
                        delivered_fills += i128::from(pending.report.fill_delta_lots);
                    } else {
                        unresolved = true;
                    }
                }
            }
            let campaign = campaigns.entry(place.task_id).or_default();
            if place.reduce_only {
                campaign.received_close += delivered_fills;
                campaign.close_bound += if unresolved {
                    i128::from(total)
                } else {
                    delivered_fills
                };
            } else {
                campaign.received_open += delivered_fills;
                campaign.entry_unresolved |= unresolved;
            }
        }
        let occupied = campaigns
            .values()
            .filter(|campaign| campaign.occupies_slot())
            .count();
        Ok(Self {
            policy,
            campaigns,
            occupied,
        })
    }

    // The preview is local to the existing command batch. Earlier accepted
    // submissions occupy capacity before later commands in the same batch.
    pub(super) fn try_place(&mut self, place: &OrderPlaceV1) -> Option<&'static str> {
        let OrderDemandV1::Lots(total) = place.demand else {
            return Some("CAMPAIGN_SLOT_SCOPE");
        };
        let expected_side = if place.reduce_only {
            -self.policy.entry_side
        } else {
            self.policy.entry_side
        };
        if place.account != self.policy.account
            || place.symbol != self.policy.symbol
            || place.side != expected_side
        {
            return Some("CAMPAIGN_SLOT_SCOPE");
        }
        let campaign = self.campaigns.entry(place.task_id).or_default();
        if place.reduce_only {
            let demand = i128::from(total);
            if campaign.close_bound + demand > campaign.received_open {
                return Some("CAMPAIGN_CLOSE_BUDGET");
            }
            campaign.close_bound += demand;
        } else if !campaign.occupies_slot() {
            if self.occupied >= self.policy.maximum {
                return Some("CAMPAIGN_SLOT_LIMIT");
            }
            campaign.entry_unresolved = true;
            self.occupied += 1;
        }
        None
    }
}
