use serde_json::{json, Value};
use subnetz::ip4::*;
use subnetz::{content, dispatch};

fn ask(v: Value) -> Value {
    dispatch(&v)
}

#[test]
fn every_prefix_is_consistent() {
    for p in 0..=32u8 {
        for a in [0u32, 0xC0A8_0A4D, 0xAC10_2505, u32::MAX] {
            let n = Net::new(a, p);
            assert_eq!(n.broadcast() as u64 - n.network() as u64 + 1, size(p));
            assert!(n.contains(n.first()) && n.contains(n.last()));
            assert_eq!(n.last() as u64 - n.first() as u64 + 1, usable(p), "/{p}");
            assert_eq!(parse_prefix(&dotted(mask(p))).unwrap(), p);
        }
    }
}

#[test]
fn known_answers() {
    let v = ask(json!({"op": "inspect", "net": "172.16.37.5 255.255.240.0"}));
    assert_eq!(v["network"], "172.16.32.0");
    assert_eq!(v["broadcast"], "172.16.47.255");
    assert_eq!((v["octet"].as_u64(), v["step"].as_u64()), (Some(3), Some(16)));
    assert_eq!(v["scope_block"], "172.16.0.0/12");
    for (a, kind) in [("172.32.0.1", "public"), ("172.31.255.255", "private"), ("100.127.0.1", "cgnat"),
                      ("100.128.0.1", "public"), ("255.255.255.255", "limited-broadcast"), ("250.1.1.1", "reserved")] {
        assert_eq!(scope(parse_addr(a).unwrap()).0, kind, "{a}");
    }
}

#[test]
fn bad_input_is_explained() {
    for (net, code) in [("", "empty"), ("1.2.3", "octet_count"), ("1.2.3.256", "octet_range"), ("1.2.3.x", "octet_chars"),
                        ("1.2.3.04", "leading_zero"), ("1.2.3.4/33", "prefix_range"), ("1.2.3.4/+8", "prefix_range"),
                        ("1.2.3.4/255.0.255.0", "mask_gap"), ("fe80::1%eth0", "v6_zone"), ("1::2::3", "v6_double"),
                        ("1:2:3", "v6_count"), (":1:2:3:4:5:6:7", "v6_colon"), ("12345::", "v6_long"), ("1::g", "v6_digit"),
                        ("1:2:3:4:5:6:7::8", "v6_many"), ("::1/129", "prefix6_range"), (":::", "v6_double"), ("1.2.3.99999999999", "octet_range")] {
        for lang in content::LANGS {
            let v = ask(json!({"op": "inspect", "net": net, "lang": lang}));
            assert_eq!(v["error"]["code"], code, "{net}");
            assert!(!v["error"]["message"].as_str().unwrap().is_empty());
        }
    }
}

#[test]
fn vlsm_fills_without_overlap() {
    let v = ask(json!({"op": "vlsm", "net": "192.168.10.0/24",
        "needs": [{"name": "link", "hosts": 2}, {"name": "office", "hosts": 100}, {"name": "lab", "hosts": 50}]}));
    let got: Vec<&str> = v["allocations"].as_array().unwrap().iter().map(|a| a["cidr"].as_str().unwrap()).collect();
    assert_eq!(got, ["192.168.10.0/25", "192.168.10.128/26", "192.168.10.192/30"]);
    let free: Vec<&str> = v["free"].as_array().unwrap().iter().map(|a| a["cidr"].as_str().unwrap()).collect();
    assert_eq!(free, ["192.168.10.196/30", "192.168.10.200/29", "192.168.10.208/28", "192.168.10.224/27"]);
    let v = ask(json!({"op": "vlsm", "net": "10.0.0.0/25", "needs": [{"name": "a", "hosts": 100}, {"name": "b", "hosts": 1}]}));
    assert_eq!(v["error"]["arg"], "b");
}

