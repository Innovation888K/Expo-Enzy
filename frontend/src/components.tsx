import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

import type { Page } from './api'
import { axisLabel } from './axisLabels'

export function Specimen({
  title,
  lead,
  meta,
}: {
  title: ReactNode
  lead?: ReactNode
  meta?: { label: string; value: ReactNode }[]
}) {
  return (
    <div className="specimen">
      <div>
        <h1>{title}</h1>
        {lead ? <p className="specimen-lead">{lead}</p> : null}
      </div>
      {meta && meta.length > 0 ? (
        <div className="meta-strip">
          {meta.map((m) => (
            <div key={m.label}>
              <b>{m.value}</b>
              {m.label}
            </div>
          ))}
        </div>
      ) : null}
    </div>
  )
}

export function Section({
  title,
  hint,
  children,
  id,
}: {
  title: ReactNode
  hint?: ReactNode
  children: ReactNode
  id?: string
}) {
  return (
    <section className="section" id={id}>
      <div className="section-head">
        <h2>{title}</h2>
        {hint ? <p className="hint">{hint}</p> : null}
      </div>
      {children}
    </section>
  )
}

export function Notice({ children, alert }: { children: ReactNode; alert?: boolean }) {
  return <div className={`notice${alert ? ' alert' : ''}`}>{children}</div>
}

export function Loading({ label = 'Loading' }: { label?: string }) {
  return <div className="loading">{label}…</div>
}

export function ErrorBox({ error }: { error: unknown }) {
  return (
    <div className="notice alert">
      <strong>The request failed.</strong>{' '}
      {error instanceof Error ? error.message : 'Unknown error.'} Reload the page to try again.
    </div>
  )
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>
}

export function Pager<T>({
  page,
  onPage,
  noun,
}: {
  page: Page<T>
  onPage: (n: number) => void
  noun: string
}) {
  const size = page.results.length || 1
  const totalPages = Math.max(1, Math.ceil(page.count / size))
  // The API returns absolute next/previous links; only the page number matters here.
  const current = page.next ? Number(new URL(page.next).searchParams.get('page')) - 1 : totalPages
  return (
    <div className="pager">
      <button type="button" disabled={!page.previous} onClick={() => onPage(current - 1)}>
        Previous
      </button>
      <span>
        Page <span className="num">{Math.min(current, totalPages)}</span> of{' '}
        <span className="num">{totalPages}</span> · {page.count.toLocaleString()} {noun}
      </span>
      <button type="button" disabled={!page.next} onClick={() => onPage(current + 1)}>
        Next
      </button>
    </div>
  )
}

export function Figure({ url, title, caption }: { url: string; title: string; caption?: string }) {
  return (
    <figure className="plate">
      <img src={url} alt={title} loading="lazy" />
      <figcaption>
        <strong>{title}</strong>
        {caption ? <> — {caption}</> : null}
      </figcaption>
    </figure>
  )
}

export function TierTag({ tier, identity }: { tier?: string; identity?: string }) {
  if (!tier) return null
  return (
    <>
      <span className={`tag ${tier.toLowerCase()}`}>{tier}</span>
      {identity === 'identity_only' ? (
        <>
          {' '}
          <span className="tag warn" title="Recurs under real annotation and never under shuffled annotation">
            identity only
          </span>
        </>
      ) : null}
    </>
  )
}

/** External link to the ExPASy ENZYME entry for an EC number. */
export function EcLink({ ec }: { ec: string }) {
  return (
    <Link to={`/enzymes/${encodeURIComponent(ec)}`} className="ec">
      {ec}
    </Link>
  )
}

export function fmt(n: number | null | undefined, digits = 1) {
  if (n === null || n === undefined || Number.isNaN(n)) return '—'
  return n.toFixed(digits)
}

export function fmtInt(n: number | null | undefined) {
  if (n === null || n === undefined) return '—'
  return n.toLocaleString()
}

/**
 * Release dates are published to the month only ("2026-11"). Anything more
 * precise was never promised and would overstate how exact the snapshot is.
 */
export function monthLabel(date: string) {
  const [y, m] = date.split('-').map(Number)
  if (!y || !m) return date
  return new Date(Date.UTC(y, m - 1, 1)).toLocaleString('en-US', {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  })
}

export function Axes({ blob }: { blob?: string }) {
  if (!blob) return <span className="quiet">—</span>
  return (
    <>
      {blob.split('|').filter(Boolean).map((a) => (
        <Link key={a} to={`/axes/${encodeURIComponent(a)}`} className="tag" style={{ marginRight: 4 }}>
          {axisLabel(a)}
        </Link>
      ))}
    </>
  )
}
