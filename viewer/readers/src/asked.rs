//! What is asked for, and how a file is read for it.
use serde_json::Value;
use std::io::{BufRead, BufReader};
use std::path::Path;

/// What the caller wants to have read.
#[derive(Default)]
pub struct Asked {
    /// Only sessions in these folders. Empty means all.
    pub folders: Vec<String>,
}

impl Asked {
    pub fn wants(&self, folder: &str) -> bool {
        self.folders.is_empty() || self.folders.iter().any(|one| folder.strip_prefix(one.as_str()).is_some_and(|rest| rest.is_empty() || rest.starts_with('/')))
    }

    /// Gives each record of a file with its line. With a list of folders, a record counts only while the session is in
    /// one of them, and a file that never names a folder is left out.
    pub fn each_record(&self, path: &Path, take: &mut dyn FnMut(Value, i64)) {
        let Ok(file) = std::fs::File::open(path) else { return };
        let mut reader = BufReader::with_capacity(1 << 20, file);
        let (mut text, mut line, mut inside, mut early) = (Vec::new(), 0, self.folders.is_empty().then_some(true), Vec::new());
        while { text.clear(); reader.read_until(b'\n', &mut text).unwrap_or(0) > 0 } {
            line += 1;
            let Some(record) = crate::utils::record(&text) else { continue };
            if !self.folders.is_empty() {
                if let Some(folder) = folder_of(&record) {
                    inside = Some(self.wants(folder));
                }
            }
            match inside {
                None => early.push((record, line)),
                Some(false) => early.clear(),
                Some(true) => {
                    early.drain(..).for_each(|(record, line)| take(record, line));
                    take(record, line);
                }
            }
        }
    }
}

/// The working folder that a record names. Claude Code, Codex and Copilot write it in three places.
pub fn folder_of(record: &Value) -> Option<&str> {
    ["/cwd", "/payload/cwd", "/data/context/cwd", "/data/cwd"].iter().find_map(|at| record.pointer(at)?.as_str())
}

/// A table of rows that come from many files.
pub trait FromFiles: Sized + 'static {
    type File: Send + Sync + 'static;
    type Row: Send + 'static;

    fn files(base: &Path, source: Option<&str>) -> Vec<Self::File>;
    fn path(file: &Self::File) -> &Path;
    fn read(file: &Self::File, asked: &Asked) -> Vec<Self::Row>;
}
