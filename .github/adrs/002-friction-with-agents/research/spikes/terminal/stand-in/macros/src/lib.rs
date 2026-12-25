use proc_macro::TokenStream;
#[proc_macro_attribute]
pub fn duckdb_entrypoint_c_api(_: TokenStream, item: TokenStream) -> TokenStream {
    let more: TokenStream = r#"#[no_mangle] pub unsafe extern "C" fn agent_data_init_c_api(info: *mut std::ffi::c_void, access: *mut std::ffi::c_void) -> bool {
        match duckdb::open(info, access) { Some(con) => extension_entrypoint(con).is_ok(), None => false } }"#.parse().unwrap();
    item.into_iter().chain(more).collect()
}
