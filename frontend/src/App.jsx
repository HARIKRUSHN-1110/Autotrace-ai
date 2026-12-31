import { useState, useRef, useEffect } from 'react'
import { Upload, Activity, Sparkles, FileText } from 'lucide-react'
import DemoApp from './DemoApp'
import ExcelComparison from './ExcelComparison'
import { download } from './demo'
import { ArrowLeft, PanelLeft, MessageSquare, Plus, X } from 'lucide-react'
import { apiFetch } from "./AccessGate.jsx";

// ==========================================
// 1. Backend communication
// ==========================================

async function api(path, body) {

  const options = !body
    ? {}
    : body instanceof FormData
      ? {
          method: 'POST',
          body,
        }
      : {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(body),
        }

  const response = await apiFetch("/api/" + path, options)

  const data = await response
    .json()
    .catch(() => null)

  if (!response.ok || data === null) {

    throw Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Check the FastAPI terminal and /docs. ' +
          'Request failed (' + response.status + ').'
    )
  }

  return data
}


// ==========================================
// 2. JSON evidence viewer
// ==========================================

function Json({ value }) {

  return (
    <pre className="text-xs whitespace-pre-wrap break-all my-4">
      {JSON.stringify(value, null, 2)}
    </pre>
  )
}


// ==========================================
// 3. Actual signal visualization
// ==========================================

function Chart({ run, side, record }) {

  const [name, select] = useState(
    record.signals.vehicle_speed
      ? 'vehicle_speed'
      : Object.keys(record.signals)[0]
  )

  const [offset, move] = useState(0)

  const [error, fail] = useState('')

  const node = useRef(null)

  const {count = 0, unit = ''} = record.signals[name] ?? {}


  useEffect(() => {

    if (!count || !name) return

    const box = node.current

    let stale = false

    let plot

    fail('')

    async function draw() {

      const url = new URLSearchParams({
        side,
        name,
        offset,
      })

      const [lib, data] = await Promise.all([

        import('plotly.js-basic-dist-min'),

        api(
          'runs/' +
          run.id +
          '/trace?' +
          url
        ),

      ])

      if (stale) return

      plot = lib.default

      await plot.newPlot(

        box,

        [
          {
            type: 'scatter',

            mode: 'markers',

            x: data.x,

            y: data.y,

            marker: {
              size: 6,

              color:
                side === 'baseline'
                  ? '#a497ff'
                  : '#c2f875',
            },
          },
        ],

        {
          paper_bgcolor: 'transparent',

          plot_bgcolor: 'transparent',

          font: {
            color: '#bec7d3',
          },

          height: 270,

          margin: {
            l: 65,
            t: 10,
            b: 50,
            r: 15,
          },

          xaxis: {
            title: {
              text: 'Recorded time (s)',
            },

            gridcolor: '#353942',
          },

          yaxis: {
            title: {
              text: unit || 'Unit unspecified',
            },

            gridcolor: '#353942',
          },
        },

        {
          responsive: true,
          displayModeBar: false,
        },
      )
    }

    draw().catch((error) => {

      if (!stale) {
        fail(error.message)
      }

    })

    return () => {

      stale = true

      if (plot) {
        plot.purge(box)
      }

    }

  }, [run.id, side, name, offset, unit])


  return (

    <section className="panel p-5">

      <h2 className="capitalize">

        <Activity />

        {side}

      </h2>

      <p className="note break-all">

        {record.name} · {record.duration == null ? 'Duration unavailable' : record.duration + ' s'}

        {Object.keys(record.signals).length} signals

      </p>

      {record.signal_coverage && (

        <details className="my-4">

          <summary className="cursor-pointer">
            Engineering signal availability
          </summary>

          {Object.entries(record.signal_coverage).map(
            ([name, item]) => (

              <div key={name} className="py-2">

                <strong>
                  {name.replaceAll('_', ' ')}
                </strong>

                <small>

                  {item.status === 'available'
                    ? `${item.source} → ${name}`
                    : `Unavailable: ${item.reason}`}

                </small>

              </div>

            )
          )}

        </details>

      )}

      {!count && (
        <p className="note">
          No plottable channels were loaded.
          Check signal mapping or whether the recording
          contains raw CAN messages requiring DBC decoding.
        </p>
      )}

      {/* Signal selection */}

      <label className="select-wrap">

        <select

          aria-label={side + ' signal'}

          value={name}

          onChange={(event) => {

            select(event.target.value)

            move(0)

          }}

        >

          {Object.keys(record.signals).map((key) => (

            <option key={key}>

              {key}

            </option>

          ))}

        </select>

      </label>


      {/* Plotly chart */}

      <div ref={node} />


      {error && (

        <p role="alert">

          {error}

        </p>

      )}


      {/* Signal pagination */}

      <div className="flex items-center justify-between gap-2">

        <button

          className="secondary"

          disabled={!offset}

          onClick={() => move(offset - 5000)}

        >

          Previous

        </button>


        <span>

          {offset + 1}–
          {Math.min(count, offset + 5000)} / {count}

        </span>


        <button

          className="secondary"

          disabled={offset + 5000 >= count}

          onClick={() => move(offset + 5000)}

        >

          Next

        </button>

      </div>


      {/* Engineering metrics */}

      <p className="note">

        {record.warning ||
          'AEB events: ' + record.metrics.length}

      </p>


      {record.metrics.map((metric, index) => (

        <details

          key={index}

          open={index === 0}

        >

          <summary className="cursor-pointer">

            Event {index + 1} ·{' '}

            {metric.event?.activation_timestamp
              ?? 'Unknown'} s

          </summary>


          <div className="overflow-x-auto">

            <table>

              <tbody>

                {Object.entries(metric)

                  .filter(
                    ([, value]) =>
                      value &&
                      typeof value === 'object' &&
                      'value' in value
                  )

                  .map(([key, value]) => (

                    <tr key={key}>

                      <td>

                        {key.replaceAll('_', ' ')}

                      </td>

                      <td>

                        {value.value ?? '—'}{' '}
                        {value.unit}

                      </td>

                      <td>

                        {value.provenance}

                      </td>

                    </tr>

                  ))}

              </tbody>

            </table>

          </div>

        </details>

      ))}


      {/* Diagnostic events */}

      <h2 className="mt-6">

        Diagnostic timeline

      </h2>


      {record.events === null ? (

        <p className="note">

          No diagnostic log supplied.

        </p>

      ) : (

        record.events.map((event, index) => (

          <p

            key={index}

            className="py-2 break-words"

          >

            {event.timestamp} s ·{' '}

            {event.ecu} ·{' '}

            {event.severity} ·{' '}

            {event.event_code} —{' '}

            {event.description}

          </p>

        ))

      )}


      {/* Detailed engineering evidence */}

      <details className="mt-4">

        <summary className="cursor-pointer">

          Metrics and event correlations

        </summary>

        <Json
          value={{
            metrics: record.metrics,
            correlations: record.correlations,
          }}
        />

      </details>

    </section>

  )
}


