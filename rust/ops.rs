use crate::content::{self, fill, text};
use crate::ip4::*;
use serde_json::{json, Value};

/// Answer a JSON request. Errors come back as `{"error": {"code", "message"}}`.
pub fn call(request: &str) -> String {
    match serde_json::from_str::<Value>(request) {
        Ok(v) => dispatch(&v),
        Err(e) => json!({"error": {"code": "bad_request", "message": e.to_string()}}),
    }
    .to_string()
}

pub fn dispatch(req: &Value) -> Value {
    let lang = req["lang"].as_str().unwrap_or("en");
    let result = match req["op"].as_str().unwrap_or("") {
        "inspect" => inspect(req, lang),
        "split" => split(req),
        "vlsm" => plan(req),
        "summarize" => summarize(req),
        "same" => same(req),
        "route" => route(req),
        "quiz" => crate::quiz::question(req, lang),
        "check" => crate::quiz::check(req, lang),
        "lessons" => Ok(content::lessons(lang)),
        "concepts" => Ok(content::texts(lang)["concepts"].clone()),
        "version" => Ok(json!({"version": crate::VERSION})),
        "cli" => {
            let args: Vec<String> = req["args"].as_array().into_iter().flatten()
                .filter_map(|a| a.as_str().map(String::from)).collect();
            let (code, out) = crate::cli::run(&args, lang);
            Ok(json!({"code": code, "text": out}))
        }
        other => err("unknown_op", other),
    };
    result.unwrap_or_else(|e| error_value(&e, lang))
}

pub fn message(e: &Error, lang: &str) -> String {
    fill(text(lang, &["errors", e.code]), &[("x", e.arg.clone())])
}

fn error_value(e: &Error, lang: &str) -> Value {
    json!({"error": {"code": e.code, "arg": e.arg, "message": message(e, lang)}})
}

pub fn get<'a>(req: &'a Value, key: &str) -> &'a str {
    req[key].as_str().unwrap_or("")
}

fn default_prefix(req: &Value) -> u8 {
    req["prefix"].as_u64().filter(|&p| p <= 32).unwrap_or(24) as u8
}

pub fn role(n: Net) -> &'static str {
    match n.prefix {
        32 => "single",
        31 => "p2p",
        _ if n.addr == n.network() => "network",
        _ if n.addr == n.broadcast() => "broadcast",
        _ => "host",
    }
}

pub fn describe(n: Net) -> Value {
    json!({
        "cidr": n.cidr(), "prefix": n.prefix, "network": dotted(n.network()),
        "broadcast": dotted(n.broadcast()), "first": dotted(n.first()), "last": dotted(n.last()),
        "size": size(n.prefix), "usable": usable(n.prefix), "mask": dotted(mask(n.prefix)),
        "start": n.network(), "end": n.broadcast(),
    })
}

fn inspect(req: &Value, lang: &str) -> Result<Value> {
    let n = parse_net(get(req, "net"), default_prefix(req))?;
    let (kind, block, rfc) = scope(n.addr);
    let [a, b, c, d] = n.addr.to_be_bytes();
    let m = mask(n.prefix);
    let mut v = describe(n);
    // the octet in which the network/host border falls, and the block size there
    let octet = if n.prefix == 0 { 0 } else { (n.prefix as usize - 1) / 8 };
    let extra = json!({
        "address": dotted(n.addr), "value": n.addr, "binary": binary(n.addr), "hex": format!("0x{:08X}", n.addr),
        "mask_value": m, "mask_binary": binary(m), "wildcard": dotted(!m), "network_binary": binary(n.network()),
        "class": class(n.addr).to_string(), "scope": kind, "scope_block": block, "scope_rfc": rfc,
        "scope_name": text(lang, &["scopes", kind]), "role": role(n), "role_name": text(lang, &["roles", role(n)]),
        "position": n.addr - n.network(), "ptr": format!("{d}.{c}.{b}.{a}.in-addr.arpa"),
        "octet": octet + 1, "step": 256 - m.to_be_bytes()[octet] as u32,
    });
    for (k, x) in extra.as_object().unwrap() {
        v[k] = x.clone();
    }
    Ok(v)
}

