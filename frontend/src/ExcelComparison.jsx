import { useState } from 'react'
import { FileSpreadsheet, FlaskConical, Search, ChevronDown } from 'lucide-react'
import { Verdict } from './Overview'

const labels = {
  regression: 'Regression',
  improvement: 'Improvement',
  unchanged: 'Unchanged',
  inconclusive: 'Inconclusive',
  not_comparable: 'Not comparable',
}

function difference(before, after) {
  return before === after ? before : before + ' → ' + after
}

// This view takes only server results. It never uses demo traces, reports or events.
export default function ExcelComparison({ result, upload, exit }) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const rows = result.rows
  const filtered = rows.filter(
    (r) =>
      (filter === 'all' || filter === r.classification) &&
      [r.test_id, r.baseline_scenario, r.candidate_scenario].some((s) =>
        s.toLowerCase().includes(query.trim().toLowerCase()),
      ),
  )
  const counts = (type) => rows.filter((r) => r.classification === type).length

  return (
    <main className="shell">
      <div className="heading">
        <h1>Release comparison</h1>
        <button className="secondary" onClick={exit}>
          <FlaskConical />
          Return to demo
        </button>
      </div>
      <div className="notice flex flex-wrap items-center gap-3">
        <FileSpreadsheet size={18} />
        <strong className="break-all text-white">
          Baseline {result.baseline_version} → Candidate {result.candidate_version}
        </strong>
        <span>Excel verdicts only · No signal or AI analysis</span>
        <button className="link ml-auto" onClick={upload}>
          Change files
        </button>
      </div>
      <div className="metrics grid grid-cols-2 lg:grid-cols-4">
        {[
          ['Matched IDs', rows.length, 'all'],
          ['Regressions', counts('regression'), 'regression'],
          ['Improvements', counts('improvement'), 'improvement'],
          ['Unchanged', counts('unchanged'), 'unchanged'],
        ].map(([label, n, key]) => (
          <button
            key={key}
            className="panel metric"
            aria-pressed={filter === key}
            onClick={() => {
              setFilter(filter === key ? 'all' : key)
              setQuery('')
            }}
          >
            <span>
              <span className="metric-name">{label}</span>
              <strong>{n}</strong>
            </span>
          </button>
        ))}
      </div>
      {['added_tests', 'removed_tests'].map(
        (key) =>
          result[key].length > 0 && (
            <div key={key} className="notice break-all">
              <strong>
                {key === 'added_tests' ? 'Candidate only' : 'Baseline only'} ({result[key].length})
              </strong>{' '}
              · {result[key].join(', ')}
            </div>
          ),
      )}
      <section className="panel results">
        <div className="panel-title flex items-center justify-between flex-wrap gap-3">
          <h2>
            Matched test results <span className="count">{filtered.length}</span>
          </h2>
          <div className="flex items-center flex-wrap gap-2">
            <label className="search">
              <Search />
              <input
                aria-label="Search uploaded tests"
                value={query}
                placeholder="Search tests"
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <label className="select-wrap">
              <select
                aria-label="Filter uploaded tests"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              >
                <option value="all">All results</option>
                {Object.entries(labels).map(([v, label]) => (
                  <option key={v} value={v}>
                    {label}
                  </option>
                ))}
              </select>
              <ChevronDown />
            </label>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table>
            <thead>
              <tr>
                {['Test ID', 'Scenario', 'Configuration', 'Baseline', 'Candidate', 'Change'].map(
                  (h) => (
                    <th key={h}>{h}</th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.test_id} style={{ cursor: 'default' }}>
                  <td className="mono">{r.test_id}</td>
                  <td>{difference(r.baseline_scenario, r.candidate_scenario)}</td>
                  <td>{difference(r.baseline_configuration, r.candidate_configuration)}</td>
                  <td>
                    <Verdict value={r.baseline_verdict} />
                  </td>
                  <td>
                    <Verdict value={r.candidate_verdict} />
                  </td>
                  <td>
                    <span className={'change ' + (labels[r.classification] || '')}>
                      {labels[r.classification] || r.classification}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!filtered.length && (
            <div className="empty">
              {rows.length ? 'No matches for this filter.' : 'The workbooks share no test IDs.'}
            </div>
          )}
        </div>
      </section>
      <p className="note">
        {counts('inconclusive')} inconclusive (ERROR or NOT_EXECUTED) · {counts('not_comparable')}{' '}
        not comparable (different scenario or configuration).
      </p>
    </main>
  )
}
