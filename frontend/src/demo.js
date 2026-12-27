// Synthetic fixtures. Nothing in this module reads the user's files.
export const versions = ['v1.0', 'v1.1', 'v2.0']
export const signals = {
  vehicle_speed: ['Vehicle speed', 'km/h'],
  ttc: ['Time to collision', 's'],
  aeb_state: ['AEB state', ''],
}

// Scenario, initial speed, verdicts in release order, activation time in seconds.
const fixtures = [
  ['Stationary vehicle ahead', 50, 'PPF', [2.4, 2.5, 3.2]],
  ['Lead vehicle braking', 60, 'PPP', [2.1, 2.1, 2.2]],
  ['Pedestrian crossing', 35, 'PFF', [2.0, 2.4, 2.6]],
  ['Cut-in at low speed', 30, 'FFP', [3.0, 2.9, 2.3]],
  ['Cyclist crossing', 40, 'PPP', [2.7, 2.5, 2.6]],
  ['Offset stationary vehicle', 55, 'PPF', [2.2, 2.3, 2.8]],
  ['Moving vehicle ahead', 65, 'PPP', [2.4, 2.4, 2.4]],
  ['Pedestrian at night', 25, 'PPP', [2.2, 2.1, 2.0]],
  ['Urban stop-and-go', 20, 'FPP', [2.6, 2.1, 2.1]],
  ['Motorcycle braking', 45, 'PPP', [2.5, 2.5, 2.4]],
  ['Parked vehicle obstruction', 35, 'PPP', [2.6, 2.6, 2.7]],
  ['Approaching a queue', 50, 'PPP', [2.1, 2.2, 2.1]],
]

export function compare(base, candidate) {
  function release(index, verdicts, times) {
    const i = versions.indexOf(index)
    return { version: index, verdict: verdicts[i] === 'P' ? 'PASS' : 'FAIL', at: times[i] }
  }
  return fixtures.map(([name, speed, verdicts, times], i) => {
    const a = release(base, verdicts, times)
    const b = release(candidate, verdicts, times)
    const outcome =
      a.verdict === b.verdict ? 'Unchanged' : b.verdict === 'FAIL' ? 'Regression' : 'Improvement'
    return { id: 'AEB_' + String(i + 1).padStart(3, '0'), name, speed, a, b, outcome }
  })
}

export function diagnostics({ id, b }) {
  if (id !== 'AEB_001' || b.version !== 'v2.0') return []
  return [
    { time: 3.12, code: 'RADAR_TIMEOUT', ecu: 'Radar ECU', severity: 'Error' },
    { time: 3.16, code: 'OBJECT_INVALID', ecu: 'ADAS ECU', severity: 'Warning' },
    { time: 3.25, code: 'BRAKE_WARNING', ecu: 'ESP ECU', severity: 'Warning' },
    { time: 5.45, code: 'SYSTEM_RECOVERY', ecu: 'ADAS ECU', severity: 'Info' },
  ]
}

// One point every 50 ms. The illustrative trace does not determine the verdict.
export function samples(row, release) {
  const end = release.at + 2.2
  return Array.from({ length: 161 }, (_, i) => {
    const t = i / 20
    const elapsed = Math.max(0, t - release.at)
    const braking = 1 / (1 + Math.exp(-3.1 * (elapsed - 1.26)))
    const cruise = 1 + 0.014 * Math.sin(t * 3.8) - 0.007 * Math.cos(t * 7.3)
    const speed = row.speed * cruise * (1 - 0.93 * (braking - 0.0197))
    return {
      t,
      vehicle_speed: +speed.toFixed(2),
      ttc: +Math.max(0.15, 4.8 - t + 0.5 * elapsed ** 2).toFixed(2),
      aeb_state: Number(t >= release.at && t < +end.toFixed(2)),
    }
  })
}

export function evidence(row) {
  const { a, b, outcome } = row
  const delta = Math.round((b.at - a.at) * 1000)
  const events = diagnostics(row)
  const minTtc = Math.min(...samples(row, b).map((p) => p.ttc))
  return [
    [
      'Verdict',
      a.version +
        ' ' +
        a.verdict +
        ' → ' +
        b.version +
        ' ' +
        b.verdict +
        '. ' +
        outcome +
        ' in the demo test results.',
    ],
    [
      'Activation',
      'Baseline ' +
        a.at.toFixed(2) +
        ' s, candidate ' +
        b.at.toFixed(2) +
        ' s. ' +
        (delta
          ? 'The candidate activates ' +
            Math.abs(delta) +
            ' ms ' +
            (delta > 0 ? 'later.' : 'earlier.')
          : 'Activation time is unchanged.'),
    ],
    [
      'Diagnostics',
      events.length
        ? events.map((e) => e.code + ' at ' + e.time + ' s').join(', ') +
          '. The radar timeout precedes activation by 80 ms. Timing alone cannot establish cause.'
        : 'No diagnostic log is included for this demo test and candidate. Faults cannot be ruled out.',
    ],
    [
      'Minimum TTC',
      'The lowest candidate time to collision in this synthetic trace is ' +
        minTtc.toFixed(2) +
        ' s.',
    ],
    [
      'Next check',
      events.length
        ? 'Compare radar message intervals and object validity before activation, then check brake requests against the measured response.'
        : 'Check the applicable requirement, recording alignment and diagnostic logs for both releases.',
    ],
  ]
}

export function demoAnswer(row, question) {
  const rules = [
    /verdict|pass|fail|regress|compar|change/i,
    /activat|delay|timing|later|earlier/i,
    /fault|diagnos|radar|error|event|cause|why/i,
    /ttc|collision/i,
    /check|next|recommend/i,
  ]
  const selected = evidence(row).flatMap(([title, text], i) =>
    rules[i].test(question) ? ['[' + (i + 1) + '] ' + title + ' — ' + text] : [],
  )
  return (
    selected.join('\n\n') ||
    'This offline demo covers verdicts, activation timing, diagnostic events, minimum TTC and next checks. Try one of the suggested questions.'
  )
}

export function report(row) {
  return [
    '# ' + row.id + ' · ' + row.name,
    'Synthetic AutoTrace AI demo. No uploaded files were used.',
    ...evidence(row).map(([title, text], i) => '## [' + (i + 1) + '] ' + title + '\n\n' + text),
    'Sources: synthetic verdict table, generated 20 Hz signal traces and the candidate event list where available. Verdicts are predefined. No requirement compliance or root cause is established.',
  ].join('\n\n')
}

export function download(filename, text, type = 'text/plain') {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
