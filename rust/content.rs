//! Lessons, concepts and messages. The texts live in `content/`, so every platform teaches the same thing.
use serde_json::{json, Value};
use std::sync::OnceLock;

pub const LANGS: &[&str] = &["en", "tr"];

pub fn texts(lang: &str) -> &'static Value {
    static EN: OnceLock<Value> = OnceLock::new();
    static TR: OnceLock<Value> = OnceLock::new();
    let parse = |s: &str| serde_json::from_str(s).expect("content file is valid JSON");
    match lang {
        "tr" => TR.get_or_init(|| parse(include_str!("../content/tr.json"))),
        _ => EN.get_or_init(|| parse(include_str!("../content/en.json"))),
    }
}

pub fn structure() -> &'static Value {
    static S: OnceLock<Value> = OnceLock::new();
    S.get_or_init(|| serde_json::from_str(include_str!("../content/lessons.json")).expect("valid JSON"))
}

/// Text at a path such as `["errors", "octet_range"]`; empty when missing.
pub fn text(lang: &str, path: &[&str]) -> &'static str {
    path.iter().try_fold(texts(lang), |v, k| v.get(*k)).and_then(Value::as_str).unwrap_or("")
}

pub fn fill(template: &str, vars: &[(&str, String)]) -> String {
    vars.iter().fold(template.to_string(), |s, (k, v)| s.replace(&format!("{{{k}}}"), v))
}

/// Lessons with their texts and board states merged.
pub fn lessons(lang: &str) -> Value {
    let words = &texts(lang)["lessons"];
    let list = structure().as_array().unwrap().iter().map(|lesson| {
        let id = lesson["id"].as_str().unwrap();
        let w = &words[id];
        let steps: Vec<Value> = lesson["steps"]
            .as_array()
            .unwrap()
            .iter()
            .zip(w["steps"].as_array().unwrap())
            .map(|(board, t)| {
                let mut step = board.clone();
                for (k, v) in t.as_object().unwrap() {
                    step[k] = v.clone();
                }
                step
            })
            .collect();
        json!({"id": id, "title": w["title"], "summary": w["summary"], "steps": steps})
    });
    Value::Array(list.collect())
}

/// `[[id|label]]` links, `**bold**` and backticks removed, for terminals.
pub fn plain(s: &str) -> String {
    let mut out = String::new();
    let mut rest = s;
    while let Some(i) = rest.find("[[") {
        out.push_str(&rest[..i]);
        let Some(j) = rest[i..].find("]]") else { break };
        let inner = &rest[i + 2..i + j];
        out.push_str(inner.split_once('|').map_or(inner, |x| x.1));
        rest = &rest[i + j + 2..];
    }
    out.push_str(rest);
    out.replace("**", "").replace('`', "")
}
