//! Lessons, concepts and messages. The texts live in `content/`, so every platform teaches the same thing.
use serde_json::{json, Value};
use std::sync::OnceLock;

macro_rules! languages {
    ($($code:literal),+) => {
        pub const LANGS: &[&str] = &[$($code),+];

        pub fn texts(lang: &str) -> &'static Value {
            match lang {
                $($code => {
                    static T: OnceLock<Value> = OnceLock::new();
                    T.get_or_init(|| serde_json::from_str(include_str!(concat!("../content/", $code, ".json"))).expect("valid JSON"))
                })+
                _ => texts("en"),
            }
        }
    };
}
languages!("en", "tr", "az", "de", "fr", "es", "pt", "it", "nl", "pl", "ro", "ru", "uk", "ar", "fa", "ur", "id", "zh", "ja", "ko");

/// The language for a locale name such as `pt_BR.UTF-8`, `zh-CN` or, on Windows, `Turkish_Türkiye.1254`.
pub fn pick(name: &str) -> &'static str {
    const NAMES: &[(&str, &str)] = &[
        ("turkish", "tr"), ("azerbaijani", "az"), ("german", "de"), ("french", "fr"), ("spanish", "es"), ("portuguese", "pt"),
        ("italian", "it"), ("dutch", "nl"), ("polish", "pl"), ("romanian", "ro"), ("russian", "ru"), ("ukrainian", "uk"),
        ("arabic", "ar"), ("persian", "fa"), ("urdu", "ur"), ("indonesian", "id"), ("chinese", "zh"), ("japanese", "ja"), ("korean", "ko")];
    let name = name.to_lowercase();
    let first = name.split(['_', '-', '.', '@', ' ']).next().unwrap_or("");
    let code = NAMES.iter().find(|n| n.0 == first).map_or(first, |n| n.1);
    LANGS.iter().copied().find(|l| *l == code).unwrap_or("en")
}

/// A whole section; English while a language does not have it yet.
pub fn section(lang: &str, name: &str) -> &'static Value {
    texts(lang).get(name).unwrap_or_else(|| &texts("en")[name])
}

pub fn structure() -> &'static Value {
    static S: OnceLock<Value> = OnceLock::new();
    S.get_or_init(|| serde_json::from_str(include_str!("../content/lessons.json")).expect("valid JSON"))
}

/// Text at a path such as `["errors", "octet_range"]`; in English when the language lacks it, empty when there is none.
pub fn text(lang: &str, path: &[&str]) -> &'static str {
    let find = |lang| path.iter().try_fold(texts(lang), |v, k| v.get(*k)).and_then(Value::as_str);
    find(lang).or_else(|| find("en")).unwrap_or("")
}

pub fn fill(template: &str, vars: &[(&str, String)]) -> String {
    vars.iter().fold(template.to_string(), |s, (k, v)| s.replace(&format!("{{{k}}}"), v))
}

/// Lessons with their texts and board states merged.
pub fn lessons(lang: &str) -> Value {
    let words = section(lang, "lessons");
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
