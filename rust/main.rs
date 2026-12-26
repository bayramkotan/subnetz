fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let env = ["LC_ALL", "LC_MESSAGES", "LANG"].iter().find_map(|k| std::env::var(k).ok().filter(|v| !v.is_empty()));
    let (code, text) = subnetz::cli::run(&args, &env.unwrap_or_default());
    if code == 0 {
        println!("{text}");
    } else {
        eprintln!("{text}");
    }
    std::process::exit(code);
}
