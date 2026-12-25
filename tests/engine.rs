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
                        ("1.2.3.4/255.0.255.0", "mask_gap"), ("::1", "ipv6"), ("1.2.3.99999999999", "octet_range")] {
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
    for lang in content::LANGS {
        for kind in ["to_binary", "from_binary", "prefix_to_mask", "mask_to_prefix", "network", "broadcast", "host_count",
                     "last_host", "same_network", "prefix_for_hosts", "subnet_count", "scope", "summarize"] {
            for level in 1..=3 {
                for seed in 0..300 {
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
                    for bad in ["{addr}", "{p}", "{b}", "{net", "{a}", "{hosts}", "{list}", "{n}"] {
                        assert!(!all.contains(bad), "{all}");
                    }
                    assert!(!r["steps"].as_array().unwrap().is_empty());
                    if kind == "same_network" {
                        yes[(r["answer"] == "yes") as usize] += 1;
                    }
                }
            }
        }
    }
    assert!(yes[0] > 600 && yes[1] > 600, "{yes:?}");
}

fn shape(v: &Value, path: String, out: &mut Vec<String>) {
    match v {
        Value::Object(o) => o.iter().for_each(|(k, x)| shape(x, format!("{path}/{k}"), out)),
        Value::Array(a) => a.iter().enumerate().for_each(|(i, x)| shape(x, format!("{path}/{i}"), out)),
        _ => out.push(path),
    }
}

#[test]
fn both_languages_have_the_same_content() {
    let (mut en, mut tr) = (vec![], vec![]);
    shape(content::texts("en"), String::new(), &mut en);
    shape(content::texts("tr"), String::new(), &mut tr);
    en.sort();
    tr.sort();
    assert_eq!(en, tr);
    for lang in content::LANGS {
        let concepts = &content::texts(lang)["concepts"];
        for lesson in content::lessons(lang).as_array().unwrap() {
            let words = content::texts(lang)["lessons"][lesson["id"].as_str().unwrap()]["steps"].as_array().unwrap().len();
            assert_eq!(words, lesson["steps"].as_array().unwrap().len());
            for step in lesson["steps"].as_array().unwrap() {
                assert_eq!(step["goal"].is_null(), step["goal_text"].is_null(), "{step}");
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
    assert_eq!(run("learn", "en").1.lines().count(), 11);
    assert!(run("explain mask", "tr").1.contains("RFC 950"));
}
