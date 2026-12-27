import { useEffect, useRef, useState } from 'react'
import { Maximize2, Download, RotateCcw, Activity, ChevronDown } from 'lucide-react'
import { samples, signals, download } from './demo'

const colors = ['#a497ff', '#c2f875']

function Trace({ row, signal, visible, reset }) {
  const box = useRef(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    let disposed = false
    const node = box.current
    let plot, observer
    const state = signal === 'aeb_state'
    const unit = signals[signal][1]
    const traces = [row.a, row.b].map((run, i) => {
      const points = samples(row, run)
      return {
        name: run.version,
        type: 'scatter',
        mode: 'lines',
        visible: visible[i],
        x: points.map((p) => p.t),
        y: points.map((p) => p[signal]),
        line: {
          color: colors[i],
          width: 2.6,
          shape: state ? 'hv' : 'linear',
          dash: i === 0 ? 'dash' : 'solid',
        },
        fill: state ? 'none' : 'tozeroy',
        fillcolor: i ? 'rgba(177,235,105,.055)' : 'rgba(158,140,251,.07)',
        hovertemplate: (state ? '%{y}' : '%{y:.2f} ' + unit) + '<extra>' + run.version + '</extra>',
      }
    })
    const axis = {
      gridcolor: '#2d3239',
      zeroline: false,
      tickfont: { size: 11, color: '#9ca4ae' },
      automargin: true,
    }
    const layout = {
      autosize: true,
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 42, r: 20, b: 34, t: 12 },
      font: { family: 'Inter Variable, sans-serif', color: '#b9bdc7' },
      showlegend: false,
      hovermode: 'x unified',
      dragmode: 'zoom',
      hoverlabel: { bgcolor: '#21252b', bordercolor: '#48505c', font: { color: '#ffffff' } },
      xaxis: {
        ...axis,
        range: [0, 8],
        dtick: 1,
        ticksuffix: ' s',
        hoverformat: '.2f',
        ticklabelstandoff: 7,
      },
      yaxis: {
        ...axis,
        rangemode: 'tozero',
        ticklabelstandoff: 5,
        ...(state
          ? { range: [-0.2, 1.3], tickvals: [0, 1], ticktext: ['OFF', 'ON'] }
          : signal === 'vehicle_speed'
            ? { range: [0, Math.ceil((row.speed * 1.12) / 10) * 10] }
            : {}),
      },
      shapes: visible[1]
        ? [
            {
              type: 'line',
              x0: row.b.at,
              x1: row.b.at,
              y0: 0,
              y1: 1,
              yref: 'paper',
              line: { color: '#a9b5b4', dash: 'dot', width: 1.2 },
            },
          ]
        : [],
      annotations: visible[1]
        ? [
            {
              x: row.b.at,
              y: 0.02,
              yref: 'paper',
              xanchor: 'left',
              xshift: 8,
              yanchor: 'bottom',
              text: 'AEB · ' + row.b.at.toFixed(2) + ' s',
              font: { size: 11, color: colors[1] },
              showarrow: false,
              bgcolor: '#222b24',
              borderpad: 4,
            },
          ]
        : [],
    }
    async function draw() {
      plot = (await import('plotly.js-basic-dist-min')).default
      if (disposed) return
      await plot.newPlot(node, traces, layout, {
        displayModeBar: false,
        scrollZoom: false,
        displaylogo: false,
      })
      if (disposed) return
      observer = new ResizeObserver(() => {
        if (!disposed && node.clientWidth) plot.Plots.resize(node).catch(() => {})
      })
      observer.observe(node.parentElement)
    }
    draw().catch(() => {
      if (!disposed) setError(true)
    })
    return () => {
      disposed = true
      observer?.disconnect()
      if (plot) plot.purge(node)
    }
  }, [row, signal, visible, reset])
  return (
    <div className="plot">
      {error ? (
        <p>Chart unavailable. Reload the page to try again.</p>
      ) : (
        <div
          className="h-full w-full"
          ref={box}
          role="img"
          aria-label={signals[signal][0] + ' against time for ' + row.id}
        />
      )}
    </div>
  )
}

export default function Signals({ row, signal, setSignal, expand }) {
  const [visible, setVisible] = useState([true, true])
  const [reset, setReset] = useState(0)
  function exportCsv() {
    const candidate = samples(row, row.b)
    const lines = samples(row, row.a).map((point, i) =>
      [point.t, point[signal], candidate[i][signal]].join(','),
    )
    download(
      row.id + '_demo_' + signal + '.csv',
      [
        'time_s,' + signal + '_' + row.a.version + ',' + signal + '_' + row.b.version,
        ...lines,
      ].join('\n'),
      'text/csv',
    )
  }
  return (
    <section className={'panel signals ' + (expand ? '' : 'big')}>
      <div className="panel-title flex items-center justify-between gap-3 flex-wrap">
        <h2>
          <Activity size={18} />
          Signal comparison
        </h2>
        <div className="flex items-center gap-2">
          <label className="select-wrap">
            <select aria-label="Signal" value={signal} onChange={(e) => setSignal(e.target.value)}>
              {Object.entries(signals).map(([key, [name]]) => (
                <option key={key} value={key}>
                  {name}
                </option>
              ))}
            </select>
            <ChevronDown />
          </label>
          {expand ? (
            <button
              className="icon"
              aria-label="Open Signal Explorer"
              title="Open Signal Explorer"
              onClick={expand}
            >
              <Maximize2 />
            </button>
          ) : (
            <button className="secondary" onClick={exportCsv}>
              <Download />
              CSV
            </button>
          )}
        </div>
      </div>
      <div className="legend flex items-center gap-4 flex-wrap">
        {[row.a, row.b].map((run, i) => (
          <button
            key={i}
            aria-pressed={visible[i]}
            onClick={() => {
              if (visible[1 - i]) setVisible(visible.map((v, j) => (i === j ? !v : v)))
            }}
          >
            <i style={{ borderColor: colors[i], borderTopStyle: i ? 'solid' : 'dashed' }} />
            {i ? 'Candidate' : 'Baseline'} {run.version}
          </button>
        ))}
        <span className="ml-auto">{signals[signal][1]}</span>
        {!expand && (
          <button className="quiet" onClick={() => setReset((n) => n + 1)}>
            <RotateCcw />
            Reset zoom
          </button>
        )}
      </div>
      <Trace {...{ row, signal, visible, reset }} />
      <div className="plot-foot">
        <span className="mono">{row.id}</span>
        <span>{row.name}</span>
        <span className="ml-auto text-right">
          {expand ? '20 Hz' : 'Drag to zoom · Double-click to reset'}
        </span>
      </div>
    </section>
  )
}
