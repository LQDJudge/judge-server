package main

import "fmt"

func main() {
    var cmd, data string
    fmt.Scan(&cmd, &data)
    fmt.Println(transform(cmd, data))
}