// ==========================================
// 1. Reusable file upload component
// ==========================================

function Picker({
  name,
  title,
  formats,
  hint,
  multiple = false, 
  onFile
}) {

  const [file, setFile] = useState('')
  const input = useRef(null)

  function clearFile() {

    input.current.value = ''

    setFile('')
    onFile?.(null)

    input.current.dispatchEvent(
      new Event('change', { bubbles: true })
    )
  }

  return (
    <div className="pick">

      <div className="flex justify-between">

        <label htmlFor={name}>
          {title} <span>({formats})</span>
        </label>

        {file && (
          <button
            type="button"
            className="link"
            onClick={clearFile}
          >
            Clear
          </button>
        )}

      </div>

      <small>{hint}</small>

      <div className="picker" title={file}>

        <b>
          <Upload size={15} />

          {multiple ? 'Choose files' : 'Choose file'}
        </b>

        <span className="truncate">
          {file || 'No file chosen'}
        </span>

        <input
          id={name}
          ref={input}
          name={name}
          type="file"
          multiple={multiple}

          accept={formats
            .split(', ')
            .map(f => '.' + f.toLowerCase())
            .join(',')
          }

          onChange={e => {
            setFile(
              Array.from(
                e.target.files,
                f => f.name
              ).join(', ')
            )
            onFile?.(e.target.files[0] || null)
          }}

        />

      </div>

    </div>
  )
}


