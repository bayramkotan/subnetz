import { readFileSync } from "node:fs";
import { connect, SubnetzError } from "./engine.js";

const module = new WebAssembly.Module(readFileSync(new URL("./subnetz.wasm", import.meta.url)));
export const ask = connect(new WebAssembly.Instance(module, {}).exports);
export { SubnetzError };
