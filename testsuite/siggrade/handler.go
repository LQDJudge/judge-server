package main

import "fmt"

func main() {
    var n int
    fmt.Scan(&n)
    if isValid(n) {
        fmt.Println("correct")
    } else {
        fmt.Println("wrong")
    }
}
