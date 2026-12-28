def transform(cmd, data):
    return 'x' + data if cmd == 'ENCODE' else data[1:]
