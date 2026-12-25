import { connect, SubnetzError } from "./engine.js";

/** Load the engine in a browser: `const ask = await load()`. */
export async function load(url = new URL("./subnetz.wasm", import.meta.url)) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`subnetz.wasm: HTTP ${response.status}`);
  const { instance } = await WebAssembly.instantiate(await response.arrayBuffer(), {});
  return connect(instance.exports);
}
export { SubnetzError };