#[test]
fn aggregation_is_exact() {
    let v = ask(json!({"op": "summarize", "nets": ["10.1.6.0/24", "10.1.7.0/24", "10.1.8.0/24", "10.1.9.0/24"]}));
    assert_eq!(v["exact"][0]["cidr"], "10.1.6.0/23");
    assert_eq!(v["exact"][1]["cidr"], "10.1.8.0/23");
    assert_eq!(v["supernet"]["cidr"], "10.1.0.0/20");
    assert_eq!(v["extra"], 12 * 256);
    assert_eq!(cover(0, u32::MAX), [Net::new(0, 0)]);
    assert_eq!(cover(u32::MAX, u32::MAX), [Net::new(u32::MAX, 32)]);
    let v = ask(json!({"op": "split", "net": "0.0.0.0/0", "to": 32, "offset": 4294967295u64}));
    assert_eq!(v["subnets"][0]["cidr"], "255.255.255.255/32");
}

#[test]
fn longest_prefix_wins() {
    let v = ask(json!({"op": "route", "addr": "10.1.5.20",
        "routes": [{"net": "0.0.0.0/0"}, {"net": "10.1.5.0/24"}, {"net": "10.1.0.0/16"}, {"net": "10.2.0.0/16"}]}));
    assert_eq!(v["best"], 1);
    assert_eq!(v["routes"][3]["matches"], false);
}

/// Every question must accept its own answer, refuse nonsense and leave no unfilled `{placeholder}`.
#[test]
fn practice_questions_are_sound() {
    let mut yes = [0; 2];
    let mut valid = [0; 2];
    for lang in content::LANGS {
        for kind in ["to_binary", "from_binary", "prefix_to_mask", "mask_to_prefix", "network", "broadcast", "host_count",
                     "last_host", "same_network", "prefix_for_hosts", "subnet_count", "scope", "summarize", "v6_shorten",
                     "v6_expand", "v6_valid", "v6_type", "v6_network", "v6_subnets", "v6_eui64", "v6_solicited"] {
            for level in 1..=3 {
                for seed in 0..60 {
                    let base = json!({"op": "quiz", "kind": kind, "level": level, "seed": seed, "lang": lang});
                    let q = ask(base.clone());
                    let mut c = base.clone();
                    c["op"] = json!("check");
                    c["answer"] = json!("banana");
                    let r = ask(c.clone());
                    assert_eq!(r["correct"], false);
                    c["answer"] = r["answer"].clone();
                    assert_eq!(ask(c.clone())["correct"], true, "{c}");
                    let all = format!("{q}{r}");
                    for bad in ["{addr}", "{p}", "{b}", "{net", "{a}", "{hosts}", "{list}", "{n}", "{x}", "{d}", "{digit}", "{ans}", "{bare}"] {
                        assert!(!all.contains(bad), "{all}");
                    }
                    assert!(!r["steps"].as_array().unwrap().is_empty());
                    if kind == "v6_valid" {
                        valid[(r["answer"] == "valid") as usize] += 1;
                    }
                    if kind == "same_network" {
                        yes[(r["answer"] == "yes") as usize] += 1;
                    }
                }
            }
        }
    }
    assert!(valid[0] > 1000 && valid[1] > 1000, "{valid:?}");
    assert!(yes[0] > 1000 && yes[1] > 1000, "{yes:?}");
}

fn shape(v: &Value, path: String, out: &mut Vec<String>) {
    match v {
        Value::Object(o) => o.iter().for_each(|(k, x)| shape(x, format!("{path}/{k}"), out)),
        Value::Array(a) => a.iter().enumerate().for_each(|(i, x)| shape(x, format!("{path}/{i}"), out)),
        _ => out.push(path),
    }
}

#[test]
fn languages_have_the_same_content() {
    // the other languages have no lessons and concepts yet, and take the terminal help from English
    let texts = |v: &Value| {
        let mut out = vec![];
        for part in ["errors", "scopes", "roles", "choices", "quiz"] {
            shape(&v[part], part.into(), &mut out);
        }
        out.sort();
        out
    };
    for lang in content::LANGS {
        assert_eq!(texts(content::texts("en")), texts(content::texts(lang)), "{lang}");
    }
    let (mut en, mut tr) = (vec![], vec![]);
    shape(content::texts("en"), String::new(), &mut en);
    shape(content::texts("tr"), String::new(), &mut tr);
    en.sort();
    tr.sort();
    assert_eq!(en, tr);
    for lang in content::LANGS {
        let concepts = &content::section(lang, "concepts");
        for lesson in content::lessons(lang).as_array().unwrap() {
            let words = content::section(lang, "lessons")[lesson["id"].as_str().unwrap()]["steps"].as_array().unwrap().len();
            assert_eq!(words, lesson["steps"].as_array().unwrap().len());
            for step in lesson["steps"].as_array().unwrap() {
                assert_eq!(step["goal"].is_null(), step["goal_text"].is_null(), "{step}");
                if let Some(j) = step["journey"].as_str() {
                    assert!(ask(json!({"op": "journey", "name": j}))["steps"].is_array(), "{j}");
                }
                assert!(ask(json!({"op": "inspect", "net": step["net"]}))["error"].is_null());
                for part in ["simple", "deep"] {
                    for link in step[part].as_str().unwrap().split("[[").skip(1) {
                        let id = link.split('|').next().unwrap();
                        assert!(concepts.get(id).is_some(), "missing concept {id}");
                    }
                }
            }
        }
    }
}

