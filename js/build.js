// Builds js/subnetz.wasm. Needs Rust with the wasm32-unknown-unknown target.
import { execFileSync } from "node:child_process";
import { copyFileSync, statSync } from "node:fs";

const target = "wasm32-unknown-unknown";
execFileSync("cargo", ["rustc", "--release", "--locked", "--lib", "--crate-type", "cdylib", "--target", target], { stdio: "inherit" });
copyFileSync(`target/${target}/release/subnetz.wasm`, "js/subnetz.wasm");
console.log(`js/subnetz.wasm: ${Math.round(statSync("js/subnetz.wasm").size / 1024)} KB`);
