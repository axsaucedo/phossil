//! The part of the duckdb crate that agent_data uses, on DuckDB's C interface. Not for release: it builds the extension where the crate can't be fetched.
use std::ffi::{c_char, c_int, c_void, CStr, CString};
type P = *mut c_void; type U = u64;
extern "C" {
    fn shim_open(i: P, a: P) -> P; fn shim_type(i: c_int) -> P; fn shim_register(c: P, n: *const c_char, x: P, b: extern "C" fn(P), i: extern "C" fn(P), f: extern "C" fn(P, P), names: *const *const c_char, types: *const P, k: c_int) -> c_int;
    fn shim_bind_column(b: P, n: *const c_char, t: P); fn shim_named(b: P, n: *const c_char) -> P; fn shim_count(b: P) -> U; fn shim_param(b: P, i: U) -> P; fn shim_text(v: P) -> *mut c_char; fn shim_free(p: P); fn shim_free_value(p: P);
    fn shim_set_bind(b: P, d: P, f: extern "C" fn(P)); fn shim_bind_error(b: P, e: *const c_char); fn shim_set_init(b: P, d: P, f: extern "C" fn(P)); fn shim_threads(b: P, n: U); fn shim_get_bind(f: P) -> P; fn shim_get_init(f: P) -> P;
    fn shim_vector(c: P, i: U) -> P; fn shim_size(c: P, n: U); fn shim_put(v: P, r: U, s: *const c_char, n: U); fn shim_null(v: P, r: U); fn shim_data(v: P) -> P;
}
pub use macros::duckdb_entrypoint_c_api;
pub type Error = Box<dyn std::error::Error>;
pub type Result<T, E = Error> = std::result::Result<T, E>;
pub struct Connection(P);
pub unsafe fn open(info: P, access: P) -> Option<Connection> { let c = shim_open(info, access); (!c.is_null()).then_some(Connection(c)) }
impl Connection {
    pub fn register_table_function<T: vtab::VTab>(&self, name: &str) -> Result<()> {
        let n = CString::new(name)?; let named = T::named_parameters().unwrap_or_default();
        let names: Vec<CString> = named.iter().map(|(n, _)| CString::new(n.as_str()).unwrap()).collect(); let ptrs: Vec<_> = names.iter().map(|n| n.as_ptr()).collect(); let types: Vec<P> = named.iter().map(|(_, t)| t.0).collect();
        let ok = unsafe { shim_register(self.0, n.as_ptr(), std::ptr::null_mut(), vtab::bind::<T>, vtab::init::<T>, vtab::func::<T>, ptrs.as_ptr(), types.as_ptr(), ptrs.len() as c_int) };
        if ok != 0 { Ok(()) } else { Err("not registered".into()) }
    }
}
pub mod core {
    use super::*;
    #[derive(Clone, Copy)] pub enum LogicalTypeId { Boolean = 1, Integer = 4, Bigint = 5, Double = 11, Varchar = 17 }
    pub struct LogicalTypeHandle(pub(crate) P);
    impl From<LogicalTypeId> for LogicalTypeHandle { fn from(i: LogicalTypeId) -> Self { Self(unsafe { shim_type(i as c_int) }) } }
    pub struct DataChunkHandle(pub(crate) P);
    impl DataChunkHandle { pub fn flat_vector(&self, c: usize) -> FlatVector { FlatVector(unsafe { shim_vector(self.0, c as U) }) } pub fn set_len(&self, n: usize) { unsafe { shim_size(self.0, n as U) } } }
    pub struct FlatVector(P);
    impl FlatVector { pub fn set_null(&mut self, r: usize) { unsafe { shim_null(self.0, r as U) } } pub unsafe fn as_mut_slice<T>(&mut self) -> &mut [T] { std::slice::from_raw_parts_mut(shim_data(self.0) as *mut T, 2048) } }
    pub trait Inserter<T> { fn insert(&self, r: usize, v: T); }
    impl Inserter<CString> for FlatVector { fn insert(&self, r: usize, v: CString) { let b = v.as_bytes(); unsafe { shim_put(self.0, r as U, b.as_ptr() as _, b.len() as U) } } }
    impl Inserter<&str> for FlatVector { fn insert(&self, r: usize, v: &str) { unsafe { shim_put(self.0, r as U, v.as_ptr() as _, v.len() as U) } } }
}
pub mod vtab {
    use super::{core::*, *};
    pub struct BindInfo(P); pub struct InitInfo(P); pub struct TableFunctionInfo<T>(P, std::marker::PhantomData<T>);
    pub struct Value(P);
    impl std::fmt::Display for Value { fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { unsafe { let s = shim_text(self.0); if s.is_null() { return Ok(()); } let r = f.write_str(&CStr::from_ptr(s).to_string_lossy()); shim_free(s as P); r } } }
    impl Drop for Value { fn drop(&mut self) { unsafe { shim_free_value(self.0) } } }
    impl BindInfo {
        pub fn add_result_column(&self, n: &str, t: LogicalTypeHandle) { let n = CString::new(n).unwrap(); unsafe { shim_bind_column(self.0, n.as_ptr(), t.0) } }
        pub fn get_named_parameter(&self, n: &str) -> Option<Value> { let n = CString::new(n).unwrap(); let v = unsafe { shim_named(self.0, n.as_ptr()) }; (!v.is_null()).then_some(Value(v)) }
        pub fn get_parameter_count(&self) -> u64 { unsafe { shim_count(self.0) } } pub fn get_parameter(&self, i: u64) -> Value { Value(unsafe { shim_param(self.0, i) }) }
    }
    impl InitInfo { pub fn set_max_threads(&self, n: u64) { unsafe { shim_threads(self.0, n) } } pub fn get_bind_data<B>(&self) -> *const B { std::ptr::null() } }
    impl<T: VTab> TableFunctionInfo<T> { pub fn get_bind_data(&self) -> &T::BindData { unsafe { &*(shim_get_bind(self.0) as *const T::BindData) } } pub fn get_init_data(&self) -> &T::InitData { unsafe { &*(shim_get_init(self.0) as *const T::InitData) } } }
    pub trait VTab: Sized {
        type InitData: Sized + Send + Sync; type BindData: Sized + Send + Sync;
        fn bind(b: &BindInfo) -> Result<Self::BindData, Box<dyn std::error::Error>>; fn init(i: &InitInfo) -> Result<Self::InitData, Box<dyn std::error::Error>>;
        fn func(f: &TableFunctionInfo<Self>, o: &mut DataChunkHandle) -> Result<(), Box<dyn std::error::Error>>; fn named_parameters() -> Option<Vec<(String, LogicalTypeHandle)>> { None } fn parameters() -> Option<Vec<LogicalTypeHandle>> { None }
    }
    extern "C" fn del<T>(p: P) { unsafe { drop(Box::from_raw(p as *mut T)) } }
    pub(crate) extern "C" fn bind<T: VTab>(b: P) { unsafe { match T::bind(&BindInfo(b)) { Ok(d) => shim_set_bind(b, Box::into_raw(Box::new(d)) as P, del::<T::BindData>), Err(e) => { let e = CString::new(e.to_string()).unwrap(); shim_bind_error(b, e.as_ptr()) } } } }
    pub(crate) extern "C" fn init<T: VTab>(b: P) { unsafe { if let Ok(d) = T::init(&InitInfo(b)) { shim_set_init(b, Box::into_raw(Box::new(d)) as P, del::<T::InitData>) } } }
    pub(crate) extern "C" fn func<T: VTab>(f: P, o: P) { let _ = T::func(&TableFunctionInfo(f, std::marker::PhantomData), &mut DataChunkHandle(o)); }
}
