import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { api } from '../api'
import { ErrorBox, Loading, Pager, Specimen, fmt } from '../components'

const CLASSES = [
  ['1', 'Oxidoreductases'],
  ['2', 'Transferases'],
  ['3', 'Hydrolases'],
  ['4', 'Lyases'],
  ['5', 'Isomerases'],
  ['6', 'Ligases'],
  ['7', 'Translocases'],
]

const SORTS = [
  // Labels match the table headers; a native select is as wide as its longest
  // option, and long labels pushed the whole filter row past the page.
  ['-n_top20', 'Top-20 hits'],
  ['-n_studies_top20', 'Studies'],
  ['-core_z', 'Corrected z'],
  ['-loo_min_z', 'Worst LOO z'],
  ['degree', 'Degree'],
  ['ec', 'EC number'],
]

export default function EnzymesPage() {
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const page = Number(params.get('page') ?? 1)
  const core = params.get('core') ?? ''
  const cls = params.get('class') ?? ''
  const ordering = params.get('ordering') ?? '-n_top20'
  const tier = params.get('tier') ?? ''

  useEffect(() => setQ(params.get('q') ?? ''), [params])

  const enzymes = useQuery({
    queryKey: ['enzymes', q, page, core, cls, ordering, tier],
    queryFn: () => api.enzymes({ q, page, core, class: cls, ordering, tier }),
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
        title="Enzyme index"
        lead="All 1,126 enzymes in the scoring universe. Core status is a result of the analysis, not a filter on it: the index shows the full field so a non-core enzyme can be inspected on the same terms."
        meta={
          enzymes.data
            ? [{ label: 'enzymes', value: enzymes.data.count.toLocaleString() }]
            : undefined
        }
      />

      <div className="filters">
        <div className="field field-search" style={{ flex: '1.6 1 280px' }}>
          <label htmlFor="e-q">Search</label>
          <input
            id="e-q"
            value={q}
            placeholder="EC number or enzyme name"
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') update({ q })
            }}
            onBlur={() => update({ q })}
          />
        </div>
        <div className="field">
          <label htmlFor="e-core">Set</label>
          <select id="e-core" value={core} onChange={(e) => update({ core: e.target.value, tier: '' })}>
            <option value="">All enzymes</option>
            <option value="1">Core targets only</option>
            <option value="0">Not in the core set</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="e-tier">Tier</label>
          <select id="e-tier" value={tier} onChange={(e) => update({ tier: e.target.value })}>
            <option value="">All tiers</option>
            <option value="T1">T1</option>
            <option value="T2">T2</option>
            <option value="T3">T3</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="e-class">Class</label>
          <select id="e-class" value={cls} onChange={(e) => update({ class: e.target.value })}>
            <option value="">All classes</option>
            {CLASSES.map(([n, label]) => (
              <option key={n} value={n}>
                {n} — {label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="e-sort">Sort</label>
          <select id="e-sort" value={ordering} onChange={(e) => update({ ordering: e.target.value })}>
            {SORTS.map(([v, label]) => (
              <option key={v} value={v}>
                {label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {enzymes.isLoading ? (
        <Loading />
      ) : enzymes.error ? (
        <ErrorBox error={enzymes.error} />
      ) : enzymes.data && enzymes.data.results.length === 0 ? (
        <p className="empty">
          No enzyme matches those filters. Clear the search box or widen the class and tier filters.
        </p>
      ) : (
        <>
          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th>EC</th>
                  <th>Enzyme</th>
                  <th className="n">Degree</th>
                  <th className="n">Top-20 hits</th>
                  <th className="n">Studies</th>
                  <th className="n">Corrected z</th>
                  <th>Set</th>
                </tr>
              </thead>
              <tbody>
                {enzymes.data?.results.map((e) => (
                  <tr key={e.ec} className={e.is_core ? 'is-core' : undefined}>
                    <td>
                      <Link to={`/enzymes/${encodeURIComponent(e.ec)}`} className="ec">
                        {e.ec}
                      </Link>
                    </td>
                    <td style={{ maxWidth: '44ch' }}>
                      {e.name || <span className="quiet">{e.ec_class} — no accepted name</span>}
                    </td>
                    <td className="n">{e.degree ?? '—'}</td>
                    <td className="n">{e.n_top20}</td>
                    <td className="n">{e.n_studies_top20}</td>
                    <td className="n">{fmt(e.core_z)}</td>
                    <td>
                      {e.is_core ? (
                        <span className={`tag ${e.tier.toLowerCase()}`}>{e.tier}</span>
                      ) : (
                        <span className="quiet">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {enzymes.data ? (
            <Pager page={enzymes.data} onPage={(n) => update({ page: n })} noun="enzymes" />
          ) : null}
        </>
      )}

      <p className="quiet" style={{ marginTop: 28, fontSize: 'var(--step--1)' }}>
        Corrected z is shown only for core targets; it compares observed recurrence to a degree-weighted
        null and is not defined for enzymes that never enter the core set. Degree counts direct
        substrate neighbours in the MetTD graph.
      </p>
    </div>
  )
}
