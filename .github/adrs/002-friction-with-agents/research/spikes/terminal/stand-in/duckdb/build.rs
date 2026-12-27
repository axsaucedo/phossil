use std::process::Command;
fn main() {
    let out = std::env::var("OUT_DIR").unwrap();
    println!("cargo:rerun-if-changed=shim.c");
    assert!(Command::new("/usr/bin/clang").args(["-O2", "-c", "shim.c", "-I../agent_data_duckdb/extension-template-c/duckdb_capi", "-o"]).arg(format!("{out}/shim.o")).status().unwrap().success());
    assert!(Command::new("/usr/bin/ar").args(["crs"]).arg(format!("{out}/libshim.a")).arg(format!("{out}/shim.o")).status().unwrap().success());
    println!("cargo:rustc-link-search=native={out}"); println!("cargo:rustc-link-lib=static=shim");
}
