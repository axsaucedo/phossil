pub fn home_dir() -> Option<std::path::PathBuf> { std::env::var_os("HOME").map(Into::into) }
