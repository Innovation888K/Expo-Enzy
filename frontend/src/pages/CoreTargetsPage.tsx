import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { api, type DosePoint } from '../api'
import { ErrorBox, Figure, Loading, Notice, Pager, Section, Specimen, TierTag, fmt } from '../components'

type Tier = '' | 'T1' | 'T2' | 'T3'
type Identity = '' | 'identity_only' | 'identity_excess'

/**
 * One small dose–response line per block. The x axis is the parsed numeric level
 * of the exposure group, so a block with 12 levels reads as a continuous curve.
 */
function DosePanel({ points, enzyme }: { points: DosePoint[]; enzyme: string }) {
  const blocks = Array.from(new Set(points.map((p) => p.block)))
  return (
    <div className="grid-2" style={{ gap: 32 }}>
      {blocks.slice(0, 4).map((b) => {
        const series = points
          .filter((p) => p.block === b)
          .map((p) => ({ level: p.level, score: p.score }))
        const head = points.find((p) => p.block === b)
        return (
          <div key={b}>
            <h3 style={{ fontSize: 'var(--step--1)', marginBottom: 4 }}>{b}</h3>
            <p className="quiet" style={{ fontSize: '0.72rem', margin: '0 0 8px' }}>
              {head?.n_levels} levels · tau {fmt(head?.kendall_tau, 2)} · mid-p {fmt(head?.mid_p, 3)}
            </p>
            <div style={{ height: 160 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={series} margin={{ top: 6, right: 8, bottom: 4, left: -18 }}>
                  <CartesianGrid stroke="#c9cec6" strokeDasharray="1 3" vertical={false} />
                  <XAxis dataKey="level" tick={{ fontSize: 10, fontFamily: 'JetBrains Mono Variable' }} />
                  <YAxis tick={{ fontSize: 10, fontFamily: 'JetBrains Mono Variable' }} />
                  <Tooltip
                    contentStyle={{
                      fontFamily: 'JetBrains Mono Variable',
                      fontSize: 11,
                      border: '1px solid #17262a',
                      borderRadius: 2,
                      background: '#f7f8f5',
                    }}
                    labelFormatter={(v) => `level ${v}`}
                  />
                  <Line
                    type="monotone"
                    dataKey="score"
                    stroke="#1f4fa8"
                    strokeWidth={2}
                    dot={{ r: 2.5, fill: '#1f4fa8' }}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <p className="quiet" style={{ fontSize: '0.72rem', marginTop: 2 }}>
              {enzyme} · {b}
            </p>
          </div>
        )
      })}
    </div>
  )
}

export default function CoreTargetsPage() {
  const [params, setParams] = useSearchParams()
  const page = Number(params.get('page') ?? 1)
  const tier = (params.get('tier') ?? '') as Tier
  const identity = (params.get('identity') ?? '') as Identity
  const [selected, setSelected] = useState<string | null>(null)

  const core = useQuery({
    queryKey: ['core', page, tier, identity],
    queryFn: () => api.core({ page, tier, identity_class: identity }),
  })
  const dose = useQuery({
    queryKey: ['core-dose', selected],
    queryFn: () => api.enzymeDose(selected as string),
    enabled: !!selected,
  })
  const figures = useQuery({ queryKey: ['figures'], queryFn: api.figures })

  function update(next: Record<string, string | undefined>) {
    const merged = new URLSearchParams(params)
    for (const [k, v] of Object.entries(next)) {
      if (v === undefined || v === '') merged.delete(k)
      else merged.set(k, v)
    }
    if (!('page' in next)) merged.delete('page')
    setParams(merged)
  }

  const doseFigure = figures.data?.find((f) => f.slug === 'fig4-dose')

  return (
    <div className="page wrap">
      <Specimen
        title="Core targets"
        lead="Eighty-six enzymes pass all three positive criteria at once: degree-corrected recurrence, recurrence under real but not shuffled annotation, and survival of leave-one-study-out."
        meta={
          core.data
            ? [
                { label: 'core enzymes', value: core.data.count },
                { label: 'T1', value: 8 },
                { label: 'identity only', value: 13 },
              ]
            : undefined
        }
      />

      <Notice>
        Tier 1 is the eight enzymes with the strongest cross-study evidence and direct dose support.
        Tier 2 adds five with strong recurrence but weaker external validation. Tier 3 holds the
        remainder of the set. Ranking everywhere is by contract: the tier is a summary, not a promise of
        biological importance.
      </Notice>

      <div className="filters">
        <div className="field">
          <label htmlFor="core-tier">Tier</label>
          <select id="core-tier" value={tier} onChange={(e) => update({ tier: e.target.value })}>
            <option value="">All tiers</option>
            <option value="T1">T1 — strongest</option>
            <option value="T2">T2</option>
            <option value="T3">T3</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="core-identity">Identity class</label>
          <select id="core-identity" value={identity} onChange={(e) => update({ identity: e.target.value })}>
            <option value="">Both classes</option>
            <option value="identity_only">Identity only</option>
            <option value="identity_excess">Identity excess</option>
          </select>
        </div>
      </div>

      {core.isLoading ? (
        <Loading />
      ) : core.error ? (
        <ErrorBox error={core.error} />
      ) : (
        <>
          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th>EC</th>
                  <th>Enzyme</th>
                  <th>Tier</th>
                  <th className="n">Degree</th>
                  <th className="n">Top-20</th>
                  <th className="n">Studies</th>
                  <th className="n">Corrected z</th>
                  <th className="n">Worst LOO z</th>
                  <th className="n">Real / shuffled</th>
                  <th>Dose</th>
                </tr>
              </thead>
              <tbody>
                {core.data?.results.map((c) => (
                  <tr key={c.enzyme_id}>
                    <td>
                      <Link to={`/enzymes/${encodeURIComponent(c.enzyme_id)}`} className="ec">
                        {c.enzyme_id}
                      </Link>
                    </td>
                    <td style={{ maxWidth: '36ch' }}>
                      {c.name || <span className="quiet">unnamed EC class</span>}
                    </td>
                    <td>
                      <TierTag tier={c.tier} identity={c.identity_class} />
                    </td>
                    <td className="n">{c.degree ?? '—'}</td>
                    <td className="n">{c.observed_top20}</td>
                    <td className="n">{c.n_studies}</td>
                    <td className="n">{fmt(c.robust_z)}</td>
                    <td className="n">{fmt(c.loo_min_z)}</td>
                    <td className="n">
                      {c.paired_real} / {c.paired_shuffled}
                    </td>
                    <td>
                      {c.blocks_ge5_levels > 0 ? (
                        <button
                          type="button"
                          className="btn ghost"
                          style={{ padding: '2px 8px', fontSize: '0.72rem' }}
                          onClick={() => setSelected(selected === c.enzyme_id ? null : c.enzyme_id)}
                        >
                          {c.blocks_monotone_p05} / {c.blocks_ge5_levels}
                        </button>
                      ) : (
                        <span className="quiet">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {core.data ? (
            <Pager page={core.data} onPage={(n) => update({ page: String(n) })} noun="core targets" />
          ) : null}
        </>
      )}

      {selected ? (
        <Section
          title={`Dose response — ${selected}`}
          hint="Numeric level of the exposure group on the x axis, MetTD score on the y axis."
        >
          {dose.isLoading ? (
            <Loading label="Loading dose points" />
          ) : dose.error ? (
            <ErrorBox error={dose.error} />
          ) : dose.data && dose.data.length > 0 ? (
            <DosePanel points={dose.data} enzyme={selected} />
          ) : (
            <p className="empty">No dose series was stored for this enzyme.</p>
          )}
        </Section>
      ) : null}

      {doseFigure ? (
        <Section title="Dose and time enrichment" hint="Binned by the number of levels in the design.">
          <Figure url={doseFigure.url} title={doseFigure.title} caption={doseFigure.caption} />
        </Section>
      ) : null}

      <Section title="How the set was built">
        <p>
          Three criteria were intersected. First, recurrence had to exceed a degree-weighted null at the
          worst of four weighting exponents. Second, the enzyme had to recur under real annotation more
          than under a shuffled-annotation control. Third, it had to survive all 42 leave-one-study-out
          folds with z at or above 5. The intersection is 86 enzymes.
        </p>
        <p className="quiet">
          Tiering is descriptive. The eight T1 enzymes have eight or fewer direct substrates, which is
          why their scores cannot be produced by annotation depth alone, and each has at least one block
          with a dose series that is monotone and testable.
        </p>
      </Section>
    </div>
  )
}
