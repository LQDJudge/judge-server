fun transform(cmd: String, data: String) = if (cmd == "ENCODE") "x" + data else data.drop(1)
