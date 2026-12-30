const evaluateForm = require('./logic.js')
const cases = JSON.parse(require('node:fs').readFileSync(0,'utf8'))
console.log(JSON.stringify(cases.map(c => evaluateForm(c.module,c.fields,process.argv.includes('--fixed')))))
