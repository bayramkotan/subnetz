#!/usr/bin/env node
import { ask } from "./index.js";

const args = process.argv.slice(2);
// the WebAssembly engine has no clock, so a new quiz gets its seed here
if (args[0] === "quiz" && !args.includes("--seed")) args.push("--seed", String(Date.now() % 1000000));
const env = process.env.LC_ALL || process.env.LC_MESSAGES || process.env.LANG || Intl.DateTimeFormat().resolvedOptions().locale;
const { code, text } = ask("cli", { args, lang: env.toLowerCase().startsWith("tr") ? "tr" : "en" });
(code ? console.error : console.log)(text);
process.exitCode = code;