function SignalMapping({ side, file }) {

  const [catalog, setCatalog] = useState(null)
  const [config, setConfig] = useState({})
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const fields = [
    ['vehicle_speed', 'Vehicle speed', ['km/h', 'm/s', 'mph']],
    ['relative_distance', 'Relative distance', ['m', 'cm', 'mm', 'km']],
    ['ttc', 'Time-to-collision', ['s', 'ms', 'us']],
    ['aeb_state', 'AEB activation state', []],
    ['preview', 'Additional visualization channel', []],
  ]

  if (catalog?.format === '.csv') {
    fields.unshift(
      ['timestamp', 'Timestamp', ['s', 'ms', 'us', 'ns']]
    )
  }

  async function inspectChannels() {

    if (!file || busy) return

    setBusy(true)
    setError('')

    try {

      const data = new FormData()
      data.append('measurement', file)

      setCatalog(
        await api('measurements/channels', data)
      )

    } catch (e) {

      setError(e.message)

    } finally {

      setBusy(false)

    }
  }

  function change(target, rule) {

    setConfig(previous => ({
      ...previous,
      [target]: rule,
    }))

  }

  if (!file) return null

  return (

    <details className="mt-4" data-signal-mapping>

      <summary className="cursor-pointer">
        Signal mapping and units
      </summary>

      <small>
        Recognized names are mapped automatically.
        Inspect channels to override the selection.
      </small>

      <input
        type="hidden"
        name={side + '_mapping'}
        value={JSON.stringify(config)}
      />

      <button
        type="button"
        className="secondary mt-3"
        disabled={busy}
        onClick={inspectChannels}
      >
        {busy ? 'Inspecting…' : 'Inspect available channels'}
      </button>

      {error && <p role="alert">{error}</p>}

      {catalog && (

        <div className="grid gap-3 mt-4">

          <small>
            {catalog.total} channel names discovered.
            {catalog.truncated &&
              ' Showing the first 1000 names.'}
          </small>

          {fields.map(([target, label, units]) => (

            <div key={target}>

              <label>
                {label}
              </label>

              <select
                aria-label={side + ' ' + label}
                value={config[target]?.source || ''}
                onChange={e => {

                  const source = e.target.value

                  change(
                    target,
                    source ? { source } : {}
                  )

                }}
              >

                <option value="">
                  {target === 'preview'
                    ? 'None'
                    : 'Automatic identification'}
                </option>

                {catalog.channels.map(name => (

                  <option key={name} value={name}>
                    {name}
                  </option>

                ))}

              </select>

              {units.length > 0 && (

                <select
                  aria-label={side + ' ' + label + ' unit'}
                  value={config[target]?.unit || ''}
                  onChange={e =>
                    change(target, {
                      ...config[target],
                      unit: e.target.value,
                    })
                  }
                >

                  <option value="">
                    Use recorded unit
                  </option>

                  {units.map(unit => (
                    <option key={unit} value={unit}>
                      {unit}
                    </option>
                  ))}

                </select>

              )}

              {target === 'aeb_state' && (

                <select
                  aria-label={side + ' AEB state encoding'}
                  defaultValue=""
                  key={config[target]?.source || 'auto'}
                  onChange={e =>
                    change(target, {
                      ...config[target],
                      states: e.target.value === 'binary'
                        ? {
                            '0': 'OFF',
                            '1': 'ON',
                            '0.0': 'OFF',
                            '1.0': 'ON',
                          }
                        : {},
                    })
                  }
                >
                  <option value="">Text: OFF / ON</option>
                  <option value="binary">
                    Confirmed encoding: 0 = OFF, 1 = ON
                  </option>
                </select>

              )}

            </div>

          ))}

        </div>

      )}

    </details>

  )

}

// ==========================================
// 2. New investigation component
// ==========================================