#[test]
fn command_line() {
    let run = |s: &str, lang| subnetz::cli::run(&s.split(' ').map(String::from).collect::<Vec<_>>(), lang);
    assert_eq!(run("-V", "en").1, run("-v", "en").1);
    assert!(run("192.168.10.77/26", "en").1.contains("192.168.10.127"));
    assert!(run("show 10.0.0.1 255.0.0.0", "tr").1.contains("10.255.255.255"));
    assert_eq!(run("show 10.0.0.300", "tr").0, 1);
    assert_eq!(run("nonsense", "en").0, 2);
    assert!(run("split 10.0.0.0/24 --to /26 --json", "en").1.contains("10.0.0.192/26"));
    assert!(run("quiz --seed 7 --lang tr", "en").1.contains("--seed 7"));
    assert_eq!(run("learn", "en").1.lines().count(), 28);
    for (name, code) in [("de_DE.UTF-8", "de"), ("zh-CN", "zh"), ("Turkish_Türkiye.1254", "tr"), ("C.UTF-8", "en"), ("", "en"), ("xx", "en")] {
        assert_eq!(content::pick(name), code);
    }
    for lang in content::LANGS {
        let text = run("192.168.10.77/26", lang).1;
        assert!(text.contains(content::texts(lang)["scopes"]["private"].as_str().unwrap()), "{text}");
        assert!(run("learn", lang).1.len() > 100 && !run("quiz --kind mask_to_prefix --seed 3 --answer 1", lang).1.contains('{'));
    }
    assert!(run("explain mask", "tr").1.contains("RFC 950"));
}

#[test]
fn v6_spelling() {
    use subnetz::ip6::*;
    for (long, want) in [("2001:0DB8:0000:0000:0000:FF00:0042:8329", "2001:db8::ff00:42:8329"), ("2001:db8:0:0:1:0:0:1", "2001:db8::1:0:0:1"),
                         ("2001:db8:0:1:1:1:1:1", "2001:db8:0:1:1:1:1:1"), ("0:0:0:0:0:0:0:0", "::"), ("::FFFF:192.0.2.1", "::ffff:192.0.2.1"),
                         ("1:0:0:0:0:0:0:0", "1::"), ("0:0:0:0:0:0:0:1", "::1"), ("1:2:3:4:5:6:7::", "1:2:3:4:5:6:7:0")] {
        let a = parse(long).unwrap();
        assert_eq!(short(a), want);
        assert_eq!(parse(&short(a)).unwrap(), a);
        assert_eq!(parse(&full(a)).unwrap(), a);
        // hidden digits are exactly those missing from the short spelling
        if !want.contains('.') {
            let shown = want.chars().filter(char::is_ascii_hexdigit).count();
            assert_eq!(32 - hidden(a).len(), shown, "{want}");
        }
    }
}

