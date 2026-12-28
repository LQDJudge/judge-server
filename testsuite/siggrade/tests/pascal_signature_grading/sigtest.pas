unit solution;
interface
function IsValid(n: LongInt): Boolean;
implementation
function IsValid(n: LongInt): Boolean;
begin
  IsValid := n = 1;
end;
end.