function NewRun({ onOpen, demo }) {

  const [pair, setPair] = useState(null)

  const [books, setBooks] = useState(0)

  const [busy, setBusy] = useState(false)

  const [error, fail] = useState('')

  const form = useRef(null)

  const [recordings, setRecordings] = useState({})

  function changed(e) {

    fail('')

    const fields = form.current.elements

    if (e.target.closest('[data-signal-mapping]')) {
      fields.confirmed.checked = false
    }

    if (e.target.name === 'test_id') {
      fields.confirmed.checked = false
    }

    if (e.target.type !== 'file') return

    fields.confirmed.checked = false

    if (e.target.name.endsWith('_results')) {

      setPair(null)

      setBooks(
        fields.baseline_results.files.length +
        fields.candidate_results.files.length
      )
    }
  }


  async function send(excel) {

    if (busy) return

    fail('')

    const data = new FormData()

    for (const [key, value] of new FormData(form.current)) {

      if (value instanceof File && !value.name) {
        continue
      }

      if (!excel || key.endsWith('_results')) {
        data.append(key, value)
      }
    }


    // Validate investigation inputs

    if (!excel) {

      if (
        !data.has('baseline_measurement') &&
        !data.has('candidate_measurement')
      ) {
        return fail(
          'Choose at least one vehicle recording.'
        )
      }

      for (const side of ['baseline', 'candidate']) {

        if (
          data.has(side + '_diagnostics') &&
          !data.has(side + '_measurement')
        ) {
          return fail(
            'Add the ' + side +
            ' recording or clear its diagnostic log.'
          )
        }
      }

      if (books && !data.get('test_id')) {

        return fail(
          'Compare both Excel files and select the recorded test, ' +
          'or clear both workbooks.'
        )
      }

      if (!data.has('confirmed')) {

        return fail(
          'Check the file details and confirm them below.'
        )
      }
    }


    setBusy(true)

    try {

      if (excel) {

        form.current.elements.confirmed.checked = false

        const result = await api(
          'releases/compare',
          data
        )

        setPair(result)

      } else {

        const result = await api('runs', data)

        onOpen(result)
      }

    } catch (e) {

      fail(e.message)

    } finally {

      setBusy(false)
    }
  }


  return (
    <>

      <form
        className="panel setup"
        ref={form}
        onChange={changed}

        onSubmit={e => {
          e.preventDefault()
          send(false)
        }}
      >

        <fieldset disabled={busy}>

          <p>
            Start with one recording. Add the other
            version to review both.
          </p>


          {/* Baseline and candidate columns */}

          <div className="grid gap-6 md:grid-cols-2">

            {['baseline', 'candidate'].map(side => (

              <fieldset key={side}>

                <h2>

                  <i
                    className="dot"
                    style={{
                      background:
                        side === 'baseline'
                          ? 'var(--violet)'
                          : 'var(--lime)'
                    }}
                  />

                  {side === 'baseline'
                    ? 'Baseline'
                    : 'Candidate'}

                </h2>

                <small>

                  {side === 'baseline'
                    ? 'The earlier software version used as a reference.'
                    : 'The newer software version you want to check.'}

                </small>


                <Picker
                  name={side + '_measurement'}
                  title="Vehicle recording"
                  formats="CSV, MDF, MF4"

                  hint={
                    'Vehicle speed, braking and other ' +
                    'measured signals over time.'
                  }
                  onFile={file => {
                  setRecordings(previous => ({
                    ...previous,
                    [side]: {
                      file,
                      version: (previous[side]?.version || 0) + 1,
                    },
                  }))

                  form.current.elements.confirmed.checked = false

                }}
                />

                <SignalMapping
                  key={side + ':' + (recordings[side]?.version || 0)}
                  side={side}
                  file={recordings[side]?.file}
                />

                <Picker
                  name={side + '_results'}
                  title="Test results"
                  formats="XLSX"

                  hint={
                    'Optional · Pass or fail results for each test. ' +
                    'Add both versions to compare.'
                  }
                />


                <Picker
                  name={side + '_diagnostics'}
                  title="Diagnostic log"
                  formats="CSV"

                  hint={
                    'Optional · Faults and warnings from ' +
                    'this recording, with timestamps.'
                  }
                />

              </fieldset>

            ))}

          </div>


          {/* Excel comparison */}

          {books > 0 && (

            <section>

              <h3>Compare test results</h3>

              <small>

                {books === 1
                  ? 'Add the second workbook or clear the first to continue without Excel.'
                  : 'Match test IDs across the two workbooks to find changes such as PASS → FAIL.'}

              </small>


              <button
                type="button"
                className="secondary mt-3"
                disabled={books !== 2}
                onClick={() => send(true)}
              >
                Compare Excel files
              </button>


              {pair && (

                <div className="mt-4">

                  <label htmlFor="test">
                    Recorded test ID
                  </label>

                  <small>
                    Choose the test that produced your
                    recordings. For example, AEB_001.
                  </small>


                  <select
                    id="test"
                    name="test_id"
                  >

                    <option value="">
                      Select a matching test
                    </option>

                    {pair.rows.map(row => (

                      <option
                        key={row.test_id}
                        value={row.test_id}
                      >

                        {row.test_id} ·{' '}
                        {row.baseline_scenario} ·{' '}
                        {row.classification}

                      </option>

                    ))}

                  </select>


                  {!pair.rows.length && (
                    <p>
                      No shared test IDs were found.
                      Check both workbooks.
                    </p>
                  )}

                </div>

              )}

            </section>

          )}


          {/* Reference documents */}

          <Picker
            name="documents"
            title="Reference documents"
            formats="PDF"
            multiple

            hint={
              'Optional · Requirements, specifications or ' +
              'test procedures the AI can search.'
            }
          />


          {/* Agent selection */}

          <section>

            <label htmlFor="agent">
              How should AI investigate?
            </label>

            <small>
              One assistant handles the investigation by
              default. Multiple agents split measurement
              analysis and document review.
            </small>


            <select
              id="agent"
              name="architecture"
            >

              <option value="single">
                Single agent · Recommended
              </option>

              <option value="multi">
                Multiple agents · Specialist review
              </option>

            </select>

          </section>


          {/* Manual confirmation */}

          <section>

            <label className="flex items-start gap-3">

              <input
                type="checkbox"
                className="mt-1 accent-lime-300"
                name="confirmed"
                value="true"
              />

              <span>

                I checked that the files belong to the
                intended test and use the expected units.

                <small>
                  Time in seconds, speed in km/h and
                  distance in metres. If you added a
                  diagnostic log, its clock must match
                  the recording. Mismatches can link a
                  fault to the wrong event.
                </small>

              </span>

            </label>


            {error && (

              <p
                role="alert"
                className="text-red-300 mt-3"
              >
                {error}
              </p>

            )}


            <button
              type="submit"
              className="primary mt-5"
            >

              {busy
                ? 'Processing…'
                : 'Open investigation'}

            </button>

          </section>

        </fieldset>

      </form>


      {pair && (

        <ExcelComparison
          result={pair}
          upload={() => form.current.scrollIntoView()}
          exit={demo}
        />

      )}

    </>
  )
}

// ==========================================
// Structured AI investigation report
// ==========================================