#[test]
fn v6_facts() {
    let v = ask(json!({"op": "inspect", "net": "fe80::21a:2bff:fe3c:4d5e/64"}));
    assert_eq!(v["mac"], "00:1a:2b:3c:4d:5e");
    assert_eq!(v["solicited"], "ff02::1:ff3c:4d5e");
    assert_eq!(v["scope"], "link-local6");
    let e = ask(json!({"op": "eui64", "mac": "00-1A-2B-3C-4D-5E"}));
    assert_eq!(e["cidr"], "fe80::21a:2bff:fe3c:4d5e/64");
    assert_eq!(ask(json!({"op": "eui64", "mac": "00:1a", "net": ""}))["error"]["code"], "mac");
    assert_eq!(ask(json!({"op": "eui64", "mac": "001a2b3c4d5e", "net": "2001:db8::/48"}))["error"]["code"], "eui64_prefix");
    for (a, kind) in [("2002:cb00:7105::1", "6to4"), ("64:ff9b::c633:6407", "nat64"), ("::", "unspecified"), ("::1", "loopback6"),
                      ("fd00::1", "ula"), ("ff02::1", "multicast6"), ("2a02::1", "gua"), ("2001:db8::1", "documentation6"),
                      ("2001:0:1::", "teredo"), ("4000::", "reserved6"), ("3fff::1", "documentation6"), ("2001:4860::", "gua")] {
        assert_eq!(ask(json!({"op": "inspect", "net": a}))["scope"], kind, "{a}");
    }
    assert_eq!(ask(json!({"op": "inspect", "net": "2002:cb00:7105::1"}))["inner_v4"], "203.0.113.5");
    assert_eq!(ask(json!({"op": "inspect", "net": "64:ff9b::c633:6407"}))["inner_v4"], "198.51.100.7");
    let v = ask(json!({"op": "inspect", "net": "2001:db8::/32"}));
    assert_eq!(v["nets64"], "4294967296");
    assert_eq!(v["last"], "2001:db8:ffff:ffff:ffff:ffff:ffff:ffff");
    assert_eq!(ask(json!({"op": "inspect", "net": "::/0"}))["size"], "340282366920938463463374607431768211456");
    let ptr = ask(json!({"op": "inspect", "net": "2001:db8::1"}))["ptr"].as_str().unwrap().to_string();
    assert!(ptr.starts_with("1.0.0.0.") && ptr.ends_with(".8.b.d.0.1.0.0.2.ip6.arpa"));
}

#[test]
fn v6_blocks() {
    use subnetz::ip6::{cover, Net6};
    let v = ask(json!({"op": "split", "net": "2001:db8:a::/48", "to": 52}));
    assert_eq!((v["count"].as_str(), v["subnets"][15]["cidr"].as_str()), (Some("16"), Some("2001:db8:a:f000::/52")));
    let v = ask(json!({"op": "split", "net": "::/0", "to": 128, "limit": 2, "offset": u64::MAX}));
    assert_eq!(v["subnets"][1]["network"], "0:0:0:1::");
    assert_eq!(cover(0, u128::MAX), [Net6::new(0, 0)]);
    assert_eq!(cover(1, u128::MAX).len(), 128);
    assert_eq!(cover(u128::MAX, u128::MAX), [Net6::new(u128::MAX, 128)]);
    let v = ask(json!({"op": "summarize", "nets": ["2001:db8:0:2::/64", "2001:db8:0:3::/64", "2001:db8:0:4::/64"]}));
    assert_eq!((v["exact"][0]["cidr"].as_str(), v["exact"][1]["cidr"].as_str(), v["supernet"]["cidr"].as_str()),
               (Some("2001:db8:0:2::/63"), Some("2001:db8:0:4::/64"), Some("2001:db8::/61")));
    assert_eq!(ask(json!({"op": "summarize", "nets": ["::/1", "8000::/1"]}))["exact"][0]["cidr"], "::/0");
    let v = ask(json!({"op": "route", "addr": "2001:db8:a:5::20", "routes": [{"net": "::/0"}, {"net": "2001:db8:a:5::/64"}, {"net": "2001:db8:a::/48"}]}));
    assert_eq!(v["best"], 1);
    for q in [json!({"op": "same", "a": "10.0.0.1", "b": "::1"}), json!({"op": "same", "a": "::1", "b": "10.0.0.1"}),
              json!({"op": "summarize", "nets": ["::1", "10.0.0.1"]}), json!({"op": "route", "addr": "::1", "routes": [{"net": "10.0.0.0/8"}]})] {
        assert_eq!(ask(q)["error"]["code"], "mixed_family");
    }
    assert_eq!(ask(json!({"op": "vlsm", "net": "::/48", "needs": [{"hosts": 3}]}))["error"]["code"], "vlsm6");
    let run = |s: &str, lang| subnetz::cli::run(&s.split(' ').map(String::from).collect::<Vec<_>>(), lang);
    assert!(run("::1", "tr").1.contains("Loopback"));
    assert!(run("eui64 00:1a:2b:3c:4d:5e", "en").1.contains("(00000010)"));
}

