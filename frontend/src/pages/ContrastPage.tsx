import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { api } from '../api'
import { Axes, ErrorBox, Loading, Notice, Section, Specimen, fmtInt } from '../components'

export default function ContrastPage() {
  const { id = '' } = useParams()
  const cid = Number(id)
  const [limit, setLimit] = useState(50)

  const contrast = useQuery({ queryKey: ['contrast', cid], queryFn: () => api.contrast(cid) })
  const targets = useQuery({
    queryKey: ['contrast-targets', cid, limit],
    queryFn: () => api.contrastTargets(cid, limit),
    enabled: Number.isFinite(cid),
  })

  if (contrast.isLoading) return <div className="page wrap"><Loading /></div>
  if (contrast.error) return <div className="page wrap"><ErrorBox error={contrast.error} /></div>
  if (!contrast.data) return null
  const c = contrast.data

  return (
    <div className="page wrap">
      <Specimen
        title={
          <>
            {c.group_a} <span style={{ color: 'var(--ink-mute)', fontWeight: 400 }}>vs</span> {c.group_b}
          </>
        }
        lead={
          <>
            Contrast <span className="mono">{c.contrast_id}</span> ·{' '}
            <Link to={`/studies/${c.study}`} className="mono">
              {c.study}
            </Link>{' '}
            · block <span className="mono">{c.block_id}</span>
          </>
        }
        meta={[
          { label: 'samples', value: `${c.n_a}/${c.n_b}` },
          { label: 'annotated', value: fmtInt(c.n_matched) },
          { label: 'graph nodes', value: fmtInt(c.n_ref) },
          { label: 'q<0.05', value: fmtInt(c.n_sig_q05) },
        ]}
      />

      {!c.has_targets ? (
        <Notice alert>
          This contrast has no per-enzyme detail in release 2026.11. Its group pair, sample sizes, and
          annotation depth are recorded and correct; only the enzyme ranking is missing. It is not
          evidence of zero targets.
        </Notice>
      ) : null}

      <Section title="Contrast record">
        <dl className="kv">
          <dt>Study</dt>
          <dd>
            <Link to={`/studies/${c.study}`}>{c.study}</Link>
          </dd>
          <dt>Analysis block</dt>
          <dd className="mono">{c.block_id}</dd>
          <dt>Polarity</dt>
          <dd>{c.polarity}</dd>
          <dt>Matrix</dt>
          <dd>{c.matrix || 'not stated'}</dd>
          <dt>Factor</dt>
          <dd>{c.factor?.replace('group_candidate::sample::Factor Value[', '').replace(/\]$/, '') || '—'}</dd>
          <dt>Baseline</dt>
          <dd>
            {c.baseline || '—'}{' '}
            <span className="quiet">
              ({c.orientation === 'keyword' ? 'recognised control label' : 'direction is a display choice'})
            </span>
          </dd>
          <dt>Exposure axes</dt>
          <dd>
            <Axes blob={c.axes} />
          </dd>
          <dt>Features</dt>
          <dd className="mono">{fmtInt(c.n_features)}</dd>
          <dt>Matched metabolites</dt>
          <dd className="mono">{fmtInt(c.n_matched)}</dd>
        </dl>
      </Section>

      {c.has_targets ? (
        <Section
          title="Enzyme ranking"
          hint="Sentinel rows (score at or below −9999, no usable substrate) are excluded. The first 20 carry the recurrence weight."
        >
          {targets.isLoading ? (
            <Loading />
          ) : targets.error ? (
            <ErrorBox error={targets.error} />
          ) : (
            <>
              <div className="table-scroll">
                <table className="data">
                  <thead>
                    <tr>
                      <th className="n">Rank</th>
                      <th>EC</th>
                      <th>Enzyme</th>
                      <th className="n">Score</th>
                      <th className="n">q</th>
                      <th>Core</th>
                    </tr>
                  </thead>
                  <tbody>
                    {targets.data?.targets.map((t) => (
                      <tr key={t.enzyme_id} className={t.rank <= 20 ? 'is-core' : undefined}>
                        <td className="n">{t.rank}</td>
                        <td>
                          <Link to={`/enzymes/${encodeURIComponent(t.enzyme_id)}`} className="ec">
                            {t.enzyme_id}
                          </Link>
                        </td>
                        <td>{t.enzyme_name || <span className="quiet">unnamed EC class</span>}</td>
                        <td className="n">{t.score.toFixed(3)}</td>
                        <td className="n">{t.q !== null ? t.q.toExponential(1) : '—'}</td>
                        <td>
                          {t.enzyme_is_core ? <span className="tag t1">core</span> : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {targets.data && targets.data.targets.length >= limit ? (
                <div className="pager">
                  <button type="button" onClick={() => setLimit((l) => Math.min(l + 50, 500))}>
                    Show more
                  </button>
                  <span>Showing {limit} of up to 1,126 ranked enzymes</span>
                </div>
              ) : null}
            </>
          )}
        </Section>
      ) : null}
    </div>
  )
}