fn split(req: &Value) -> Result<Value> {
    let n = parse_net(get(req, "net"), default_prefix(req))?;
    let to = req["to"].as_u64().unwrap_or(n.prefix as u64 + 1);
    if to > 32 || to < n.prefix as u64 {
        return err("split_range", format!("/{to}"));
    }
    let to = to as u8;
    let count = 1u64 << (to - n.prefix);
    let from = req["offset"].as_u64().unwrap_or(0);
    let limit = req["limit"].as_u64().unwrap_or(256).min(4096);
    let rows: Vec<Value> = (from..count.min(from.saturating_add(limit)))
        .map(|i| describe(Net::new((n.network() as u64 + i * size(to)) as u32, to)))
        .collect();
    Ok(json!({"parent": n.cidr(), "borrowed": to - n.prefix, "count": count, "subnets": rows}))
}

fn plan(req: &Value) -> Result<Value> {
    let n = parse_net(get(req, "net"), default_prefix(req))?;
    let needs: Vec<(String, u64)> = req["needs"].as_array().into_iter().flatten()
        .map(|x| (get(x, "name").to_string(), x["hosts"].as_u64().unwrap_or(0))).collect();
    if needs.is_empty() || needs.iter().any(|x| x.1 == 0) {
        return err("needs_empty", "");
    }
    let hosts: Vec<u64> = needs.iter().map(|x| x.1).collect();
    let (allocs, free) = match vlsm(n, &hosts) {
        Ok(x) => x,
        Err(i) => {
            let label = if needs[i].0.is_empty() { needs[i].1.to_string() } else { needs[i].0.clone() };
            return err("vlsm_full", label);
        }
    };
    let rows: Vec<Value> = allocs.iter().map(|a| {
        let mut v = describe(a.net);
        v["name"] = json!(needs[a.need].0);
        v["hosts"] = json!(needs[a.need].1);
        v["spare"] = json!(usable(a.net.prefix) - needs[a.need].1);
        v["need"] = json!(a.need);
        v
    }).collect();
    Ok(json!({"parent": describe(n), "allocations": rows, "free": free.into_iter().map(describe).collect::<Vec<_>>()}))
}

fn net_list(v: &Value) -> Result<Vec<Net>> {
    let nets = v.as_array().into_iter().flatten()
        .map(|x| parse_net(x.as_str().unwrap_or(""), 32)).collect::<Result<Vec<_>>>()?;
    if nets.is_empty() { err("empty", "") } else { Ok(nets) }
}

fn summarize(req: &Value) -> Result<Value> {
    let nets = net_list(&req["nets"])?;
    let exact = aggregate(&nets);
    let one = supernet(&nets);
    let held: u64 = exact.iter().map(|n| size(n.prefix)).sum();
    Ok(json!({"exact": exact.into_iter().map(describe).collect::<Vec<_>>(), "supernet": describe(one),
              "extra": size(one.prefix) - held}))
}

fn same(req: &Value) -> Result<Value> {
    let a = parse_net(get(req, "a"), default_prefix(req))?;
    let b = Net::new(parse_net(get(req, "b"), a.prefix)?.addr, a.prefix);
    Ok(json!({"same": a.network() == b.network(), "prefix": a.prefix, "network_a": a.cidr(), "network_b": b.cidr(),
              "common_bits": (a.addr ^ b.addr).leading_zeros()}))
}

/// Longest-prefix match over `[{net, via}]`.
fn route(req: &Value) -> Result<Value> {
    let addr = parse_addr(get(req, "addr"))?;
    let mut rows = vec![];
    let mut best: Option<(usize, u8)> = None;
    for (i, r) in req["routes"].as_array().into_iter().flatten().enumerate() {
        let n = parse_net(get(r, "net"), 32)?;
        let hit = n.contains(addr);
        if hit && best.is_none_or(|b| n.prefix > b.1) {
            best = Some((i, n.prefix));
        }
        rows.push(json!({"net": n.cidr(), "via": r["via"], "matches": hit}));
    }
    Ok(json!({"routes": rows, "best": best.map(|b| b.0)}))
}
