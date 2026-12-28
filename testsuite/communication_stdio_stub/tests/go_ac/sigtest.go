package main

func transform(cmd, data string) string {
    if cmd == "ENCODE" { return "x" + data }
    return data[1:]
}
