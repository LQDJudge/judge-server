program Grader;
uses solution;
var n: LongInt;
begin
  ReadLn(n);
  if IsValid(n) then WriteLn('correct') else WriteLn('wrong');
end.
