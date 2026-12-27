'use strict'

const names = {
  faithfulness: 'Faithfulness',
  citation_precision: 'Citation precision',
  citation_recall: 'Citation recall',
  answer_relevance: 'Answer relevance',
  refusal_accuracy: 'Refusal accuracy',
}

const definitions = {
  faithfulness: 'Share of all claims that have support. Check unsupported claims below.',
  citation_precision: 'Share of cited sources that are relevant. Look for unrelated citations.',
  citation_recall: 'Share of relevant sources cited. A refusal can leave a relevant source uncited.',
  answer_relevance: 'Mean token F1 for non-refused answers. Paired scores include refusals.',
  refusal_accuracy: 'Share of cases where the refusal matched the expected behavior.',
}

const $ = id => document.getElementById(id)
const pp = x => (x > 0 ? '+' : '') + (100 * x).toFixed(1) + ' pp'
const position = x => (x + 0.6) * 125 + '%' // −60 to +20 percentage points
const humanize = token => token.replaceAll('_', ' ')
const press = (button, active) => button.setAttribute('aria-pressed', String(active))

// Match compare_runs for the five plotted quality measures. The rule uses the
// *summary* change for magnitude and the *paired* interval for direction.
function classify(row, threshold) {
  const delta = row.next - row.base
  if (delta <= -threshold) return row.high < 0 ? 'Regression' : 'Watch'
  if (delta >= threshold) return row.low > 0 ? 'Improvement' : 'Watch'
  return 'Stable'
}

function clusters(cases) {
  const groups = new Map()
  for (const row of cases) {
    for (const label of row.labels) {
      if (!groups.has(label)) groups.set(label, [])
      groups.get(label).push(row)
    }
  }
  return [...groups].sort((a, b) => b[1].length - a[1].length)
}

function decisionBands(metrics) {
  const bands = []
  for (let point = 1; point <= 50; point++) {
    const outcomes = Object.values(metrics).map(row => classify(row, point / 100))
    const verdict = ['Regression', 'Watch', 'Improvement', 'Stable'].find(v => outcomes.includes(v))
    const last = bands.at(-1)
    if (last && last.verdict === verdict) last.end = point
    else bands.push({start: point, end: point, verdict})
  }
  return bands
}

function drawBands() {
  const bands = decisionBands(pair.metrics)
  const bar = $('spectrum')
  const jumps = $('jumps')
  bar.replaceChildren()
  jumps.replaceChildren()
  for (const {start, end, verdict} of bands) {
    const stripe = make('span', '', verdict)
    stripe.style.flex = String(end - start + 1)
    bar.append(stripe)
    const range = start === end ? start : start + '–' + end
    const jump = make('button', verdict + ' · ' + range + ' pp', verdict)
    jump.dataset.start = start
    jump.dataset.end = end
    jump.onclick = () => {
      $('threshold').value = start
      updateDecision()
    }
    jumps.append(jump)
  }
}

function make(tag, text, cls) {
  const element = document.createElement(tag)
  element.textContent = text
  if (cls) element.className = cls
  return element
}

let pair
let selected = 'faithfulness'

function inspect() {
  const threshold = Number($('threshold').value) / 100
  const row = pair.metrics[selected]
  const delta = row.next - row.base
  for (const button of $('plot').children) press(button, button.dataset.metric === selected)
  $('metric').textContent = names[selected]
  $('decision').textContent = classify(row, threshold)
  const magnitude = Math.abs(delta) >= threshold ? 'meets' : 'falls below'
  const direction = row.high < 0 ? 'below zero' : row.low > 0 ? 'above zero' : 'includes zero'
  $('checks').replaceChildren(
    make('li', 'Summary change of ' + pp(delta) + ' ' + magnitude + ' the ' +
      $('threshold').value + ' pp threshold in size.'),
    make('li', 'Paired mean ' + pp(row.mean) + '. The interval from ' +
      pp(row.low) + ' to ' + pp(row.high) + ' ' +
      (direction === 'includes zero' ? direction : 'is ' + direction) + '.')
  )
  $('record').textContent = row.wins + ' wins · ' + row.losses + ' losses · ' + row.ties + ' ties'
  $('meaning').textContent = definitions[selected]
}

