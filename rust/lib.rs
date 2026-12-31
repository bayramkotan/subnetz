//! subnetz: an IPv4 and IPv6 addressing and subnetting engine that explains its answers.
//!
//! Every front end (desktop, command line, Node, browser) talks to the same function, [`call`]:
//! a JSON request goes in, a JSON answer comes out.
//!
//! ```
//! let out = subnetz::call(r#"{"op":"inspect","net":"192.168.10.77/26"}"#);
//! assert!(out.contains("\"network\":\"192.168.10.64\""));
//! ```

pub mod cli;
pub mod content;
pub mod ip4;
pub mod ip6;
pub mod journey;
mod ops;
mod quiz;

pub use ops::{call, dispatch};

pub const VERSION: &str = env!("CARGO_PKG_VERSION");

#[cfg(feature = "python")]
mod python {
    use pyo3::prelude::*;

    /// Send one JSON request to the engine and get the JSON answer.
    #[pyfunction]
    fn call(request: &str) -> String {
        crate::call(request)
    }

    #[pymodule]
    fn _engine(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add("__version__", crate::VERSION)?;
        m.add_function(wrap_pyfunction!(call, m)?)
    }
}

/// Plain WebAssembly interface: write the request at `sz_alloc(len)`, run `sz_call(ptr, len)`,
/// read `[u32 length][bytes]` at the returned address, then `sz_free` it with `length + 4`.
#[cfg(target_arch = "wasm32")]
mod wasm {
    fn layout(len: usize) -> std::alloc::Layout {
        std::alloc::Layout::from_size_align(len.max(1), 4).unwrap()
    }

    #[no_mangle]
    pub extern "C" fn sz_alloc(len: usize) -> *mut u8 {
        unsafe { std::alloc::alloc(layout(len)) }
    }

    /// # Safety
    /// `ptr` must come from `sz_alloc` or `sz_call` with the same length.
    #[no_mangle]
    pub unsafe extern "C" fn sz_free(ptr: *mut u8, len: usize) {
        std::alloc::dealloc(ptr, layout(len));
    }

    /// # Safety
    /// `ptr` must point to `len` readable bytes.
    #[no_mangle]
    pub unsafe extern "C" fn sz_call(ptr: *const u8, len: usize) -> *mut u8 {
        let request = String::from_utf8_lossy(std::slice::from_raw_parts(ptr, len)).into_owned();
        let answer = crate::call(&request);
        let out = sz_alloc(answer.len() + 4);
        std::ptr::copy_nonoverlapping((answer.len() as u32).to_le_bytes().as_ptr(), out, 4);
        std::ptr::copy_nonoverlapping(answer.as_ptr(), out.add(4), answer.len());
        out
    }
}
