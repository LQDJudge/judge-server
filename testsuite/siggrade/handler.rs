mod solution;

fn main() {
    let mut s = String::new();
    std::io::stdin().read_line(&mut s).unwrap();
    let n = s.trim().parse().unwrap();
    println!("{}", if solution::is_valid(n) { "correct" } else { "wrong" });
}
