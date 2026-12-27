import test from 'node:test'
import assert from 'node:assert/strict'
import { compare, samples, diagnostics, demoAnswer, report } from '../src/demo.js'

test('release order changes the direction of a verdict change', () => {
  const rows = compare('v1.0', 'v2.0')
  assert.equal(rows.filter((r) => r.outcome === 'Regression').length, 3)
  assert.equal(rows.filter((r) => r.outcome === 'Improvement').length, 2)
  assert.equal(compare('v2.0', 'v1.0')[0].outcome, 'Improvement')
})

test('chart, diagnostics, answers and report agree about AEB_001', () => {
  const row = compare('v1.0', 'v2.0')[0]
  const onset = (run) => samples(row, run).find((point) => point.aeb_state === 1).t
  assert.equal(onset(row.a), 2.4)
  assert.equal(onset(row.b), 3.2)
  assert.equal(Math.round((onset(row.b) - diagnostics(row)[0].time) * 1000), 80)
  assert.match(demoAnswer(row, 'When did AEB activate?'), /800 ms later/)
  assert.match(report(row), /80 ms/)
})

test('other tests and versions do not inherit radar events', () => {
  for (const row of [compare('v1.0', 'v2.0')[1], compare('v1.0', 'v1.1')[0]]) {
    assert.deepEqual(diagnostics(row), [])
    assert.doesNotMatch(report(row), /RADAR_TIMEOUT/)
  }
})
