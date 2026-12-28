const { isValid } = require('./solution');
const n = Number(require('fs').readFileSync(0, 'utf8'));
console.log(isValid(n) ? 'correct' : 'wrong');
