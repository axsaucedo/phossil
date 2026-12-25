mod index;
use std::time::Instant;
fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let home = std::path::PathBuf::from(&args[1]);
    let homes = index::Homes(vec![("claude", home.join(".claude")), ("codex", home.join(".codex")), ("copilot", home.join(".copilot"))]);
    let mut index = index::Index::new(std::path::Path::new(&args[0]), homes).unwrap();
    let threads = args.get(2).map_or(4, |n| n.parse().unwrap());
    for round in ["first", "again"] {
        let (at, mut early) = (Instant::now(), None);
        let read = index.refresh(threads, &mut |p| { early.get_or_insert((at.elapsed(), p.done)); true }).unwrap();
        println!("{round}: {read} files in {:.2?}, first usable after {early:.2?}", at.elapsed());
    }
}
