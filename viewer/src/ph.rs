//! ph, the terminal multiplexer: which sessions are live in a pane, and the way there.
use std::collections::HashMap;
use std::process::{Command, Stdio};

#[derive(Clone, Debug, PartialEq)]
pub struct Pane {
    pub pane: String,
    pub state: String,
    pub message: String,
}

#[derive(Clone)]
pub struct Ph(pub String);

impl Ph {
    /// ph, if this runs in one of its panes.
    pub fn here() -> Option<Ph> {
        std::env::var_os("PH_PANE")?;
        Some(Ph(std::env::var("PH_BIN").unwrap_or_else(|_| "ph".into())))
    }

    fn run(&self, args: &[&str]) -> Result<String, String> {
        let done = Command::new(&self.0).args(args).stdin(Stdio::null()).output().map_err(|error| format!("{}: {error}", self.0))?;
        let text = |raw: &[u8]| String::from_utf8_lossy(raw).trim().to_string();
        if done.status.success() { Ok(text(&done.stdout)) } else { Err(text(&done.stderr)) }
    }

    /// The panes with a session, by the id of the session.
    pub fn live(&self) -> Result<HashMap<String, Pane>, String> {
        let all: serde_json::Value = serde_json::from_str(&self.run(&["ls", "--json"])?).map_err(|error| error.to_string())?;
        let text = |pane: &serde_json::Value, name: &str| pane.get(name).and_then(|v| v.as_str()).unwrap_or_default().to_string();
        let panes = all.as_array().into_iter().flatten().filter(|pane| !text(pane, "session").is_empty());
        Ok(panes.map(|pane| (text(pane, "session"), Pane { pane: text(pane, "pane"), state: text(pane, "state"), message: text(pane, "message") })).collect())
    }

    /// To the pane of a session, or on with it in a new tab, which then is in front.
    pub fn go(&self, session: &str, pane: Option<&Pane>) -> Result<String, String> {
        let pane = match pane {
            Some(pane) => pane.pane.clone(),
            None => self.run(&["open", session, "--tab"])?,
        };
        self.run(&["focus", &pane]).map(|_| format!("went to {pane}"))
    }

    /// Whether this runs in a popup, which stands before every pane that one could go to.
    pub fn popup(&self) -> bool {
        let all: serde_json::Value = self.run(&["ls", "--json"]).ok().and_then(|all| serde_json::from_str(&all).ok()).unwrap_or_default();
        let me = std::env::var("PH_PANE").unwrap_or_default();
        all.as_array().into_iter().flatten().any(|pane| pane["pane"] == me.as_str() && pane["tab_name"] == "popup")
    }
}
