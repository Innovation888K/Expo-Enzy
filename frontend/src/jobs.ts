export type JobConfig = {
  configured: boolean
  preprocessor: boolean
  mettd: boolean
  ready: boolean
  max_upload_mb: number
  cpu_limit: number
  memory_limit_mb: number
  queue: number
  running: number
}

export type JobArtifact = {
  path: string
  name: string
  size: number
  kind: 'figure' | 'table' | 'report' | 'other'
  url: string
}

export type Job = {
  id: string
  status: 'queued' | 'running' | 'done' | 'failed'
  progress: number
  message: string
  log: string
  error: string
  design: {
    n_samples?: number
    groups?: Record<string, number>
    blocks?: string[]
  }
  created_at: string | null
  started_at: string | null
  finished_at: string | null
  artifacts: JobArtifact[]
  download_url: string
}

export const jobConfig = () => fetch('/api/jobs/config/').then((r) => {
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`)
  return r.json() as Promise<JobConfig>
})

export const job = (id: string) => fetch(`/api/jobs/${id}/`).then((r) => {
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`)
  return r.json() as Promise<Job>
})

export const downloadJobUrl = (id: string) => `/api/jobs/${id}/download/`
