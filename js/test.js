import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { createServer } from "node:http";
import test from "node:test";
import { ask, SubnetzError } from "./index.js";
import { load } from "./browser.js";

const { version } = JSON.parse(readFileSync(new URL("../package.json", import.meta.url)));

test("inspect", () => {
  assert.equal(ask("version").version, version);
  assert.equal(ask("inspect", { net: "192.168.10.77/26" }).broadcast, "192.168.10.127");
});

test("IPv6", () => {
  const v = ask("inspect", { net: "FE80:0:0:0:021a:2bff:fe3c:4d5e" });
  assert.equal(v.address, "fe80::21a:2bff:fe3c:4d5e");
  assert.equal(v.mac, "00:1a:2b:3c:4d:5e");
  assert.equal(v.size, "18446744073709551616");
});

test("errors carry a code and a translated message", () => {
  assert.throws(() => ask("inspect", { net: "1.2.3.256", lang: "tr" }), (e) => e instanceof SubnetzError && e.code === "octet_range" && e.message.includes("8 bite"));
});

test("memory stays sound over many calls", () => {
  for (let i = 0; i < 3000; i++) ask("lessons", { lang: i % 2 ? "en" : "tr" });
  assert.equal(ask("split", { net: "10.0.0.0/8", to: 24, limit: 4096 }).subnets.length, 4096);
});

test("browser entry", async () => {
  const wasm = readFileSync(new URL("./subnetz.wasm", import.meta.url));
  const server = createServer((_, res) => res.end(wasm)).listen(0);
  await new Promise((ok) => server.once("listening", ok));
  const there = await load(`http://127.0.0.1:${server.address().port}/`);
  assert.equal(there("same", { a: "10.0.0.5/24", b: "10.0.1.5" }).same, false);
  server.close();
});

test("command line", () => {
  const cli = new URL("./cli.js", import.meta.url).pathname;
  assert.match(execFileSync("node", [cli, "10.0.0.1/8"], { encoding: "utf8" }), /10\.255\.255\.255/);
  assert.match(execFileSync("node", [cli, "quiz"], { encoding: "utf8" }), /--seed \d+/);
  assert.equal(spawnSync("node", [cli, "1.2.3"]).status, 1);
});
