//! Order control extends the existing causal/financial session. No additional
//! scheduler, cash book, venue service or callback-side matching loop.

mod admission;
mod account_feedback;
mod control;
mod dispatch;
mod emission;
mod effective_rules;
mod fills;
mod financial;
mod matching;
mod metadata;
mod observed;
mod quantities;
mod reports;
mod resources;
mod risk;
mod scheduling;
