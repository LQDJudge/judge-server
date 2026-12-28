mod solution;

fn main() {
    let mut line = String::new();
    std::io::stdin().read_line(&mut line).unwrap();
    let (cmd, data) = line.trim().split_once(' ').unwrap();
    println!("{}", solution::transform(cmd, data));
}
