program Grader;
uses solution;
var line: AnsiString;
begin
  ReadLn(line);
  WriteLn(Transform(Copy(line, 1, 6), Copy(line, 8, Length(line))));
  Flush(Output);
end.
