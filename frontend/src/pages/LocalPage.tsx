import { useCallback, useEffect, useState } from 'react'

import { Notice, Section, Specimen } from '../components'

const HELPER = 'http://127.0.0.1:8765'

const DEFAULTS = {
  input_queue: '',
  output_queue: '',
  mettd_dir: '',
  ms1_ppm: 25,
  ms2_ppm: 15,
  sn_threshold: 5,
  noise: 500,
  peak_width_min: 5,
  peak_width_max: 30,
  rt_bandwidth: 5,
  min_fraction: 0.2,
  threads: 4,
  memory_gb: 30,
  perms: 5000,
  seed: 1,
  poll_seconds: 5,
}

type HelperStatus = {
  worker_running: boolean
  last_status: { status?: string; input?: string; error?: string; result_zip?: string } | null
  config?: Record<string, unknown>
}

async function helperFetch(path: string, init?: RequestInit) {
  const res = await fetch(HELPER + path, {
    ...init,
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', ...(init?.headers || {}) },
  })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export default function LocalPage() {
  const [cfg, setCfg] = useState(DEFAULTS)
  const [helper, setHelper] = useState<'checking' | 'ready' | 'missing'>('checking')
  const [status, setStatus] = useState<HelperStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const checkHelper = useCallback(async () => {
    try {
      const health = await helperFetch('/health')
      if (health.status === 'ok') {
        setHelper('ready')
        setStatus(await helperFetch('/status'))
      } else {
        setHelper('missing')
      }
    } catch {
      setHelper('missing')
    }
  }, [])

  useEffect(() => {
    checkHelper()
    const t = setInterval(checkHelper, 15000)
    return () => clearInterval(t)
  }, [checkHelper])

  useEffect(() => {
    if (!status?.worker_running) return
    const t = setInterval(async () => {
      try { setStatus(await helperFetch('/status')) } catch { /* helper may be restarting */ }
    }, 3000)
    return () => clearInterval(t)
  }, [status?.worker_running])

  function set(key: keyof typeof DEFAULTS, value: string) {
    setCfg((c) => ({ ...c, [key]: value }))
  }

  async function downloadHelper() {
    const res = await fetch('/api/local/agent/')
    if (!res.ok) throw new Error(await res.text())
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'ExpoEnzyAgent.exe'
    a.click()
    URL.revokeObjectURL(url)
  }

  async function chooseFolders() {
    setBusy(true); setError('')
    try {
      const res = await helperFetch('/choose', { method: 'POST', body: JSON.stringify(cfg) })
      setCfg((c) => ({ ...c, ...res.config }))
      setStatus(await helperFetch('/status'))
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  async function runLocal() {
    setBusy(true); setError(''); setNotice('')
    try {
      if (helper !== 'ready') {
        await downloadHelper()
        setNotice('Local helper downloaded. Run ExpoEnzyAgent.exe once, keep it open, then return to this page and press Run locally again.')
        await checkHelper()
        return
      }
      const res = await helperFetch('/run', { method: 'POST', body: JSON.stringify(cfg) })
      setNotice('Local analysis started. Folder dialogs will appear on your computer if paths are not set.')
      setStatus(await helperFetch('/status'))
      if (res.status === 'started') setHelper('ready')
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  const fields: { key: keyof typeof DEFAULTS; label: string; step?: string; min?: string }[] = [
    { key: 'input_queue', label: 'Input queue' },
    { key: 'output_queue', label: 'Output queue' },
    { key: 'mettd_dir', label: 'Local MetTD model directory' },
    { key: 'ms1_ppm', label: 'MS1 ppm', step: '0.1' },
    { key: 'ms2_ppm', label: 'MS2 ppm, reserved', step: '0.1' },
    { key: 'sn_threshold', label: 'S/N threshold', step: '0.1' },
    { key: 'noise', label: 'Noise floor' },
    { key: 'peak_width_min', label: 'Peak width minimum, s', step: '0.1' },
    { key: 'peak_width_max', label: 'Peak width maximum, s', step: '0.1' },
    { key: 'rt_bandwidth', label: 'RT grouping bandwidth, s', step: '0.1' },
    { key: 'min_fraction', label: 'Minimum sample fraction', step: '0.05', min: '0.05' },
    { key: 'threads', label: 'CPU threads' },
    { key: 'memory_gb', label: 'Memory limit, GB' },
    { key: 'perms', label: 'MetTD permutations' },
    { key: 'seed', label: 'Random seed' },
    { key: 'poll_seconds', label: 'Queue poll interval, s' },
  ]

  return (
    <div className="page wrap">
      <Specimen
        title="Run the analysis locally"
        lead="Configure the pipeline and press Run locally. The local helper opens native folder dialogs, queues the analysis, and returns results on your own computer."
        meta={[
          { label: 'helper', value: helper === 'ready' ? 'connected' : helper },
          { label: 'worker', value: status?.worker_running ? 'running' : 'idle' },
        ]}
      />

      {notice ? <Notice>{notice}</Notice> : null}
      {helper === 'missing' ? (
        <Notice>
          Local helper is not running. Press Run locally to download it, launch
          <code> ExpoEnzyAgent.exe</code> once, keep it open, then return to this page.
        </Notice>
      ) : null}
      {error ? <Notice alert>{error}</Notice> : null}

      <Section
        title="Parameters"
        hint="Paths can be selected with the button below. If they are empty, the local helper will open folder dialogs when you press Run locally."
      >
        <div className="local-form">
          {fields.map((f) => (
            <label key={f.key}>
              <span>{f.label}</span>
              <input
                value={cfg[f.key]}
                step={f.step}
                min={f.min}
                onChange={(e) => set(f.key, e.target.value)}
              />
            </label>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <button className="btn" type="button" disabled={busy} onClick={runLocal}>
            {busy ? 'Starting…' : 'Run locally'}
          </button>
          <button className="btn ghost" type="button" disabled={busy || helper !== 'ready'} onClick={chooseFolders}>
            Choose folders
          </button>
        </div>
      </Section>

      {status?.last_status ? (
        <Section title="Local job status">
          <p><span className={`tag ${status.last_status.status || 'queued'}`}>{status.last_status.status || 'unknown'}</span></p>
          {status.last_status.input ? <p className="mono">{status.last_status.input}</p> : null}
          {status.last_status.error ? <Notice alert>{status.last_status.error}</Notice> : null}
          {status.last_status.result_zip ? (
            <p><a href={`file:///${status.last_status.result_zip.replace(/\\/g, '/')}`}>Open result archive</a></p>
          ) : null}
        </Section>
      ) : null}

      <Section title="How it works">
        <p>
          The website sends the configuration to a helper running on <code>127.0.0.1:8765</code>.
          The helper selects missing folders through native dialogs, runs the C peak-extraction
          and MetTD binaries sequentially, and writes a result zip plus a JSON status file to the
          output queue. Raw data stays on your computer.
        </p>
        <p className="quiet">
          The current MetTD path is MS1-only. The MS2 ppm value is stored for configuration
          completeness but is not used by the current pipeline.
        </p>
      </Section>
    </div>
  )
}
