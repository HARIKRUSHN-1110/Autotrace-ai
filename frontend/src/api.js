// The browser sets the multipart boundary. Leave Content-Type unset.
import { apiFetch } from "./AccessGate.jsx";
export async function compareExcel(files, signal) {
  const form = new FormData()
  for (const key of ['baseline_results', 'candidate_results']) {
    form.append(key, files[key][0])
  }
  const offline = 'Cannot reach FastAPI. Start the backend on port 8000 and restart Vite.'
  let response
  try {
    response = await apiFetch('/api/releases/compare', { method: 'POST', body: form, signal })
  } catch (error) {
    if (signal.aborted) throw error
    throw new Error(offline)
  }
  const data = await response.json().catch(() => null)
  if (!response.ok || !Array.isArray(data?.rows)) {
    if (typeof data?.detail === 'string') throw new Error(data.detail)
    if (response.status === 422) throw new Error('Choose a baseline and candidate workbook.')
    throw new Error(offline + ' If both are running, check the backend terminal.')
  }
  return data
}

// measurement preview
export async function previewMeasurements(files, signal) {
  const form = new FormData()

  if (files.baseline_measurement?.length) {
    form.append(
      'baseline_measurement',
      files.baseline_measurement[0]
    )
  }

  if (files.candidate_measurement?.length) {
    form.append(
      'candidate_measurement',
      files.candidate_measurement[0]
    )
  }

  const response = await apiFetch('/api/measurements/preview', {
    method: 'POST',
    body: form,
    signal,
  })

  const data = await response.json().catch(() => null)

  if (!response.ok || !data) {
    throw new Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Unable to load measurement recordings.'
    )
  }

  return data
}