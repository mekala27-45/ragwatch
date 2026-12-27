// Run with node --test tests/sweep.test.cjs
const { test } = require('node:test')
const assert = require('node:assert/strict')
const { readFileSync } = require('node:fs')
const vm = require('node:vm')
const read = file => readFileSync(__dirname + '/../docs/' + file, 'utf8')
const { PAIRS, decisionBands } = vm.runInNewContext(read('pairs.js') + '\n' +
  read('lab.js').split('function drawBands')[0] + '\n;({ PAIRS, decisionBands })')
for (const [key, pair] of Object.entries(PAIRS)) {
  test(key + ' ranges cover every threshold once with the correct priority', () => {
    const bands = decisionBands(pair.metrics)
    const rows = Object.values(pair.metrics)
    let point = 1
    let previous
    for (const band of bands) {
      assert.equal(band.start, point)
      assert.notEqual(previous, band.verdict)
      previous = band.verdict
      for (; point <= band.end; point++) {
        const active = rows.filter(r => Math.abs(r.next - r.base) >= point / 100)
        const expected = active.some(r => r.next < r.base && r.high < 0) ? 'Regression'
          : active.some(r => r.low <= 0 && r.high >= 0) ? 'Watch'
          : active.length ? 'Improvement' : 'Stable'
        assert.equal(band.verdict, expected)
      }
    }
    assert.equal(point, 51)
  })
}
