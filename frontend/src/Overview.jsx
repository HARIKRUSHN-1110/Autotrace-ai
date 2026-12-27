import {
  Layers,
  CircleCheck,
  TrendingDown,
  TrendingUp,
  Search,
  ChevronDown,
  Sparkles,
  ArrowRight,
  AlertTriangle,
  Info,
  CircleAlert,
  Radio,
  Download,
  ChevronRight,
  ListFilter,
} from 'lucide-react'
import { diagnostics, download } from './demo'

export function Summary({ rows, filter, setFilter }) {
  const pass = rows.filter((r) => r.b.verdict === 'PASS').length
  const metrics = [
    ['Total tests', rows.length, Layers, 'All', 'neutral'],
    ['Pass rate', ((100 * pass) / rows.length).toFixed(1) + '%', CircleCheck, 'PASS', 'green'],
    [
      'Regressions',
      rows.filter((r) => r.outcome === 'Regression').length,
      TrendingDown,
      'Regression',
      'red',
    ],
    [
      'Improvements',
      rows.filter((r) => r.outcome === 'Improvement').length,
      TrendingUp,
      'Improvement',
      'blue',
    ],
  ]
  return (
    <div className="metrics grid grid-cols-2 lg:grid-cols-4">
      {metrics.map(([label, value, Icon, key, tone]) => (
        <button
          key={key}
          className={'panel metric ' + tone}
          aria-pressed={filter === key}
          onClick={() => setFilter(key === filter ? 'All' : key)}
        >
          <span>
            <span className="metric-name">{label}</span>
            <strong>{value}</strong>
          </span>
          <span className="tile">
            <Icon size={22} />
          </span>
        </button>
      ))}
    </div>
  )
}

export function Timeline({ row, investigate }) {
  const events = diagnostics(row)
  return (
    <section className="panel timeline">
      <div className="panel-title flex items-center justify-between">
        <h2>
          <Radio size={18} />
          Candidate events
        </h2>
        <span className="mono tag">{row.id}</span>
      </div>
      {events.length ? (
        <ol>
          {events.map((e) => {
            const Icon = { Warning: AlertTriangle, Info: Info, Error: CircleAlert }[e.severity]
            return (
              <li key={e.code} className={e.severity}>
                <span className="event-icon">
                  <Icon size={16} />
                </span>
                <div>
                  <strong>{e.code}</strong>
                  <small>
                    {e.ecu} · {e.severity}
                  </small>
                </div>
                <time>{e.time.toFixed(2)} s</time>
              </li>
            )
          })}
        </ol>
      ) : (
        <div className="empty flex-1">
          No candidate log for this demo case. Select AEB_001 with candidate v2.0 to explore events.
        </div>
      )}
      <button className="investigate" onClick={investigate}>
        <Sparkles size={16} />
        Investigate {row.id}
        <ArrowRight size={16} className="ml-auto" />
      </button>
    </section>
  )
}

export function Verdict({ value }) {
  return (
    <span className={'verdict ' + value}>
      <i />
      {value}
    </span>
  )
}

export function Results({
  rows,
  selected,
  select,
  filter,
  setFilter,
  query,
  setQuery,
  investigate,
}) {
  const filtered = rows.filter(
    (r) =>
      (filter === 'All' || r.outcome === filter || r.b.verdict === filter) &&
      (r.name + ' ' + r.id).toLowerCase().includes(query.trim().toLowerCase()),
  )
  function exportRows() {
    download(
      'demo_test_results.csv',
      [
        'test_id,scenario,baseline_version,baseline_verdict,candidate_version,candidate_verdict,change',
        ...filtered.map((r) =>
          [r.id, r.name, r.a.version, r.a.verdict, r.b.version, r.b.verdict, r.outcome].join(','),
        ),
      ].join('\n'),
      'text/csv',
    )
  }
  return (
    <section className="panel results">
      <div className="panel-title flex flex-wrap items-center gap-3 justify-between">
        <h2>
          Test results <span className="count">{filtered.length}</span>
        </h2>
        <div className="flex gap-2 items-center flex-wrap">
          <label className="search">
            <Search />
            <input
              aria-label="Search tests"
              placeholder="Search tests"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <label className="select-wrap">
            <ListFilter />
            <select
              aria-label="Filter results"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="All">All results</option>
              {['Regression', 'Improvement', 'Unchanged', 'PASS', 'FAIL'].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
            <ChevronDown />
          </label>
          <button
            className="icon"
            title="Export filtered results CSV"
            aria-label="Export filtered results CSV"
            disabled={!filtered.length}
            onClick={exportRows}
          >
            <Download />
          </button>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
              {['Test ID', 'Scenario', 'Baseline', 'Candidate', 'Change', ''].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <tr
                key={r.id}
                className={selected === r.id ? 'selected' : ''}
                onClick={() => select(r.id)}
              >
                <td>
                  <button className="mono" aria-pressed={selected === r.id}>
                    {r.id}
                  </button>
                </td>
                <td>{r.name}</td>
                <td>
                  <Verdict value={r.a.verdict} />
                </td>
                <td>
                  <Verdict value={r.b.verdict} />
                </td>
                <td>
                  <span className={'change ' + r.outcome}>
                    {r.outcome === 'Regression' ? (
                      <TrendingDown />
                    ) : r.outcome === 'Improvement' ? (
                      <TrendingUp />
                    ) : null}
                    {r.outcome}
                  </span>
                </td>
                <td>
                  <button
                    className="quiet"
                    title="Investigate"
                    aria-label={'Investigate ' + r.id}
                    onClick={(e) => {
                      e.stopPropagation()
                      investigate(r.id)
                    }}
                  >
                    <ChevronRight />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!filtered.length && (
          <div className="empty">
            No matching tests.{' '}
            <button
              className="link"
              onClick={() => {
                setFilter('All')
                setQuery('')
              }}
            >
              Reset filters
            </button>
          </div>
        )}
      </div>
    </section>
  )
}
