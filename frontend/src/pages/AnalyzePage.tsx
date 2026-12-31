import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'

import { downloadJobUrl, job as getJob, jobConfig, type Job } from '../jobs'
import { ErrorBox, Loading, Notice, Section, Specimen } from '../components'

const DESIGN_TEMPLATE = `sample,group,polarity,block
sample_pos_1,control,positive,block_a
sample_pos_2,control,positive,block_a
sample_pos_3,control,positive,block_a
sample_pos_4,treated,positive,block_a
sample_pos_5,treated,positive,block_a
sample_pos_6,treated,positive,block_a
`

function downloadTemplate() {
  const blob = new Blob([DESIGN_TEMPLATE], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'design.csv'
  a.click()
  URL.revokeObjectURL(url)
}

function Progress({ value }: { value: number }) {
  return (
    <div className="job-progress" role="progressbar" aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}>
      <span style={{ width: `${Math.max(2, Math.min(100, value))}%` }} />
      <b>{value}%</b>
    </div>
  )
}

export default function AnalyzePage() {
  const config = useQuery({ queryKey: ['job-config'], queryFn: jobConfig })
  const [file, setFile] = useState<File | null>(null)
  const [jobId, setJobId] = useState(() => localStorage.getItem('atlas_last_job') || '')
  const [uploadPct, setUploadPct] = useState(0)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const inputRef = useRef<HTMLInputElement>(null)

  const job = useQuery<Job>({
    queryKey: ['job', jobId],
    queryFn: () => getJob(jobId),
    enabled: jobId !== '',
    refetchInterval: (q) => {
      const s = q.state.data?.status
      return s === 'queued' || s === 'running' ? 3000 : false
    },
  })

  useEffect(() => {
    if (jobId) localStorage.setItem('atlas_last_job', jobId)
  }, [jobId])

  async function upload(selected: File) {
    setError('')
    setUploadPct(0)
    setUploading(true)
    const form = new FormData()
    form.append('file', selected)
    try {
      const res = await new Promise<Job>((resolve, reject) => {
        const xhr = new XMLHttpRequest()
        xhr.open('POST', '/api/jobs/')
        xhr.upload.onprogress = (e) => {
          if (e.lengthComputable) setUploadPct(Math.round((e.loaded / e.total) * 100))
        }
        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) resolve(JSON.parse(xhr.responseText) as Job)
          else reject(new Error(xhr.responseText || `HTTP ${xhr.status}`))
        }
        xhr.onerror = () => reject(new Error('upload failed'))
        xhr.send(form)
      })
      setJobId(res.id)
      setUploadPct(100)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setUploading(false)
    }
  }

  function onFile(f: File | null) {
    setFile(f)
    if (f) upload(f)
  }

  const artifacts = job.data?.artifacts ?? []
  const figures = artifacts.filter((a) => a.kind === 'figure')
  const tables = artifacts.filter((a) => a.kind === 'table')
  const reports = artifacts.filter((a) => a.kind === 'report')

  return (
    <div className="page wrap">
      <Specimen
        title="Analyze your own data"
        lead="Upload one zip containing mzML or mzXML files and a design.csv. The job enters a public queue and is processed by the same C peak-extraction and MetTD pipeline used for the atlas."
        meta={
          config.data
            ? [
                { label: 'queue', value: config.data.queue + config.data.running },
                { label: 'CPU', value: `${config.data.cpu_limit} cores` },
                { label: 'memory', value: `${Math.round(config.data.memory_limit_mb / 1024)} GB` },
              ]
            : undefined
        }
      />

      {config.data && !config.data.ready ? (
        <Notice alert>
          The upload queue is installed, but the C pipeline is not fully mounted on this deployment
          {config.data.preprocessor ? '' : ' (peak-extraction binary missing)'}
          {config.data.mettd ? '' : ' (MetTD model missing)'}. Uploads will be accepted and fail with a
          clear message until both are configured.
        </Notice>
      ) : null}

      <Section
        title="Upload"
        hint="One zip, up to 2 GB. mzML or mzXML only; design.csv sits at the archive root."
      >
        <div
          className="dropzone"
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            onFile(e.dataTransfer.files[0] ?? null)
          }}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".zip"
            hidden
            onChange={(e) => onFile(e.target.files?.[0] ?? null)}
          />
          <strong>{file ? file.name : 'Drop a zip here or click to choose'}</strong>
          <span>
            Include <code>design.csv</code> and the mzML/mzXML files. Each group needs at least three
            samples.
          </span>
          <button className="btn ghost" type="button" onClick={(e) => { e.stopPropagation(); downloadTemplate() }}>
            Download design template
          </button>
        </div>

        {uploading ? <Progress value={uploadPct} /> : null}
        {error ? <Notice alert>{error}</Notice> : null}
      </Section>

      {jobId ? (
        <Section title="Job status" hint="The page polls until the job finishes. The job id is kept in this browser.">
          {job.isLoading ? (
            <Loading label="Reading job status" />
          ) : job.error ? (
            <ErrorBox error={job.error} />
          ) : job.data ? (
            <>
              <div className="job-head">
                <div>
                  <span className={`tag ${job.data.status}`}>{job.data.status}</span>
                  <code>{job.data.id}</code>
                </div>
                {job.data.status === 'done' ? (
                  <a className="btn" href={downloadJobUrl(job.data.id)}>
                    Download all results
                  </a>
                ) : null}
              </div>
              <Progress value={job.data.progress} />
              <p>{job.data.message}</p>
              {job.data.error ? <Notice alert>{job.data.error}</Notice> : null}
              {job.data.design ? (
                <p className="quiet">
                  {job.data.design.n_samples} samples ·{' '}
                  {Object.entries(job.data.design.groups ?? {})
                    .map(([g, n]) => `${g}: ${n}`)
                    .join(' · ')}
                </p>
              ) : null}
              {job.data.log ? (
                <pre className="job-log">{job.data.log.slice(-12000)}</pre>
              ) : null}

              {job.data.status === 'done' ? (
                <>
                  <Section title="Figures">
                    {figures.length === 0 ? (
                      <p className="quiet">No figures were produced.</p>
                    ) : (
                      <div className="artifact-grid">
                        {figures.map((a) => (
                          <figure className="plate" key={a.path}>
                            <img src={a.url} alt={a.name} loading="lazy" />
                            <figcaption>
                              <a href={a.url} target="_blank" rel="noreferrer">{a.name}</a>
                            </figcaption>
                          </figure>
                        ))}
                      </div>
                    )}
                  </Section>
                  <Section title="Tables">
                    <ul className="artifact-list">
                      {tables.map((a) => (
                        <li key={a.path}>
                          <a href={a.url} target="_blank" rel="noreferrer">{a.name}</a>
                          <span>{(a.size / 1024).toFixed(1)} KB</span>
                        </li>
                      ))}
                    </ul>
                  </Section>
                  {reports.length ? (
                    <Section title="Report">
                      <ul className="artifact-list">
                        {reports.map((a) => (
                          <li key={a.path}>
                            <a href={a.url} target="_blank" rel="noreferrer">{a.name}</a>
                          </li>
                        ))}
                      </ul>
                    </Section>
                  ) : null}
                </>
              ) : null}
            </>
          ) : null}
        </Section>
      ) : null}
    </div>
  )
}
