pub fn transform(cmd: &str, data: &str) -> String {
    if cmd == "ENCODE" { format!("x{}", data) } else { data[1..].to_owned() }
}