/// Every header must be one a real router would accept, and only a router may lower TTL or change addresses.
#[test]
fn journeys_are_real() {
    use subnetz::journey::{checksum, fragments, V4, V6};
    let hex = |f: &Value| u128::from_str_radix(f["hex"].as_str().unwrap(), 16).unwrap();
    for lang in ["en", "tr", "de"] {
        let concepts = content::section(lang, "concepts");
        let linked = |t: &str| for link in t.split("[[").skip(1) {
            assert!(concepts.get(link.split('|').next().unwrap()).is_some(), "{link}");
        };
        for name in V4.iter().chain(V6) {
            let v = ask(json!({"op": "journey", "name": name, "lang": lang}));
            let words = content::section(lang, "journeys")["stories"][name]["steps"].as_array().unwrap().len();
            assert_eq!(v["steps"].as_array().unwrap().len(), words, "{name}");
            linked(v["summary"].as_str().unwrap());
            for (_, f) in v["fields"].as_object().unwrap() {
                linked(f["text"].as_str().unwrap());
            }
            for s in v["steps"].as_array().unwrap() {
                linked(s["simple"].as_str().unwrap());
                linked(s["deep"].as_str().unwrap());
                assert_eq!(s["packet"].is_null(), s["paths"].as_array().unwrap().is_empty());
                for n in s["paths"].as_array().unwrap().iter().flat_map(|p| p.as_array().unwrap()) {
                    assert!(v["nodes"].as_array().unwrap().iter().any(|x| &x["id"] == n));
                }
                let p = &s["packet"];
                for part in ["ether", "ip", "arp", "ext"] {
                    for f in p[part].as_array().into_iter().flatten() {
                        assert!(v["fields"].get(f["key"].as_str().unwrap()).is_some(), "{f}");
                        assert!(f["bits"].as_u64().unwrap() == 128 || hex(f) >> f["bits"].as_u64().unwrap() == 0, "{f}");
                    }
                }
                let Some(ip) = p["ip"].as_array().filter(|i| !i.is_empty()) else { continue };
                let bits: u64 = ip.iter().map(|f| f["bits"].as_u64().unwrap()).sum();
                let size = p["size"].as_u64().unwrap();
                if p["family"] == 4 {
                    assert_eq!(bits, 160);
                    let all: String = ip.iter().map(|f| format!("{:0w$b}", hex(f), w = f["bits"].as_u64().unwrap() as usize)).collect();
                    let words: Vec<u16> = (0..10).map(|i| u16::from_str_radix(&all[16 * i..16 * i + 16], 2).unwrap()).collect();
                    assert_eq!(checksum(&words), 0, "{name}");
                    assert_eq!(size, words[1] as u64);
                } else {
                    assert_eq!(bits, 320);
                    assert_eq!(size, 40 + hex(&ip[3]) as u64);
                }
                assert!(size <= 1500);
                let far = s["paths"].as_array().unwrap().iter().any(|p| p.as_array().unwrap().contains(&json!("r2")));
                assert!(v["mtu"].is_null() || !far || size <= 1400, "{name}");
            }
        }
        assert_eq!(ask(json!({"op": "journey", "lang": lang}))["journeys"].as_array().unwrap().len(), 12);
    }
    assert_eq!(fragments(1480, 20, 1400), [(1376, 0, true), (104, 172, false)]);
    assert_eq!(fragments(1460, 48, 1400), [(1352, 0, true), (108, 169, false)]);
    let run = |s: &str| subnetz::cli::run(&s.split(' ').map(String::from).collect::<Vec<_>>(), "en");
    assert!(run("journey web --deep").1.contains("203.0.113.7 > 198.51.100.80, TTL 63"));
    assert!(!run("journey hop").1.contains("[["));
    assert_eq!(run("journey").1.lines().count(), 12);
    assert_eq!(run("journey nowhere").0, 1);
    // the address sums of real hardware groups
    assert!(run("journey ndp").1.contains("33:33:ff:00:00:20"));
}
