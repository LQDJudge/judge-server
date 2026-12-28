using System;

class Grader {
    static void Main() {
        int n = int.Parse(Console.ReadLine());
        Console.WriteLine(Solution.IsValid(n) ? "correct" : "wrong");
    }
}
