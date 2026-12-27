import { compareExcel, previewMeasurements, } from './api'
import { useState, useRef, useEffect } from 'react'
import { FileUp, FileCheck2, X, Upload, ArrowRight } from 'lucide-react'

const fields = [
  ['measurement', 'Measurement', '.csv,.mf4,.mdf'],
  ['results', 'Test results', '.xlsx'],
  ['diagnostics', 'Diagnostic events', '.csv'],
]

function FileField({ label, accept, files = [], set, multiple = false }) {
  const [error, setError] = useState('')
  const [over, setOver] = useState(false)

  function add(input) {

    const incoming = Array.from(input)
    if (!incoming.length) return
    if (!multiple && incoming.length > 1) return setError('Choose one file for this field.')
    if (
      incoming.some(
        (f) => !f.size || !accept.split(',').some((ext) => f.name.toLowerCase().endsWith(ext)),
      )
    )
      return setError('Choose a non-empty file with one of the listed extensions.')

    const next = multiple ? [...files, ...incoming] : incoming
    if (new Set(next.map((f) => f.name.toLowerCase())).size !== next.length)
      return setError('Remove the duplicate filename before adding these files.')
    setError('')
    set(next)
  }

  return (
    <div className="file-field">
      <label
        className={over ? 'over' : ''}
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          add(e.dataTransfer.files)
        }}
      >
        <FileUp size={18} />
        <span>
          {label}
          <small>{accept.toUpperCase().replaceAll(',.', ' · ').slice(1)}</small>
        </span>
        <span className="ml-auto">{files.length && !multiple ? 'Replace' : 'Browse'}</span>
        <input
          type="file"
          aria-label={label}
          multiple={multiple}
          accept={accept}
          onChange={(e) => {
            add(e.target.files)
            e.target.value = ''
          }}
        />
      </label>
      {error && <p role="alert">{error}</p>}
      {files.map((f, i) => (
        <div className="file-name" key={f.name}>
          <FileCheck2 size={15} />
          <span className="truncate" title={f.name}>
            {f.name}
          </span>
          <small>{Math.ceil(f.size / 1024)} KB</small>
          <button
            className="icon"
            aria-label={'Remove ' + f.name}
            onClick={() => {
              set(files.filter((_, j) => i !== j))
              setError('')
            }}
          >
            <X />
          </button>
        </div>
      ))}
    </div>
  )
}

export default function Uploads({ files, save, close }) {
  const dialog = useRef(null)
  const [pending, setPending] = useState(files)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const request = useRef(null)
  const ready = pending.baseline_results?.length && pending.candidate_results?.length
  const measurementReady = Boolean(pending.baseline_measurement?.length || pending.candidate_measurement?.length)

  async function compare() {
    if (busy || !ready) return
    const controller = new AbortController()
    request.current = controller
    setBusy(true)
    setProblem('')
    
    try {
      const result = await compareExcel(pending, controller.signal)
      if (!controller.signal.aborted) save(pending, result)
    } catch (error) {
      if (!controller.signal.aborted) setProblem(error.message)
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }

  async function preview() {

  if (busy || !measurementReady) return

  const controller = new AbortController()

  request.current = controller

  setBusy(true)
  setProblem('')

  try {

    const result = await previewMeasurements(pending, controller.signal)

    if (!controller.signal.aborted) {
      save(pending, null, result)
    }

  } catch (error) {

    if (!controller.signal.aborted) {setProblem(error.message)}

  } finally {

    if (!controller.signal.aborted) {setBusy(false)}
  }
}

  useEffect(() => {
    const node = dialog.current
    node.showModal()
    return () => {
      request.current?.abort()
      node.close()
    }
  }, [])

  const props = (key) => ({
    files: pending[key],
    set: (items) => {
      if (busy) return
      setProblem('')
      setPending((prev) => ({ ...prev, [key]: items }))
    },
  })
  const count = Object.values(pending).flat().length
  return (
    <dialog ref={dialog} onCancel={close} aria-labelledby="upload-title">
      <div className="flex items-center justify-between">
        <h2 id="upload-title">
          <Upload />
          Upload files
        </h2>
        <button className="icon" aria-label="Close upload" onClick={close}>
          <X />
        </button>
      </div>
      <p className="note">
          Choose one Excel file per release under Test results.
          Only those two workbooks go to your local FastAPI server.
          Measurements, diagnostics and PDFs stay in this tab.
      </p>
      <fieldset disabled={busy}>
        <div className="grid gap-5 sm:grid-cols-2">
          {['Baseline', 'Candidate'].map((side) => (
            <fieldset key={side}>
              <legend>{side}</legend>
              {fields.map(([id, label, accept]) => (
                <FileField
                  key={id}
                  label={label}
                  accept={accept}
                  {...props(side.toLowerCase() + '_' + id)}
                />
              ))}
            </fieldset>
          ))}
        </div>
        <FileField
          label="Requirements and reference documents"
          accept=".pdf"
          multiple
          {...props('documents')}
        />
      </fieldset>
      {problem && (
        <p role="alert" className="mt-4 text-red-300">
          {problem}
        </p>
      )}
      <div className="mt-6 flex items-center justify-between gap-2 flex-wrap">
        <button
          className="quiet"
          disabled={busy}
          onClick={() => {
            setPending({})
            setProblem('')
          }}
        >
          Clear selection
        </button>

        <button className="secondary" disabled={busy} onClick={() => save(pending, null)}>
          {count ? 'Keep locally in demo' : 'Return to demo'}
        </button>

        <button 
          className="secondary" 
          disabled={!measurementReady || busy}
          onClick={preview}>
          Preview measurements
        </button>

        <button className="primary" disabled={!ready || busy} onClick={compare}>
          {busy ? 'Processing…' : 'Compare Excel'}
          <ArrowRight />
        </button>

      </div>
    </dialog>
  )
}
