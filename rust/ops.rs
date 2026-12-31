use crate::content::{self, fill, text};
use crate::ip4::*;
use crate::ip6::{self, Net6};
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
        "eui64" => eui64(req),
        "quiz" => crate::quiz::question(req, lang),
        "check" => crate::quiz::check(req, lang),
        "lessons" => Ok(content::lessons(lang)),
        "concepts" => Ok(content::section(lang, "concepts").clone()),
        "journey" => crate::journey::journey(get(req, "name"), lang),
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

fn is6(text: &str) -> bool {
    text.contains(':')
}

fn inspect(req: &Value, lang: &str) -> Result<Value> {
    if is6(get(req, "net")) {
        return inspect6(req, lang);
    }
    let n = parse_net(get(req, "net"), default_prefix(req))?;
    let (kind, block, rfc) = scope(n.addr);
    let [a, b, c, d] = n.addr.to_be_bytes();
    let m = mask(n.prefix);
    let mut v = describe(n);
    // the octet in which the network/host border falls, and the block size there
    let octet = if n.prefix == 0 { 0 } else { (n.prefix as usize - 1) / 8 };
    let extra = json!({
        "family": 4, "address": dotted(n.addr), "value": n.addr, "binary": binary(n.addr), "hex": format!("0x{:08X}", n.addr),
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
    if is6(get(req, "net")) {
        return split6(req);
    }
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
    if is6(get(req, "net")) {
        return err("vlsm6", "");
    }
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
    if req["nets"].as_array().into_iter().flatten().any(|n| is6(n.as_str().unwrap_or(""))) {
        return summarize6(req);
    }
    let nets = net_list(&req["nets"])?;
    let exact = aggregate(&nets);
    let one = supernet(&nets);
    let held: u64 = exact.iter().map(|n| size(n.prefix)).sum();
    Ok(json!({"exact": exact.into_iter().map(describe).collect::<Vec<_>>(), "supernet": describe(one),
              "extra": size(one.prefix) - held}))
}

fn same(req: &Value) -> Result<Value> {
    if is6(get(req, "a")) {
        let a = ip6::parse_net(get(req, "a"), 64)?;
        let b = Net6::new(ip6::parse_net(need6(get(req, "b"))?, a.prefix)?.addr, a.prefix);
        return Ok(json!({"same": a.network() == b.network(), "prefix": a.prefix, "network_a": a.cidr(),
                         "network_b": b.cidr(), "common_bits": (a.addr ^ b.addr).leading_zeros()}));
    }
    let a = parse_net(get(req, "a"), default_prefix(req))?;
    let b = Net::new(parse_net(get(req, "b"), a.prefix)?.addr, a.prefix);
    Ok(json!({"same": a.network() == b.network(), "prefix": a.prefix, "network_a": a.cidr(), "network_b": b.cidr(),
              "common_bits": (a.addr ^ b.addr).leading_zeros()}))
}

/// Longest-prefix match over `[{net, via}]`.
fn route(req: &Value) -> Result<Value> {
    let six = is6(get(req, "addr"));
    let (addr, addr6) = if six { (0, ip6::parse(get(req, "addr"))?) } else { (parse_addr(get(req, "addr"))?, 0) };
    let mut rows = vec![];
    let mut best: Option<(usize, u8)> = None;
    for (i, r) in req["routes"].as_array().into_iter().flatten().enumerate() {
        let (hit, prefix, cidr, common) = if six {
            let n = ip6::parse_net(need6(get(r, "net"))?, 128)?;
            (n.contains(addr6), n.prefix, n.cidr(), (n.addr ^ addr6).leading_zeros())
        } else {
            let n = parse_net(get(r, "net"), 32)?;
            (n.contains(addr), n.prefix, n.cidr(), (n.addr ^ addr).leading_zeros())
        };
        if hit && best.is_none_or(|b| prefix > b.1) {
            best = Some((i, prefix));
        }
        // how many bits from the left are the same, no matter how long the prefix is
        rows.push(json!({"net": cidr, "prefix": prefix, "common": common, "via": r["via"], "matches": hit}));
    }
    Ok(json!({"family": if six { 6 } else { 4 }, "routes": rows, "best": best.map(|b| b.0)}))
}

// -------------------------------------------------------------------- IPv6

fn need6(text: &str) -> Result<&str> {
    if is6(text) { Ok(text) } else { err("mixed_family", text) }
}

/// Numbers beyond 2^53 travel as text: `start` and `value` are 32 hexadecimal digits, `size` is decimal.
fn describe6(n: Net6) -> Value {
    json!({
        "cidr": n.cidr(), "prefix": n.prefix, "network": ip6::short(n.network()), "first": ip6::short(n.network()),
        "last": ip6::short(n.last()), "size": ip6::power(128 - n.prefix), "bits": 128 - n.prefix,
        "start": format!("{:032x}", n.network()), "end": format!("{:032x}", n.last()),
    })
}

fn inspect6(req: &Value, lang: &str) -> Result<Value> {
    let n = ip6::parse_net(get(req, "net"), req["prefix"].as_u64().filter(|&p| p <= 128).unwrap_or(64) as u8)?;
    let (kind, block, rfc) = ip6::scope(n.addr);
    let host = n.addr & !ip6::mask(n.prefix);
    let role = match n.prefix {
        128 => "single",
        127 => "p2p",
        _ if kind == "multicast6" => "group",
        _ if host == 0 => "router-anycast",
        _ => "interface",
    };
    let unicast = !matches!(kind, "multicast6" | "unspecified" | "loopback6");
    let mut v = describe6(n);
    let nibbles: Vec<String> = format!("{:032x}", n.addr).chars().rev().map(String::from).collect();
    let digits = n.prefix / 4;
    let extra = json!({
        "family": 6, "address": ip6::short(n.addr), "full": ip6::full(n.addr), "value": format!("{:032x}", n.addr),
        "hidden": ip6::hidden(n.addr), "scope": kind, "scope_block": block, "scope_rfc": rfc,
        "scope_name": text(lang, &["scopes", kind]), "role": role, "role_name": text(lang, &["roles", role]),
        // where the address sits in its block, 0 to 1
        "place": if n.prefix == 128 { 0.0 } else { host as f64 / 2f64.powi(128 - n.prefix as i32) },
        "ptr": format!("{}.ip6.arpa", nibbles.join(".")), "digits": digits, "rest": n.prefix % 4,
        "nets64": if n.prefix <= 64 { json!(ip6::power(64 - n.prefix)) } else { Value::Null },
        "solicited": if unicast { json!(ip6::short(ip6::solicited(n.addr))) } else { Value::Null },
        "mac": if unicast { json!(ip6::mac_of(n.addr).map(ip6::mac_text)) } else { Value::Null },
        "inner_v4": ip6::inner_v4(n.addr),
        "group_scope": if kind == "multicast6" { json!((n.addr >> 112 & 15) as u8) } else { Value::Null },
    });
    for (k, x) in extra.as_object().unwrap() {
        v[k] = x.clone();
    }
    Ok(v)
}

fn split6(req: &Value) -> Result<Value> {
    let n = ip6::parse_net(get(req, "net"), 64)?;
    let to = req["to"].as_u64().unwrap_or(n.prefix as u64 + 1);
    if to > 128 || to < n.prefix as u64 {
        return err("split_range", format!("/{to}"));
    }
    let to = to as u8;
    let borrowed = to - n.prefix;
    let from = req["offset"].as_u64().unwrap_or(0) as u128;
    let limit = req["limit"].as_u64().unwrap_or(256).min(4096) as u128;
    let count = if borrowed == 128 { u128::MAX } else { 1u128 << borrowed };
    let rows: Vec<Value> = (from..count.min(from + limit))
        .map(|i| describe6(Net6::new(if to == 0 { 0 } else { n.network() + (i << (128 - to)) }, to)))
        .collect();
    Ok(json!({"parent": n.cidr(), "borrowed": borrowed, "count": ip6::power(borrowed), "subnets": rows}))
}

fn summarize6(req: &Value) -> Result<Value> {
    let nets = req["nets"].as_array().into_iter().flatten()
        .map(|x| ip6::parse_net(need6(x.as_str().unwrap_or(""))?, 128)).collect::<Result<Vec<_>>>()?;
    let exact = ip6::aggregate(&nets);
    let one = ip6::supernet(&nets);
    Ok(json!({"exact": exact.iter().map(|n| describe6(*n)).collect::<Vec<_>>(), "supernet": describe6(one),
              "extra": if exact.len() == 1 { json!(0) } else { Value::Null }}))
}

/// Modified EUI-64, one step at a time.
fn eui64(req: &Value) -> Result<Value> {
    let mac = ip6::parse_mac(get(req, "mac"))?;
    let net = match get(req, "net") { "" => "fe80::/64", n => n };
    let n = ip6::parse_net(net, 64)?;
    if n.prefix != 64 {
        return err("eui64_prefix", format!("/{}", n.prefix));
    }
    let id = ip6::eui64(mac);
    let m = ip6::mac_text(mac);
    let addr = n.network() | id as u128;
    Ok(json!({"mac": m, "split": format!("{}:ff:fe:{}", &m[..8], &m[9..]), "first": format!("{:02x}", mac[0]),
              "first_bits": format!("{:08b}", mac[0]), "flipped": format!("{:02x}", mac[0] ^ 2),
              "flipped_bits": format!("{:08b}", mac[0] ^ 2), "id": ip6::full(id as u128)[20..].to_string(),
              "address": ip6::short(addr), "cidr": format!("{}/64", ip6::short(addr))}))
}
