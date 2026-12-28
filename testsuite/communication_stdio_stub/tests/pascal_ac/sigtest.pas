unit solution;
interface
function Transform(cmd, data: AnsiString): AnsiString;
implementation
function Transform(cmd, data: AnsiString): AnsiString;
begin
  if cmd = 'ENCODE' then Transform := 'x' + data
  else Transform := Copy(data, 2, Length(data));
end;
end.