function Report({ turn }) {

  const report = turn.structured?.report

  const evidence = turn.structured?.evidence ?? []


  // Fallback for older reports

  if (!report?.summary) {

    return (

      <div className="space-y-2 text-slate-300">

        {turn.report.split(/\r?\n/).map((line, index) => {

          if (/^#{1,6}\s/.test(line)) {

            return (

              <h4
                key={index}
                className="pt-3 font-semibold text-white"
              >

                {line.replace(/^#+\s+/, '')}

              </h4>

            )
          }

          return line && (

            <p key={index}>

              {line.replace(/^[-*] /, '• ')}

            </p>

          )

        })}

      </div>

    )
  }


  // ==========================================
  // Format individual findings and references
  // ==========================================

  function item(value) {

    if (typeof value === 'string') {
      return value
    }

    const refs = value.evidence_refs ?? []


    // Remove duplicated references from text

    const text = value.text

      .replace(
        /\(E\d+\)|\[E\d+\]/g,

        tag => refs.includes(
          tag.slice(1, -1)
        ) ? '' : tag
      )

      .replace(/ +([.,])/g, '$1')


    return (

      <>

        {text}

        {refs.map(ref => (

          <span
            key={ref}

            className="
              ml-2
              rounded
              bg-sky-400/10
              px-1.5
              py-0.5
              text-xs
              text-sky-300
            "
          >

            {ref}

          </span>

        ))}

      </>

    )
  }


  // ==========================================
  // Define the report sections
  // ==========================================

  const sections = [

    [
      'Key findings',
      report.confirmed_findings
    ],

    [
      'Requirements and background',
      report.relevant_requirements
    ],

    [
      'Possible causes',
      report.possible_causes
    ],

    [
      'Recommended checks',
      report.recommended_checks
    ],

    [
      'Limitations',
      report.limitations
    ]

  ]


  return (

    <div
      className="
        my-5
        space-y-5
        leading-7
        text-slate-300
      "
    >


      {/* Investigation summary */}

      <section
        className="
          rounded-lg
          border-l-2
          border-lime-300
          bg-lime-300/5
          p-4
        "
      >

        <h4
          className="
            mb-1
            font-semibold
            text-lime-300
          "
        >

          Investigation summary

        </h4>


        {item(report.summary)}

      </section>


      {/* =====================================
          Dynamic measurement signal table
          ===================================== */}

      {evidence.map(e => {

        if (
          e.tool !== 'analyze_measurement' ||
          e.status !== 'success'
        ) {
          return null
        }


        let data = e.result


        try {

          if (typeof data === 'string') {

            data = JSON.parse(data)

          }

        } catch {

          return null

        }


        const rows = Object.entries(
          data?.signals ?? {}
        )


        if (!rows.length) {
          return null
        }


        return (

          <section key={e.reference}>

            <h4 className="font-semibold text-white">

              Recorded signals · {rows.length}

            </h4>


            <div className="mb-2 text-sm text-slate-400">

              {[

                data.release,

                data.file,

                data.duration != null
                  ? data.duration + ' s'
                  : null,

                e.reference

              ].filter(Boolean).join(' · ')}

            </div>


            <div
              className="
                overflow-x-auto
                rounded-lg
                border
                border-slate-700
              "
            >

              <table aria-label="Recorded signals">

                <thead>

                  <tr>

                    <th>Signal</th>

                    <th>Samples</th>

                    <th>Unit</th>

                  </tr>

                </thead>


                <tbody>

                  {rows.map(([name, signal]) => (

                    <tr
                      key={name}
                      className="cursor-default"
                    >

                      <td>
                        <code>{name}</code>
                      </td>

                      <td>
                        {signal?.count ?? '—'}
                      </td>

                      <td>
                        {signal?.unit || 'Unspecified'}
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          </section>

        )

      })}


      {/* =====================================
          Findings, requirements and causes
          ===================================== */}

      {sections.map(([title, entries]) => {


        // Hide empty report sections

        if (!entries?.length) {
          return null
        }


        const List =
          title === 'Recommended checks'
            ? 'ol'
            : 'ul'


        return (

          <section key={title}>

            <h4
              className={

                title === 'Limitations'

                  ? 'font-semibold text-amber-300'

                  : 'font-semibold text-white'

              }
            >

              {title}

            </h4>


            <List

              className="
                mt-1
                space-y-1
                pl-5
                marker:text-slate-400
              "

              style={{

                listStyleType:
                  List === 'ol'
                    ? 'decimal'
                    : 'disc'

              }}

            >

              {entries.map((entry, index) => (

                <li key={index}>

                  {item(entry)}

                </li>

              ))}

            </List>

          </section>

        )

      })}


      {/* =====================================
          Expandable evidence references
          ===================================== */}

      {!!evidence.length && (

        <details>

          <summary className="cursor-pointer text-sky-300">

            Evidence sources ({evidence.length})

          </summary>


          {evidence.map(e => (

            <div key={e.reference}>

              {[

                e.reference,

                e.tool.replaceAll('_', ' '),

                e.arguments?.release,

                e.status

              ].filter(Boolean).join(' · ')}

            </div>

          ))}

        </details>

      )}

    </div>

  )
}

// ==========================================
// 3. Investigation workspace
// ==========================================

function Workspace({ run, update }) {

  const [busy, setBusy] = useState('')

  const [error, fail] = useState('')

  const [hits, show] = useState(null)

  const input = useRef(null)

  const test = run.test


  const paired =
    run.records.baseline &&
    run.records.candidate &&
    [
      'regression',
      'improvement',
      'unchanged'
    ].includes(test?.classification)


  async function send(action) {

    if (busy) return

    const query = input.current.value.trim()

    if (!query) {
      return fail('Type a question first.')
    }

    setBusy(action)

    fail('')

    show(null)


    try {

      const path = 'runs/' + run.id


      // Search uploaded PDFs

      if (action === 'search') {

        const result = await api(
          path + '/search?q=' +
          encodeURIComponent(query)
        )

        show(result)

      } else {

        // Send question to AI

        const turn = await api(
          path + '/ask',
          { query }
        )


        if (!turn.report?.trim()) {

          throw Error(
            'The server returned an empty report.'
          )
        }


        update(previous =>

          previous?.id === run.id

            ? {
                ...previous,
                turns: [
                  ...previous.turns,
                  turn
                ]
              }

            : previous
        )


        if (input.current) {
          input.current.value = ''
        }

        requestAnimationFrame(() => {

          input.current?.scrollIntoView({
            block: 'end'
          })

        })
      }

    } catch (e) {

      fail(e.message)

    } finally {

      setBusy('')
    }
  }


  // Automatically scroll to the latest response

  const latest = useRef(null)


  useEffect(() => {

    latest.current?.scrollIntoView({

      block: 'start'

    })

  }, [run.turns.length, hits])


  return (

    <div className="at-frame">


      {/* =====================================
          Scrollable investigation content
          ===================================== */}

      <div className="at-scroll">


        {/* Investigation heading */}

        <div className="heading">

          <h1>

            {test

              ? test.test_id + ' · ' + test.classification

              : 'Measurement overview'}

          </h1>


          <button

            className="secondary"

            onClick={() =>

              download(

                'investigation.json',

                JSON.stringify(run, null, 2),

                'application/json'

              )

            }

          >

            <FileText />

            Export evidence

          </button>

        </div>


        {/* Software release comparison */}

        {test && (

          <div className="notice">

            {test.baseline_version}{' '}

            {test.baseline_verdict}

            {' → '}

            {test.candidate_version}{' '}

            {test.candidate_verdict}

            {' · '}

            {test.baseline_scenario}

          </div>

        )}


        {/* Engineering measurement charts */}

        <div className="grid gap-4 lg:grid-cols-2">

          {Object.entries(run.records).map(

            ([side, record]) => (

              <Chart

                key={run.id + ':' + side}

                run={run}

                side={side}

                record={record}

              />

            )

          )}

        </div>


        {/* =====================================
            AI conversation history
            ===================================== */}

        <section className="panel document mt-5 mx-auto">


          <p className="note">

            {paired

              ? 'Ask about changes between these software releases.'

              : 'Ask about the available recordings. A full regression verdict requires two recordings and comparable Excel results.'}

          </p>


          {/* Uploaded documents */}

          {Object.entries(run.docs).map(([id, doc]) => (

            <p key={id}>

              {id} · {doc.name} ·{' '}

              {doc.pages.length}/{doc.total} pages with text

            </p>

          ))}


          {/* Previous conversations */}

          {run.turns.map((turn, index) => (

            <article

              key={index}

              ref={

                !hits && index === run.turns.length - 1

                  ? latest

                  : null

              }

            >

              <h3>

                {turn.query}

              </h3>


              <Report turn={turn} />


              <details>

                <summary className="cursor-pointer text-slate-400">

                  Technical evidence (JSON)

                </summary>

                <Json value={turn.structured} />

              </details>


              <button

                className="secondary mt-3"

                onClick={() =>

                  download(

                    'report-' + (index + 1) + '.md',

                    turn.report,

                    'text/markdown'

                  )

                }

              >

                Download report

              </button>

            </article>

          ))}


          {/* PDF search results */}

          {hits && (

            <div ref={latest}>

              {hits.length

                ? hits.map((hit, index) => (

                    <article key={index}>

                      <h3>{hit.source}</h3>

                      <p>{hit.content}</p>

                    </article>

                  ))

                : <p>No passages retrieved.</p>

              }

            </div>

          )}

        </section>

      </div>


      {/* =====================================
          Fixed AI Investigator component
          ===================================== */}

      <section className="at-ask document">


        <h2>

          <Sparkles />

          AI Investigator ·{' '}

          {run.architecture === 'multi'

            ? 'Multiple agents'

            : 'Single agent'}

        </h2>


        <form

          className="flex gap-2 flex-wrap"

          onSubmit={e => {

            e.preventDefault()

            send('ask')

          }}

        >

          <input

            ref={input}

            aria-label="Question"

            className="grow min-w-0"

            placeholder="Ask about this investigation…"

            maxLength={3000}

            readOnly={!!busy}

          />


          <button

            type="submit"

            className="primary"

            disabled={!!busy}

          >

            {busy === 'ask'

              ? 'Investigating…'

              : 'Ask AI'}

          </button>


          {!!Object.keys(run.docs).length && (

            <button

              type="button"

              className="secondary"

              disabled={!!busy}

              onClick={() => send('search')}

            >

              {busy === 'search'

                ? 'Searching…'

                : 'Search PDFs'}

            </button>

          )}

        </form>


        {/* Error messages */}

        {error && (

          <p

            role="alert"

            className="text-red-300"

          >

            {error}

          </p>

        )}


        <small>

          Ask AI sends evidence to your configured
          model and may incur API charges.

        </small>

      </section>

    </div>

  )
}


// ==========================================
// Rename and delete saved investigations
// ==========================================

function ChatActions({ item, remember }) {

  const box = useRef(null)

  const [busy, setBusy] = useState(false)

  const [error, fail] = useState('')


  async function change(remove) {

    const title = box.current
      .querySelector('input')
      .value
      .trim()


    // Prevent empty conversation names

    if (!remove && !title) {

      return fail(
        'Enter a conversation name.'
      )

    }


    // Confirm deletion

    if (

      remove &&

      !window.confirm(

        'Delete "' + item.label + '"?\n\n' +

        'Messages and AI memory will be erased. ' +

        'Uploaded files will stay on disk.'

      )

    ) {

      return

    }


    setBusy(true)

    fail('')


    try {


      // Delete backend conversation

      if (remove) {

        const response = await apiFetch(

          '/api/runs/' +

          encodeURIComponent(item.id) +

          '/chat',

          {

            method: 'DELETE'

          }

        )


        if (

          !response.ok ||

          !(await response.json()).deleted

        ) {

          throw Error(

            'Deletion failed. Check FastAPI and retry.'

          )

        }

      }


      // Retrieve existing conversation history

      const list = JSON.parse(

        localStorage.getItem('autoRuns') || '[]'

      )


      // Update the history list

      const next = remove

        ? list.filter(

            chat => chat.id !== item.id

          )

        : list.map(

            chat => chat.id === item.id

              ? {

                  ...chat,

                  label: title

                }

              : chat

          )


      // Persist updated history

      localStorage.setItem(

        'autoRuns',

        JSON.stringify(next)

      )


      box.current?.close()


      // Update React state

      remember(next)


    } catch (e) {

      fail(e.message)

    } finally {

      setBusy(false)

    }

  }


  return (

    <>

      {/* Three-dot menu */}

      <button

        className="at-more"

        aria-label={'Manage ' + item.label}

        title="Rename or delete conversation"

        onClick={() => {

          fail('')

          box.current.querySelector('input').value =
            item.label

          box.current.showModal()

        }}

      >

        •••

      </button>


      {/* Conversation management dialog */}

      <dialog

        ref={box}

        className="at-edit"

        aria-label="Manage chat"

      >

        <form

          onSubmit={e => {

            e.preventDefault()

            change(false)

          }}

        >

          <h2>

            Manage conversation

          </h2>


          <input

            aria-label="Chat name"

            maxLength={80}

            defaultValue={item.label}

            placeholder="Conversation name"

            required

          />


          {error && (

            <p
              role="alert"
              className="text-red-300 mb-3"
            >

              {error}

            </p>

          )}


          <div className="flex items-center gap-2 flex-wrap">


            {/* Delete conversation */}

            <button

              type="button"

              className="mr-auto text-red-300"

              disabled={busy}

              onClick={() => change(true)}

            >

              Delete

            </button>


            {/* Cancel changes */}

            <button

              type="button"

              className="secondary"

              disabled={busy}

              onClick={() =>
                box.current.close()
              }

            >

              Cancel

            </button>


            {/* Rename conversation */}

            <button

              type="submit"

              className="primary"

              disabled={busy}

            >

              {busy ? 'Saving…' : 'Rename'}

            </button>

          </div>

        </form>

      </dialog>

    </>

  )
}

// ==========================================
// 4. Main application and navigation management
// ==========================================

export default function App() {


  // Current navigation state

  const [page, setPage] = useState(

    () => window.history.state?.autoTrace ?? {}

  )


  // Current investigation

  const [run, setRun] = useState(null)


  // Application errors

  const [error, fail] = useState('')


  // Saved investigations

  const [saved, remember] = useState(() =>

    JSON.parse(

      localStorage.getItem('autoRuns') || '[]'

    )

  )


  // ==========================================
  // Navigate to another screen
  // ==========================================

  function go(next) {

    window.history.pushState(

      { autoTrace: next },

      ''

    )

    setPage(next)

    window.scrollTo(0, 0)

  }


  // ==========================================
  // Browser back and forward support
  // ==========================================

  useEffect(() => {

    function restore(event) {

      setPage(

        event.state?.autoTrace ?? {}

      )

    }


    window.addEventListener(
      'popstate',
      restore
    )


    return () => {

      window.removeEventListener(
        'popstate',
        restore
      )

    }

  }, [])


  // ==========================================
  // Load a previously saved investigation
  // ==========================================

  useEffect(() => {

    fail('')


    // Redirect to homepage if the chat was deleted

    if (

        page.id &&

        !saved.some(
        item => item.id === page.id
        )

    ) {

        window.history.replaceState(

        { autoTrace: {} },

        ''

        )

        setPage({})

        setRun(null)

        return

    }


    // Homepage

    if (!page.id) {

        setRun(null)

        return

    }


    // Avoid unnecessary backend requests

    if (run?.id === page.id) {

        return

    }


    let cancelled = false


    // Retrieve saved investigation

    api('runs/' + page.id)

        .then(data => {

        if (!cancelled) {

            setRun(data)

        }

        })

        .catch(e => {

        if (!cancelled) {

            fail(e.message)

        }

        })


    return () => {

        cancelled = true

    }

}, [page.id, run?.id, saved])


  // ==========================================
  // Open a newly created investigation
  // ==========================================

  function open(data) {

    const entry = {

      id: data.id,

      label:

        data.test?.test_id ||

        Object.values(data.records)[0].name

    }


    const list = [

      entry,

      ...saved.filter(
        item => item.id !== data.id
      )

    ]


    remember(list)


    localStorage.setItem(

      'autoRuns',

      JSON.stringify(list)

    )


    setRun(data)


    go({

      id: data.id

    })

  }


  // ==========================================
  // Navigate between demo pages
  // ==========================================

  function demo(name) {

    go({

      ...page,

      demo: name,

      depth: (page.depth ?? 0) + 1

    })

  }


    // ==========================================
  // Mobile navigation drawer
  // ==========================================

  const drawer = useRef(null)


  useEffect(() => {

    drawer.current?.close()

  }, [page])


  // ==========================================
  // Navigate between saved investigations
  // ==========================================

  function navigate(id) {

    drawer.current?.close()


    if (page.demo || page.id !== id) {

      go(

        id ? { id } : {}

      )

    } else {

      window.scrollTo(0, 0)

    }

  }


  // ==========================================
  // Investigation history sidebar
  // ==========================================

  const historyList = (

    <>

      {/* New investigation button */}

      <button

        className="secondary w-full"

        onClick={() => navigate()}

      >

        <Plus size={16} />

        New investigation

      </button>


      {/* History heading */}

      <h2 className="at-title">

        Investigation history

      </h2>


      {/* Empty history */}

      {!saved.length && (

        <p className="note">

          Your saved chats will appear here.

        </p>

      )}


      {/* Previously saved investigations */}

      {saved.map(item => (

        <div

        key={item.id}

        className="at-row"

    >

        {/* Open conversation */}

        <button

        className="at-chat"

        title={item.label}

        aria-current={

            page.id === item.id

            ? 'page'

            : undefined

        }

        onClick={() =>
            navigate(item.id)
        }

        >

        <MessageSquare size={16} />


        <span className="truncate">

            {item.label}

        </span>

        </button>


        {/* Rename and delete options */}

        <ChatActions

        item={item}

        remember={remember}

        />

    </div>

        ))}

    </>

  )


  return (

    <>

      {/* =====================================
          Application header
          ===================================== */}

      <header className="at-header">


        {/* Back button - far left */}

        {(page.id || page.demo) && (

          <button

            className="secondary at-back"

            aria-label="Back"

            onClick={() =>
              window.history.back()
            }

          >

            <ArrowLeft size={16} />

            <span>Back</span>

          </button>

        )}


        {/* Mobile sidebar button */}

        {!page.demo && (

          <button

            className="at-menu"

            aria-label="Open investigation history"

            onClick={() =>
              drawer.current.showModal()
            }

          >

            <PanelLeft size={20} />

          </button>

        )}


        {/* Clickable AutoTrace AI logo */}

        <button

          className="logo"

          aria-label="AutoTrace AI home"

          onClick={() => navigate()}

        >

          <span className="mark">

            <i />

            <i />

            <i />

          </span>

          AutoTrace<span>AI</span>

        </button>


        {/* Right side header actions */}

        <div className="ml-auto">


          {!page.demo && (

            <button

              className="primary"

              onClick={() =>
                demo('Overview')
              }

            >

              Demo

            </button>

          )}


          {page.depth > 1 && (

            <button

              className="secondary"

              onClick={() =>
                window.history.go(-page.depth)
              }

            >

              Exit demo

            </button>

          )}

        </div>

      </header>


      {/* =====================================
          Live application layout
          ===================================== */}

      <div hidden={!!page.demo}>

        <div className="at-layout">


          {/* Desktop sidebar */}

          <aside className="at-sidebar">

            {historyList}

          </aside>


          {/* Mobile sidebar */}

          <dialog

            ref={drawer}

            className="at-drawer"

            aria-label="Investigation history"

          >

            <button

              className="secondary mb-4"

              onClick={() =>
                drawer.current.close()
              }

            >

              <X size={16} />

              Close

            </button>


            {historyList}

          </dialog>


          {/* Main application content */}

          <main className="shell">


            {page.id ? (

              run?.id === page.id ? (

                <Workspace

                  key={run.id}

                  run={run}

                  update={setRun}

                />

              ) : (

                <p

                  className="notice"

                  role="status"

                >

                  {error || 'Loading investigation…'}

                </p>

              )

            ) : (

              <>

                {/* Homepage */}

                <div
                  className="
                    heading
                    mx-auto
                    max-w-[960px]
                  "
                >

                  <h1>

                    New investigation

                  </h1>

                </div>


                {/* Upload form */}

                <NewRun

                  onOpen={open}

                  demo={() => demo('Overview')}

                />

              </>

            )}

          </main>

        </div>

      </div>


      {/* =====================================
          Demo application
          ===================================== */}

      {page.demo && (

        <DemoApp

          page={page.demo}

          go={demo}

        />

      )}

    </>

  )
}