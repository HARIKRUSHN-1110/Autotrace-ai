//creating two components:
//      - MeasurementCard displays one recording's information
//      - MeasurementPreview manages the overall page and displays both recordings
//  reuse MeasurementCard twice to avoid duplicate frontend code
import { Activity, FlaskConical } from 'lucide-react'


function MeasurementCard({ title, measurement }) {

  if (!measurement) {
    return (
      <section className="panel document">
        <h2>{title}</h2>

        <p className="note">
          No measurement uploaded.
        </p>
      </section>
    )
  }

  return (
    <section className="panel results">

      <div className="panel-title">
        <h2>
          <Activity size={18} />
          {title}
        </h2>
      </div>

      <div className="p-5">

        <p className="mb-4 break-all">
          {measurement.file_name}
        </p>

        <div className="grid grid-cols-3 gap-3">

          <div>
            <span className="metric-name">
              Format
            </span>

            <h2>{measurement.file_format}</h2>
          </div>

          <div>
            <span className="metric-name">
              Duration
            </span>

            <h2>{measurement.duration_s} s</h2>
          </div>

          <div>
            <span className="metric-name">
              Signals
            </span>

            <h2>{measurement.signal_count}</h2>
          </div>

        </div>

      </div>

      <div className="overflow-x-auto">

        <table>

          <thead>
            <tr>
              <th>Signal name</th>
              <th>Unit</th>
              <th>Samples</th>
            </tr>
          </thead>

          <tbody>

            {measurement.signals.map((signal) => (

              <tr
                key={signal.name}
                style={{ cursor: 'default' }}
              >

                <td className="mono">
                  {signal.name}
                </td>

                <td>
                  {signal.unit || '—'}
                </td>

                <td>
                  {signal.sample_count}
                </td>

              </tr>

            ))}

          </tbody>

        </table>

      </div>

    </section>
  )
}


export default function MeasurementPreview({
  result,
  upload,
  exit,
}) {

  return (

    <main className="shell">

      <div className="heading">

        <h1>Measurement overview</h1>

        <button
          className="secondary"
          onClick={exit}
        >
          <FlaskConical />
          Return to demo
        </button>

      </div>

      <div className="notice flex items-center justify-between">

        <span>
          Uploaded measurement recordings
        </span>

        <button
          className="link"
          onClick={upload}
        >
          Change files
        </button>

      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

        <MeasurementCard
          title="Baseline measurement"
          measurement={result.baseline}
        />

        <MeasurementCard
          title="Candidate measurement"
          measurement={result.candidate}
        />

      </div>

    </main>
  )
}