const { transform } = require('./solution');
const input = require('readline').createInterface({ input: process.stdin });
input.once('line', line => {
    const [cmd, data] = line.split(' ');
    process.stdout.write(transform(cmd, data) + '\n', () => process.exit(0));
});
