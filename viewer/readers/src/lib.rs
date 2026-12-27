//! Reads the session files of AI coding agents. The DuckDB extension agent_data and other programs are built on it.
pub mod asked;
pub mod calls;
pub mod conversations;
pub mod detect;
pub mod session;
pub mod types;
pub mod usage;
pub mod utils;
#[cfg(feature = "cursor")]
pub mod vscdb;
