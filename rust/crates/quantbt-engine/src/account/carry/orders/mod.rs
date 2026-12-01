//! Order control extends the existing causal/financial session. No additional
//! scheduler, cash book, venue service or callback-side matching loop.

mod account_feedback;
mod imported_product_receipts;
mod imported_order_receipts;
mod imported_working_orders;
mod imported_modeled_orders;
mod product_expiry;
mod admission;
mod algorithm_guards;
mod algorithm_reports;
mod algorithms;
mod business;
pub(in crate::account::carry) mod close_all;
mod control;
mod depth_definition;
mod depth_fills;
mod dispatch;
mod effective_rules;
mod emission;
mod fills;
mod financial;
mod frontiers;
mod immediate;
mod liquidity;
mod liquidity_queue;
mod matching;
mod metadata;
mod observed;
mod packages;
mod quantities;
mod reports;
mod resources;
mod revised_reductions;
mod risk;
pub(in crate::account::carry) use risk::validate_maintenance_ingress;
mod scheduling;
pub(in crate::account::carry) mod ta_bar_controller;
