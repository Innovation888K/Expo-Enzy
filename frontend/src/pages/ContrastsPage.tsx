import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { api } from '../api'
import { Axes, ErrorBox, Loading, Pager, Specimen, fmtInt } from '../components'

export default function ContrastsPage() {
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const page = Number(params.get('page') ?? 1)
  const axis = params.get('axis') ?? ''
  const scored = params.get('scored') ?? ''
  const ordering = params.get('ordering') ?? '-n_sig_q05'

  const axes = useQuery({ queryKey: ['axes'], queryFn: api.axes })
  const contrasts = useQuery({
    queryKey: ['contrasts', q, page, axis, scored, ordering],
    queryFn: () => api.contrasts({ q, page, axis, scored, ordering }),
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
        title="Contrasts"
        lead="One two-group comparison each, formed only inside a single analysis block. Open a contrast to see every enzyme it ranked."
        meta={
          contrasts.data
            ? [
                { label: 'contrasts', value: fmtInt(contrasts.data.count) },
                { label: 'sorted by', value: ordering.startsWith('-') ? 'q<0.05 count' : 'id' },
              ]
            : undefined
        }
      />

      <div className="filters">
        <div className="field">
          <label htmlFor="c-q">Search groups</label>
          <input
            id="c-q"
            value={q}
            placeholder="group label or factor"
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') update({ q })
            }}
            onBlur={() => update({ q })}
          />
        </div>
        <div className="field">
          <label htmlFor="c-axis">Axis</label>
          <select id="c-axis" value={axis} onChange={(e) => update({ axis: e.target.value })}>
            <option value="">All axes</option>
            {axes.data?.results.map((a) => (
              <option key={a.slug} value={a.slug}>
                {a.label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="c-scored">Target detail</label>
          <select id="c-scored" value={scored} onChange={(e) => update({ scored: e.target.value })}>
            <option value="">All contrasts</option>
            <option value="1">Scored only</option>
            <option value="0">Detail pending only</option>
          </select>
        </div>
      </div>

      {contrasts.isLoading ? (
        <Loading />
      ) : contrasts.error ? (
        <ErrorBox error={contrasts.error} />
      ) : (
        <>
          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Study</th>
                  <th>Group A</th>
                  <th>Group B</th>
                  <th className="n">n</th>
                  <th className="n">q&lt;0.05</th>
                  <th>Axes</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>
                {contrasts.data?.results.map((c) => (
                  <tr key={c.contrast_id}>
                    <td>
                      <Link to={`/contrasts/${c.contrast_id}`} className="mono">
                        {c.contrast_id}
                      </Link>
                    </td>
                    <td>
                      <Link to={`/studies/${c.study}`} className="mono">
                        {c.study}
                      </Link>
                    </td>
                    <td style={{ maxWidth: '22ch' }}>{c.group_a}</td>
                    <td style={{ maxWidth: '22ch' }}>{c.group_b}</td>
                    <td className="n">
                      {c.n_a}/{c.n_b}
                    </td>
                    <td className="n">{fmtInt(c.n_sig_q05)}</td>
                    <td>
                      <Axes blob={c.axes} />
                    </td>
                    <td>
                      {c.has_targets ? (
                        <span className="quiet">scored</span>
                      ) : (
                        <span className="tag warn">pending</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {contrasts.data ? (
            <Pager page={contrasts.data} onPage={(n) => update({ page: n })} noun="contrasts" />
          ) : null}
        </>
      )}
    </div>
  )
}
