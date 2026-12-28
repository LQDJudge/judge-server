exports.transform = (cmd, data) => cmd === 'ENCODE' ? 'x' + data : data.slice(1);
