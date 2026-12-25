//! Endless practice questions. A question is fully decided by (kind, level, seed), so an answer can be
//! checked later without keeping any state.
use crate::content::{fill, text, texts};
use crate::ip4::*;
use crate::ops::get;
use serde_json::{json, Value};

pub const KINDS: &[&str] = &[
    "to_binary", "from_binary", "prefix_to_mask", "mask_to_prefix", "network", "broadcast", "host_count",
    "last_host", "same_network", "prefix_for_hosts", "subnet_count", "scope", "summarize",
];

/// mulberry32
struct Rng(u32);

impl Rng {
    fn next(&mut self) -> u32 {
        self.0 = self.0.wrapping_add(0x6D2B_79F5);
        let mut t = self.0;
        t = (t ^ (t >> 15)).wrapping_mul(t | 1);
        t ^= t.wrapping_add((t ^ (t >> 7)).wrapping_mul(t | 61));
        t ^ (t >> 14)
    }
    fn range(&mut self, lo: u32, hi: u32) -> u32 {
        lo + self.next() % (hi - lo + 1)
    }
    fn pick<'a, T>(&mut self, xs: &'a [T]) -> &'a T {
        &xs[self.next() as usize % xs.len()]
    }
}

struct Q {
    vars: Vec<(&'static str, String)>,
    answer: String,
    choices: Vec<&'static str>,
    board: Option<Net>,
}

fn build(kind: &str, level: u32, seed: u32) -> Option<Q> {
    let salt = KINDS.iter().position(|k| *k == kind)? as u32;
    let mut r = Rng(seed ^ (salt * 7919) ^ (level << 20));
    // level 1 stays in the last octet, 2 adds the third, 3 uses every length
    let (lo, hi) = match level { 1 => (25, 29), 2 => (17, 30), _ => (9, 30) };
    let base = *r.pick(&[0x0A00_0000u32, 0xAC10_0000, 0xC0A8_0000]);
    let room = match base >> 24 { 10 => 8, 172 => 12, _ => 16 };
    let mut p = r.range(lo.max(room), hi) as u8;
    if p == 24 { p = 26; }
    let mut n = Net::new(base | (r.next() & !mask(room as u8)), p);
    if n.addr == n.network() || n.addr == n.broadcast() {
        n.addr = n.network() + 1 + r.range(0, (size(p) - 3).min(1 << 20) as u32);
    }
    let m = mask(p);
    let octet = (p as usize - 1) / 8;
    let step = 256 - m.to_be_bytes()[octet] as u32;
    let value = n.addr.to_be_bytes()[octet] as u32;
    let from = value / step * step;
    let mut vars = vec![
        ("addr", dotted(n.addr)), ("p", p.to_string()), ("mask", dotted(m)), ("net", dotted(n.network())),
        ("bcast", dotted(n.broadcast())), ("octet", (octet + 1).to_string()), ("value", value.to_string()),
        ("step", step.to_string()), ("from", from.to_string()), ("next", (from + step).to_string()),
        ("to", (from + step - 1).to_string()), ("hostbits", (32 - p).to_string()), ("size", size(p).to_string()),
        ("usable", usable(p).to_string()), ("maskoctet", (256 - step).to_string()), ("last", dotted(n.last())),
        ("full", (p / 8).to_string()), ("rest", (p % 8).to_string()),
    ];
    let mut choices = vec![];
    let mut board = Some(n);
    let answer = match kind {
        "to_binary" | "from_binary" => {
            let v = match level { 1 => 1 << r.range(0, 6) | 128 >> r.range(0, 3), _ => r.range(3, 254) };
            let bits = format!("{v:08b}");
            let sum: Vec<String> = (0..8).rev().filter(|i| v >> i & 1 == 1).map(|i| (1u32 << i).to_string()).collect();
            vars.extend([("n", v.to_string()), ("bits", bits.clone()), ("sum", sum.join(" + "))]);
            board = Some(Net::new(v, 24));
            if kind == "to_binary" { bits } else { v.to_string() }
        }
        "prefix_to_mask" => dotted(m),
        "mask_to_prefix" => format!("/{p}"),
        "network" => dotted(n.network()),
        "broadcast" => dotted(n.broadcast()),
        "last_host" => dotted(n.last()),
        "host_count" => usable(p).to_string(),
        "same_network" => {
            let near = r.next().is_multiple_of(2);
            let mut other = n.network() ^ if near { 0 } else { 1u32 << (32 - p) };
            other += r.range(1, (size(p) - 2).min(1 << 24) as u32);
            if other == n.addr {
                other = if other == n.last() { other - 1 } else { other + 1 };
            }
            let b = Net::new(other, p);
            vars.extend([("b", dotted(other)), ("netb", dotted(b.network()))]);
            choices = vec!["yes", "no"];
            (if near { "yes" } else { "no" }).into()
        }
        "prefix_for_hosts" => {
            let top = match level { 1 => 120, 2 => 2000, _ => 60000 };
            let h = r.range(3, top) as u64;
            let q = prefix_for_hosts(h).unwrap();
            vars.extend([("hosts", h.to_string()), ("need", (h + 2).to_string()), ("q", q.to_string()),
                         ("bits", (32 - q).to_string()), ("power", size(q).to_string())]);
            board = Some(Net::new(n.network(), q));
            format!("/{q}")
        }
        "subnet_count" => {
            let from = p - r.range(1, (p as u32 - 8).min(match level { 1 => 3, 2 => 6, _ => 10 })) as u8;
            vars.extend([("parent", format!("{}/{from}", dotted(n.addr & mask(from)))), ("pp", from.to_string()),
                         ("borrow", (p - from).to_string())]);
            (1u64 << (p - from)).to_string()
        }
        "scope" => {
            choices = vec!["private", "public", "loopback", "link-local", "cgnat", "multicast", "documentation"];
            let want = *r.pick(&choices[..if level == 1 { 4 } else { 7 }]);
            let blocks: Vec<Net> = SPECIAL.iter().filter(|s| s.2 == want)
                .map(|s| Net::new(parse_addr(s.0).unwrap(), s.1)).collect();
            let a = if blocks.is_empty() {
                // half of these sit just outside a private block, where mistakes happen
                let tricky = [0xAC20_0000u32, 0xAC0F_0000, 0xC0A9_0000, 0x0B00_0000, 0x6480_0000];
                r.pick(&tricky) | r.range(1, 0xFFFE)
            } else {
                let b = *r.pick(&blocks);
                b.network() | (r.next() & !mask(b.prefix)) | 1
            };
            let (kind, block, rfc) = scope(a);
            vars.extend([("a", dotted(a)), ("block", block), ("rfc", rfc.into())]);
            board = Some(Net::new(a, SPECIAL.iter().find(|s| s.2 == kind).map_or(8, |s| s.1)));
            kind.into()
        }
        "summarize" => {
            let bits = r.range(1, level.min(3)) as u8;
            let child = 24u8;
            let top = Net::new(n.addr, child - bits);
            let list: Vec<String> = (0..1u32 << bits)
                .map(|i| Net::new(top.network() + i * 256, child).cidr()).collect();
            vars.extend([("list", list.join(", ")), ("count", list.len().to_string()), ("k", bits.to_string()),
                         ("child", child.to_string()), ("q", (child - bits).to_string()), ("sum", top.cidr())]);
            board = Some(Net::new(top.network(), top.prefix));
            top.cidr()
        }
        _ => return None,
    };
    Some(Q { vars, answer, choices, board })
}

fn load(req: &Value) -> Result<(&str, u32, u32, Q)> {
    let seed = req["seed"].as_u64().unwrap_or(1) as u32;
    let level = req["level"].as_u64().unwrap_or(1).clamp(1, 3) as u32;
    let kind = match get(req, "kind") {
        "" | "mixed" => KINDS[Rng(seed).next() as usize % KINDS.len()],
        k => k,
    };
    match build(kind, level, seed) {
        Some(q) => Ok((kind, level, seed, q)),
        None => err("unknown_quiz", kind),
    }
}

fn label(lang: &str, choice: &str) -> String {
    match text(lang, &["scopes", choice]) {
        "" => text(lang, &["choices", choice]).into(),
        s => s.into(),
    }
}

pub fn question(req: &Value, lang: &str) -> Result<Value> {
    let (kind, level, seed, q) = load(req)?;
    let choices: Vec<Value> = q.choices.iter().map(|c| json!({"id": c, "label": label(lang, c)})).collect();
    Ok(json!({
        "kind": kind, "level": level, "seed": seed, "title": text(lang, &["quiz", kind, "title"]),
        "prompt": fill(text(lang, &["quiz", kind, "prompt"]), &q.vars),
        "hint": fill(text(lang, &["quiz", kind, "hint"]), &q.vars), "choices": choices,
    }))
}

/// Accepts any sensible spelling: `26` or `/26`, bits with dots or spaces, a CIDR with host bits cleared.
fn agrees(kind: &str, given: &str, want: &str) -> bool {
    let g = given.trim().to_lowercase();
    if g.is_empty() {
        return false;
    }
    match kind {
        "to_binary" => {
            let b: String = g.trim_start_matches("0b").chars().filter(|c| !" ._".contains(*c)).collect();
            b.bytes().all(|c| c == b'0' || c == b'1') && b.trim_start_matches('0') == want.trim_start_matches('0')
        }
        "mask_to_prefix" | "prefix_for_hosts" => !g.contains('.') && g.trim_start_matches('/') == &want[1..],
        "prefix_to_mask" | "network" | "broadcast" | "last_host" => parse_addr(&g).is_ok_and(|a| dotted(a) == want),
        "summarize" => g.contains('/') && parse_net(&g, 32).is_ok_and(|n| n.addr == n.network() && n.cidr() == want),
        "host_count" | "subnet_count" => g.replace(['.', ',', ' '], "") == want,
        _ => g == want,
    }
}

pub fn check(req: &Value, lang: &str) -> Result<Value> {
    let (kind, _, _, q) = load(req)?;
    let correct = agrees(kind, get(req, "answer"), &q.answer);
    let mut steps: Vec<String> = texts(lang)["quiz"][kind]["steps"].as_array().into_iter().flatten()
        .filter_map(Value::as_str).map(|s| fill(s, &q.vars)).collect();
    if kind == "scope" {
        let which = if q.answer == "public" { "scope_public" } else { "scope_block" };
        steps.push(fill(text(lang, &["quiz", "scope", which]), &q.vars));
    }
    if kind == "same_network" {
        steps.push(fill(text(lang, &["quiz", kind, &q.answer]), &q.vars));
    }
    let shown = if q.choices.is_empty() { q.answer.clone() } else { label(lang, &q.answer) };
    Ok(json!({"correct": correct, "answer": q.answer, "answer_label": shown, "steps": steps,
              "board": q.board.map(|b| format!("{}/{}", dotted(b.addr), b.prefix))}))
}