function updateDecision() {
  const value = Number($('threshold').value)
  $('spectrum').style.setProperty('--cursor', (value * 2 - 1) + '%')
  for (const b of $('jumps').children) press(b, value >= +b.dataset.start && value <= +b.dataset.end)
  $('limit').textContent = value + ' pp'
  $('threshold').setAttribute('aria-valuetext', value + ' percentage points')
  $('reset').disabled = value === 2
  const outcomes = Object.values(pair.metrics).map(row => classify(row, value / 100))
  const verdict = ['Regression', 'Watch', 'Improvement', 'Stable'].find(item => outcomes.includes(item))
  const n = outcomes.filter(item => item === verdict).length
  const count = n === 1 ? 'One metric' : n + ' metrics'
  const notes = {
    Regression: count + ' fell by at least ' + value +
      ' pp with the entire paired interval below zero. Inspect the failing cases.',
    Watch: count + (n === 1 ? ' meets' : ' meet') + ' the ' + value +
      ' pp threshold, but the paired evidence still includes zero. Collect more cases.',
    Improvement: 'The paired interval supports a gain that meets the threshold.',
    Stable: 'No summary change reaches ' + value + ' pp. Smaller differences may still matter.',
  }
  $('verdict').textContent = verdict
  $('verdict').dataset.state = verdict
  $('reason').textContent = notes[verdict]
  inspect()
}

function drawPlot() {
  const rows = Object.entries(pair.metrics).map(([key, row]) => {
    const button = make('button', '', 'metric')
    button.dataset.metric = key
    const title = make('span', names[key])
    title.append(make('small', row.base.toFixed(3) + ' → ' + row.next.toFixed(3)))
    const plot = make('span', '', 'track')
    plot.setAttribute('aria-hidden', 'true')
    const interval = make('span', '', 'interval')
    interval.style.left = position(row.low)
    interval.style.width = (row.high - row.low) * 125 + '%'
    const mean = make('span', '', 'mean')
    mean.style.left = position(row.mean)
    const diamond = make('span', '', 'diamond')
    diamond.style.left = position(row.next - row.base)
    plot.append(interval, mean, diamond)
    button.append(title, plot, make('span', pp(row.next - row.base), 'mono delta'))
    button.onclick = () => {
      selected = key
      inspect()
    }
    return button
  })
  $('plot').replaceChildren(...rows)
}

function showCase(row, active) {
  for (const button of $('cases').children) press(button, button === active)
  const labels = row.labels.map(humanize).join(' · ') || 'No failure labels'
  const sources = (row.sources.join(', ') || 'none') + ' / ' + (row.cited.join(', ') || 'none')
  const unsupported = row.unsupported.length ? 'Unsupported claims · ' + row.unsupported.join(', ') : ''
  $('evidence').replaceChildren(
    make('strong', row.id + ' · ' + labels),
    make('p', 'Claims, baseline → candidate · ' + row.claims.join(' → ')),
    make('p', 'Relevant / cited sources · ' + sources),
    make('p', 'Refusal expected · ' + (row.expectedRefusal ? 'yes' : 'no') +
      ' / observed · ' + (row.refused ? 'yes' : 'no'))
  )
  if (unsupported) $('evidence').append(make('p', unsupported, 'flag'))
}

function showCases(rows, active) {
  for (const button of $('clusters').children) press(button, button === active)
  const buttons = rows.map(row => {
    const button = make('button', row.id)
    button.onclick = () => showCase(row, button)
    return button
  })
  $('cases').replaceChildren(...buttons)
  $('scope').textContent = 'Showing ' + rows.length + ' of ' + pair.cases.length +
    ' cases. A case can carry several labels.'
  showCase(rows[0], buttons[0])
}

function drawClusters() {
  const rows = pair.cases
  $('failed').textContent = rows.filter(row => row.labels.length).length + ' of ' + rows.length + ' flagged'
  const groups = [...clusters(rows), ['All cases', rows]]
  const buttons = groups.map(([label, hits]) => {
    const button = make('button', humanize(label))
    const share = hits.length / rows.length
    button.append(make('span', hits.length + ' · ' + Number((share * 100).toFixed(1)) + '%', 'mono'))
    button.style.setProperty('--share', share * 100 + '%')
    button.onclick = () => showCases(hits, button)
    return button
  })
  $('clusters').replaceChildren(...buttons)
  showCases(groups[0][1], buttons[0])
}

function selectPair(key) {
  pair = PAIRS[key]
  for (const button of $('pairs').children) press(button, button.dataset.pair === key)
  $('run').textContent = pair.cases.length + ' paired cases · p95 ' + pair.p95.join(' → ') + ' ms'
  $('caution').textContent = 'Small sample. Intervals use a normal approximation across ' +
    pair.cases.length + ' pairs. Retrieval recall ' + pair.retrieval.map(v => v.toFixed(3)).join(' → ') + '.'
  drawPlot()
  drawBands()
  updateDecision()
  drawClusters()
}

for (const button of $('pairs').children) button.onclick = () => selectPair(button.dataset.pair)
$('threshold').oninput = updateDecision
$('reset').onclick = () => {
  $('threshold').value = '2'
  updateDecision()
}
selectPair('sample')
