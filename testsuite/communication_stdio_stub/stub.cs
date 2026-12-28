using System;

class Grader {
    static void Main() {
        string[] parts = Console.ReadLine().Split(' ');
        Console.WriteLine(Solution.Transform(parts[0], parts[1]));
    }
}
