// Small DOM shim for the lab's state transitions. No browser or dependencies.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const read = name => fs.readFileSync('docs/' + name, 'utf8')
const html = read('index.html')

function element() {
  return {
    children: [], dataset: {}, style: { setProperty(k, v) { this[k] = v } },
    append(...nodes) { this.children.push(...nodes) },
    replaceChildren(...nodes) { this.children = nodes },
    setAttribute(key, value) { this[key] = value }
  }
}
const dom = Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m => [m[1], element()]))
for (const match of html.matchAll(/data-pair="([^"]+)"/g)) {
  const button = element()
  button.dataset.pair = match[1]
  dom.pairs.append(button)
}
dom.threshold.value = '2'
const document = { createElement: element, getElementById: id => dom[id] }
vm.runInNewContext(read('pairs.js') + '\n' + read('lab.js'), { document }, { timeout: 2000 })

assert.equal(dom.verdict.textContent, 'Watch')
assert.equal(dom.failed.textContent, '4 of 8 flagged')
assert.equal(dom.plot.children.length, 5)
assert.equal(dom.clusters.children[0].style['--share'], '25%')
assert.equal(dom.clusters.children[2].style['--share'], '12.5%')
assert.deepEqual(dom.cases.children.map(b => b.textContent), ['q2', 'q3'])
dom.cases.children[1].onclick()
assert.match(dom.evidence.children[0].textContent, /q3.*unsupported claim.*irrelevant citation/)
dom.clusters.children[1].onclick()
assert.deepEqual(dom.cases.children.map(b => b.textContent), ['q4', 'q8'])
dom.plot.children[2].onclick()
assert.equal(dom.metric.textContent, 'Citation recall')
const decisions = {}
for (const button of dom.pairs.children) {
  button.onclick()
  const states = []
  for (let threshold = 1; threshold <= 50; threshold++) {
    dom.threshold.value = String(threshold)
    dom.threshold.oninput()
    states.push(dom.verdict.textContent.toLowerCase())
  }
  decisions[button.dataset.pair] = states
  dom.reset.onclick()
  assert.equal(dom.threshold.value, '2')
}
assert.equal(dom.failed.textContent, '0 of 12 flagged')
assert.equal(dom.cases.children.length, 12)
assert.equal(dom.clusters.children.length, 1)
assert.match(dom.evidence.children[0].textContent, /No failure labels/)
process.stdout.write(JSON.stringify(decisions))
