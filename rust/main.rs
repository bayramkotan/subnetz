fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let env = ["LC_ALL", "LC_MESSAGES", "LANG"].iter().find_map(|k| std::env::var(k).ok().filter(|v| !v.is_empty()));
    let lang = if env.is_some_and(|l| l.starts_with("tr")) { "tr" } else { "en" };
    let (code, text) = subnetz::cli::run(&args, lang);
    if code == 0 {
        println!("{text}");
    } else {
        eprintln!("{text}");
    }
    std::process::exit(code);
}
