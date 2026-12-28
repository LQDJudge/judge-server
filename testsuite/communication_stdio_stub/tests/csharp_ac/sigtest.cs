class Solution {
    public static string Transform(string cmd, string data) {
        return cmd == "ENCODE" ? "x" + data : data.Substring(1);
    }
}
