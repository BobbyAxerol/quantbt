//! Order control extends the existing causal/financial session. No additional
//! scheduler, cash book, venue service or callback-side matching loop.

mod account_feedback;
mod admission;
mod business;
mod frontiers;
mod algorithm_guards;
mod algorithm_reports;
mod algorithms;
mod control;
mod depth_fills;
mod dispatch;
mod effective_rules;
mod emission;
mod fills;
mod financial;
mod liquidity;
mod liquidity_queue;
mod matching;
mod metadata;
mod packages;
mod observed;
mod quantities;
mod reports;
mod resources;
mod risk;
mod scheduling;
pub(in crate::account::carry) mod ta_bar_controller;
