import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { api } from '../api'
import { Axes, ErrorBox, Loading, Pager, Specimen, fmtInt } from '../components'

export default function StudiesPage() {
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const page = Number(params.get('page') ?? 1)
  const axis = params.get('axis') ?? ''

  const axes = useQuery({ queryKey: ['axes'], queryFn: api.axes })
  const studies = useQuery({
    queryKey: ['studies', q, page, axis],
    queryFn: () => api.studies({ q, page, axis }),
  })

  function update(next: Record<string, string | number | undefined>) {
    const merged = new URLSearchParams(params)
    for (const [k, v] of Object.entries(next)) {
      if (v === undefined || v === '') merged.delete(k)
      else merged.set(k, String(v))
    }
    if (!('page' in next)) merged.delete('page')
    setParams(merged)
  }

  return (
    <div className="page wrap">
      <Specimen
        title="Studies"
        lead="Every MetaboLights accession in the release. Open one to see its analysis blocks and the contrasts scored inside each block."
        meta={
          studies.data
            ? [
                { label: 'accessions', value: fmtInt(studies.data.count) },
                { label: 'release', value: '2026.11' },
              ]
            : undefined
        }
      />

      <div className="filters">
        <div className="field">
          <label htmlFor="study-q">Search</label>
          <input
            id="study-q"
            value={q}
            placeholder="accession, title, or abstract"
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') update({ q })
            }}
            onBlur={() => update({ q })}
          />
        </div>
        <div className="field">
          <label htmlFor="study-axis">Exposure axis</label>
          <select id="study-axis" value={axis} onChange={(e) => update({ axis: e.target.value })}>
            <option value="">All axes</option>
            {axes.data?.results.map((a) => (
              <option key={a.slug} value={a.slug}>
                {a.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {studies.isLoading ? (
        <Loading />
      ) : studies.error ? (
        <ErrorBox error={studies.error} />
      ) : (
        <>
          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th>Accession</th>
                  <th>Title</th>
                  <th className="n">Blocks</th>
                  <th className="n">Contrasts</th>
                  <th>Axes</th>
                </tr>
              </thead>
              <tbody>
                {studies.data?.results.map((s) => (
                  <tr key={s.accession}>
                    <td>
                      <Link to={`/studies/${s.accession}`} className="mono">
                        {s.accession}
                      </Link>
                    </td>
                    <td style={{ maxWidth: '52ch' }}>
                      {s.title || <span className="quiet">No title in the ISA metadata</span>}
                    </td>
                    <td className="n">{s.n_assays}</td>
                    <td className="n">{s.n_contrasts}</td>
                    <td>
                      <Axes blob={s.axes} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {studies.data ? (
            <Pager page={studies.data} onPage={(n) => update({ page: n })} noun="studies" />
          ) : null}
        </>
      )}
    </div>
  )
}
