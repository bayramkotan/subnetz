//! The command line, shared word for word by the pip, npm and cargo packages.
use crate::content::{self, fill, plain, text};
use crate::ops::{dispatch, get};
use serde_json::{json, Value};

/// Run a command; returns the exit code and everything to print.
pub fn run(args: &[String], lang: &str) -> (i32, String) {
    let mut lang = lang.to_string();
    let mut as_json = false;
    let mut opts: Vec<(String, String)> = vec![];
    let mut pos: Vec<String> = vec![];
    let mut it = args.iter();
    while let Some(a) = it.next() {
        match a.as_str() {
            "-v" | "-V" | "--version" => return (0, format!("subnetz {}", crate::VERSION)),
            "-h" | "--help" => pos.insert(0, "help".into()),
            "--json" => as_json = true,
            "--lang" => lang = it.next().cloned().unwrap_or_default(),
            "--to" | "--kind" | "--level" | "--seed" | "--answer" => {
                opts.push((a[2..].into(), it.next().cloned().unwrap_or_default()))
            }
            _ if a.starts_with("--") => return (2, format!("subnetz: {a}?\n\n{}", text(&lang, &["cli", "help"]))),
            _ => pos.push(a.clone()),
        }
    }
    if !content::LANGS.contains(&lang.as_str()) {
        lang = "en".into();
    }
    let lang = lang.as_str();
    let opt = |k: &str| opts.iter().find(|o| o.0 == k).map(|o| o.1.as_str());
    let num = |k: &str| opt(k).and_then(|v| v.trim_start_matches('/').parse::<u64>().ok());
    let t = |k: &str| text(lang, &["cli", k]);
    let usage = || (2, t("help").to_string());
    let Some(cmd) = pos.first().cloned() else { return (0, t("help").into()) };
    let rest = &pos[1..];

    let request = match (cmd.as_str(), rest) {
        ("help", _) => return (0, t("help").into()),
        ("show", [n, ..]) => {
            // "show 10.0.0.1 255.255.255.0" works as well
            json!({"op": "inspect", "net": if rest.len() > 1 { rest.join(" ") } else { n.clone() }})
        }
        ("split", [n]) => json!({"op": "split", "net": n, "to": num("to")}),
        ("vlsm", [n, needs @ ..]) if !needs.is_empty() => {
            let needs: Vec<Value> = needs.iter().map(|s| {
                let (name, h) = s.rsplit_once('=').unwrap_or(("", s));
                json!({"name": name, "hosts": h.parse::<u64>().unwrap_or(0)})
            }).collect();
            json!({"op": "vlsm", "net": n, "needs": needs})
        }
        ("sum", nets) if !nets.is_empty() => json!({"op": "summarize", "nets": nets}),
        ("same", [a, b]) => json!({"op": "same", "a": a, "b": b}),
        ("route", [a, routes @ ..]) if !routes.is_empty() => {
            json!({"op": "route", "addr": a, "routes": routes.iter().map(|r| json!({"net": r})).collect::<Vec<_>>()})
        }
        ("quiz", []) => {
            let seed = num("seed").unwrap_or_else(clock);
            json!({"op": if opt("answer").is_some() { "check" } else { "quiz" }, "kind": opt("kind").unwrap_or("mixed"),
                   "level": num("level").unwrap_or(1), "seed": seed, "answer": opt("answer")})
        }
        ("eui64", [mac]) => json!({"op": "eui64", "mac": mac}),
        ("eui64", [mac, net]) => json!({"op": "eui64", "mac": mac, "net": net}),
        ("learn", _) => return learn(rest, lang),
        ("explain", [id]) => return explain(id, lang),
        // a bare address is the most common wish: subnetz 10.0.0.1/8
        (a, []) if a.contains(':') || a.starts_with(|c: char| c.is_ascii_digit()) => json!({"op": "inspect", "net": a}),
        _ => return usage(),
    };
    let mut request = request;
    request["lang"] = json!(lang);
    let v = dispatch(&request);
    if let Some(m) = v["error"]["message"].as_str() {
        return (1, if as_json { v.to_string() } else { m.to_string() });
    }
    if as_json {
        return (0, format!("{v:#}"));
    }
    let list = |v: &Value| v.as_array().into_iter().flatten().map(row).collect::<Vec<_>>().join("\n");
    let out = match request["op"].as_str().unwrap() {
        "inspect" if v["family"] == 6 => {
            let mut s = vec![];
            for k in ["address", "full", "prefix", "network", "first", "last", "role_name", "scope_name", "nets64",
                      "solicited", "mac", "inner_v4", "ptr"] {
                let x = match &v[k] {
                    Value::Null => continue,
                    Value::String(x) if k == "scope_name" && !get(&v, "scope_block").is_empty() =>
                        format!("{x} ({}, {})", get(&v, "scope_block"), get(&v, "scope_rfc")),
                    Value::String(x) => x.clone(),
                    x => x.to_string(),
                };
                let name = match k { "role_name" => "role", "scope_name" => "scope", "first" => "first_address",
                                     "last" => "last_address", k => k };
                s.push(format!("{:<22}{x}", t(name)));
            }
            s.push(format!("{:<22}2^{} = {}", t("size"), v["bits"], get(&v, "size")));
            s.join("\n")
        }
        "eui64" => {
            let f = |k: &str| fill(t(k), &[("mac", get(&v, "mac").into()), ("split", get(&v, "split").into()),
                ("first", get(&v, "first").into()), ("fb", get(&v, "first_bits").into()), ("flip", get(&v, "flipped").into()),
                ("lb", get(&v, "flipped_bits").into()), ("id", get(&v, "id").into())]);
            format!("{}\n{}\n{}\n{}", f("eui_1"), f("eui_2"), f("eui_3"), get(&v, "cidr"))
        }
        "inspect" => {
            let mut s = vec![];
            for k in ["address", "mask", "network"] {
                let bits = v[if k == "address" { "binary".into() } else { format!("{k}_binary") }].as_str().unwrap();
                s.push(format!("{:<22}{:<18}{bits}", t(k), get(&v, k)));
            }
            for k in ["prefix", "wildcard", "first", "last", "broadcast", "size", "usable"] {
                let x = &v[k];
                s.push(format!("{:<22}{}", t(k), x.as_str().map_or_else(|| x.to_string(), String::from)));
            }
            s.push(format!("{:<22}{}", t("role"), get(&v, "role_name")));
            let rfc = if get(&v, "scope_rfc").is_empty() { String::new() }
                else { format!(" ({}, {})", get(&v, "scope_block"), get(&v, "scope_rfc")) };
            s.push(format!("{:<22}{}{rfc}", t("scope"), get(&v, "scope_name")));
            s.push(format!("{:<22}{}", t("ptr"), get(&v, "ptr")));
            s.join("\n")
        }
        "split" => {
            let shown = v["subnets"].as_array().map_or(0, Vec::len);
            let count = v["count"].as_str().map_or_else(|| v["count"].to_string(), String::from);
            let tail = if count != shown.to_string() { "\n…" } else { "" };
            format!("{} = {count} × /{}\n{}{tail}", get(&v, "parent"), v["subnets"][0]["prefix"], list(&v["subnets"]))
        }
        "vlsm" => {
            let rows: Vec<String> = v["allocations"].as_array().unwrap().iter()
                .map(|a| format!("{}  {} ({})", row(a), get(a, "name"), a["hosts"])).collect();
            let free: Vec<&str> = v["free"].as_array().unwrap().iter().map(|f| get(f, "cidr")).collect();
            format!("{}\n{}: {}", rows.join("\n"), t("free"), if free.is_empty() { "-".into() } else { free.join(", ") })
        }
        "summarize" => format!("{}:\n{}\n{}: {}{}", t("exact"), list(&v["exact"]), t("supernet"), get(&v["supernet"], "cidr"),
                               v["extra"].as_u64().map_or(String::new(), |x| format!("  (+{x})"))),
        "same" => format!("{}\n{}  |  {}", t(if v["same"] == true { "same" } else { "different" }),
                          get(&v, "network_a"), get(&v, "network_b")),
        "route" => {
            let mut s: Vec<String> = v["routes"].as_array().unwrap().iter().enumerate().map(|(i, r)| {
                let mark = if v["best"] == i { "=>" } else if r["matches"] == true { " +" } else { " -" };
                format!("{mark} {}", get(r, "net"))
            }).collect();
            if v["best"].is_null() { s.push(t("no_route").into()); }
            s.join("\n")
        }
        "quiz" => {
            let c: Vec<String> = v["choices"].as_array().unwrap().iter()
                .map(|c| format!("  {:<14}{}", get(c, "id"), get(c, "label"))).collect();
            format!("{}\n{}\n\n{} subnetz quiz --kind {} --level {} --seed {} --answer …", plain(get(&v, "prompt")),
                    c.join("\n"), t("answer_with"), get(&v, "kind"), v["level"], v["seed"])
        }
        _ => {
            let steps: Vec<String> = v["steps"].as_array().unwrap().iter()
                .map(|s| format!("- {}", plain(s.as_str().unwrap()))).collect();
            format!("{} {}\n{}", t(if v["correct"] == true { "right" } else { "wrong" }), get(&v, "answer_label"), steps.join("\n"))
        }
    };
    (0, out)
}

