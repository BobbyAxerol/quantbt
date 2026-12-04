//! Exclusive lifecycle admission; release on ordinary errors and unwinding.

use std::sync::atomic::{AtomicBool, Ordering};

pub(crate) struct WfoActivityLease<'a>(&'a AtomicBool);

impl<'a> WfoActivityLease<'a> {
    pub(crate) fn acquire(active: &'a AtomicBool, message: &str) -> Result<Self, String> {
        active
            .compare_exchange(false, true, Ordering::AcqRel, Ordering::Acquire)
            .map(|_| Self(active))
            .map_err(|_| message.to_owned())
    }
}

impl Drop for WfoActivityLease<'_> {
    fn drop(&mut self) {
        self.0.store(false, Ordering::Release);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn activity_lease_rejects_overlap_and_releases_on_error_or_unwind() {
        let active = AtomicBool::new(false);
        let failed: Result<(), String> = (|| {
            let _lease = WfoActivityLease::acquire(&active, "busy")?;
            assert!(WfoActivityLease::acquire(&active, "busy").is_err());
            Err("ordinary error".to_owned())
        })();
        assert!(failed.is_err() && !active.load(Ordering::Acquire));
        let unwound = std::panic::catch_unwind(|| {
            let _lease = WfoActivityLease::acquire(&active, "busy").unwrap();
            panic!("synthetic lifecycle unwind");
        });
        assert!(unwound.is_err() && !active.load(Ordering::Acquire));
        assert!(WfoActivityLease::acquire(&active, "busy").is_ok());
    }
}
