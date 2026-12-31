//! Pinned family page writer route for CI and local checks.
//!
//! The page module is a verbatim copy of `src/page.rs` from alacripose/orchestration-devkit at the
//! pin recorded in PIN.json. This binary exposes only the `page` route flags the family door uses:
//!
//!     page-writer page --pins landing/index.pins.json --out landing/index.html --check
//!     page-writer page --pins landing/index.pins.json --page build --out landing/build.html --check
//!     page-writer page --audit landing/index.html
//!
//! It writes no marker and keeps no state. Every refusal comes from the pinned page module itself.

mod act {
    // `page::repo_root` is only used by the door's repo walk, which this route never calls.
    pub fn office() -> String {
        ".".to_string()
    }
}

mod page;

use serde_json::json;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.first().map(String::as_str) != Some("page") {
        eprintln!("usage: page-writer page --pins <json> [--page <name>] --out <html> [--check] | page-writer page --audit <html>");
        std::process::exit(2);
    }
    let mut pins = String::new();
    let mut out = String::new();
    let mut page_name = String::new();
    let mut audit = String::new();
    let mut check = false;
    let mut rest = args.iter().skip(1);
    while let Some(argument) = rest.next() {
        match argument.as_str() {
            "--pins" => pins = rest.next().cloned().unwrap_or_default(),
            "--out" => out = rest.next().cloned().unwrap_or_default(),
            "--page" => page_name = rest.next().cloned().unwrap_or_default(),
            "--audit" => audit = rest.next().cloned().unwrap_or_default(),
            "--check" => check = true,
            _ => {}
        }
    }
    let result = if !audit.is_empty() {
        page::audit(&audit)
    } else if pins.is_empty() || out.is_empty() {
        eprintln!("usage: page-writer page --pins <json> [--page <name>] --out <html> [--check] | page-writer page --audit <html>");
        std::process::exit(2);
    } else {
        page::run_with(&pins, &out, check, "", &page_name)
    };
    let answer = json!({
        "held": result.held,
        "refusal": result.refusal,
        "path": result.path,
        "bytes": result.bytes,
        "digest": result.digest,
        "state": result.state,
    });
    println!("{}", serde_json::to_string_pretty(&answer).unwrap_or_default());
    if !result.held {
        std::process::exit(1);
    }
}