fn row(n: &Value) -> String {
    if n["usable"].is_null() {
        return format!("{:<30}{} - {}", get(n, "cidr"), get(n, "first"), get(n, "last"));
    }
    format!("{:<20}{:<16} - {:<16}{:>10}", get(n, "cidr"), get(n, "first"), get(n, "last"), n["usable"])
}

fn learn(args: &[String], lang: &str) -> (i32, String) {
    let all = content::lessons(lang);
    let all = all.as_array().unwrap();
    let find = args.first().and_then(|a| match a.parse::<usize>() {
        Ok(i) => all.get(i.wrapping_sub(1)),
        Err(_) => all.iter().find(|l| get(l, "id") == a),
    });
    if let Some(l) = find {
        let steps: Vec<String> = l["steps"].as_array().unwrap().iter()
            .map(|s| format!("{}\n{}\n\n{}", get(s, "title"), plain(get(s, "simple")), plain(get(s, "deep")))).collect();
        return (0, format!("{}\n\n{}", get(l, "title"), steps.join("\n\n\n")));
    }
    let rows: Vec<String> = all.iter().enumerate()
        .map(|(i, l)| format!("{:>2}  {:<16}{}", i + 1, get(l, "id"), get(l, "title"))).collect();
    (if args.is_empty() { 0 } else { 1 }, rows.join("\n"))
}

fn explain(id: &str, lang: &str) -> (i32, String) {
    let all = &content::texts(lang)["concepts"];
    match all.get(id) {
        Some(c) => (0, format!("{}\n{}\n\n{}\n{}", get(c, "title"), plain(get(c, "simple")), plain(get(c, "deep")), get(c, "rfc")).trim_end().into()),
        None => (1, all.as_object().unwrap().iter().map(|(k, c)| format!("{k:<20}{}", get(c, "title"))).collect::<Vec<_>>().join("\n")),
    }
}

#[cfg(not(target_arch = "wasm32"))]
fn clock() -> u64 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(1, |d| d.as_millis() as u64 % 1_000_000)
}

// WebAssembly has no clock of its own: the JavaScript side passes --seed
#[cfg(target_arch = "wasm32")]
fn clock() -> u64 {
    1
}
