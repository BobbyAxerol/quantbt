//! Commit provenance is reduced from actual reports, never inferred from intent.
use super::*;
use crate::orders::execution_v1::package_output::PackageMatchV1;
impl CarrySessionV1 {
    pub(in crate::account::carry) fn package_match_sources(
        &self,
    ) -> BTreeMap<u64, Vec<PackageMatchV1>> {
        let Some(order) = &self.order_execution else {
            return BTreeMap::new();
        };
        if order.packages.is_empty() {
            return BTreeMap::new();
        }
        let causes: BTreeSet<_> = order
            .reports
            .values()
            .filter(|r| r.report.kind == OrderReportKindV1::Filled)
            .map(|r| r.cause)
            .collect();
        let mut output = BTreeMap::<u64, Vec<PackageMatchV1>>::new();
        for id in causes {
            let Some(event) = self.economic.get(&id) else {
                continue;
            };
            if let CarryActionV1::Order(OrderActionV1::PackageAtomic {
                package_id,
                quote_id,
                units,
            }) = &event.action
            {
                output.entry(*package_id).or_default().push(PackageMatchV1 {
                    source_event_id: id,
                    quote_id: *quote_id,
                    units: *units,
                    economic_at: event.economic_at,
                    available_at: event.available_at,
                });
            }
        }
        output
    }
}
