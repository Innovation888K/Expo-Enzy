import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'

import { api } from '../api'
import { Axes, ErrorBox, Loading, Notice, Section, Specimen, fmt, fmtInt } from '../components'

export default function EnzymePage() {
  const { ec = '' } = useParams()
  const enzyme = useQuery({ queryKey: ['enzyme', ec], queryFn: () => api.enzyme(ec) })
  const hits = useQuery({
    queryKey: ['enzyme-targets', ec],
    queryFn: () => api.enzymeTargets(ec, 40),
  })
  const dose = useQuery({ queryKey: ['enzyme-dose', ec], queryFn: () => api.enzymeDose(ec) })

  if (enzyme.isLoading) return <div className="page wrap"><Loading /></div>
  if (enzyme.error) return <div className="page wrap"><ErrorBox error={enzyme.error} /></div>
  if (!enzyme.data) return null
  const e = enzyme.data
  const core = e.core_detail

  return (
    <div className="page wrap">
      <Specimen
        title={e.name || e.ec}
        lead={
          <>
            <span className="mono">{e.ec}</span> · {e.ec_class}
            {e.is_partial ? ' · partial EC number, no single accepted name' : ''}
          </>
        }
        meta={[
          { label: 'top-20 hits', value: fmtInt(e.n_top20) },
          { label: 'studies', value: fmtInt(e.n_studies_top20) },
          { label: 'degree', value: e.degree ?? '—' },
          { label: 'set', value: e.is_core ? e.tier : 'not core' },
        ]}
      />

      {e.is_core && core ? (
        <Notice>
          <strong>Core target, tier {core.tier}.</strong>{' '}
          {core.identity_class === 'identity_only'
            ? 'This enzyme recurs under real metabolite annotation and never under shuffled annotation — its identity is what real annotation buys.'
            : 'This enzyme recurs more under real annotation than under shuffled annotation, but it does recur under both.'}{' '}
          Corrected z {fmt(core.robust_z)}; worst leave-one-study-out z {fmt(core.loo_min_z)}.
        </Notice>
      ) : null}

      <Section title="Recurrence and controls">
        <div className="grid-2">
          <div>
            <h3 style={{ marginBottom: 10 }}>Across the release</h3>
            <dl className="kv">
              <dt>Top-20 appearances</dt>
              <dd className="mono">{fmtInt(e.n_top20)}</dd>
              <dt>Distinct contrasts</dt>
              <dd className="mono">{fmtInt(e.n_contrasts_top20)}</dd>
              <dt>Distinct studies</dt>
              <dd className="mono">{fmtInt(e.n_studies_top20)}</dd>
              <dt>Contrasts with q&lt;0.05</dt>
              <dd className="mono">{fmtInt(e.sig_contrasts)}</dd>
              <dt>Substrate degree</dt>
              <dd className="mono">{e.degree ?? '—'}</dd>
            </dl>
          </div>
          <div>
            <h3 style={{ marginBottom: 10 }}>Identity control</h3>
            <dl className="kv">
              <dt>Corrected z, real</dt>
              <dd className="mono" style={{ color: 'var(--real)' }}>{fmt(e.z_identity)}</dd>
              <dt>Corrected z, shuffled</dt>
              <dd className="mono" style={{ color: 'var(--shuffled)' }}>{fmt(e.z_shuffled)}</dd>
              <dt>Top-20 hits, real</dt>
              <dd className="mono">{fmtInt(e.obs_real)}</dd>
              <dt>Top-20 hits, shuffled</dt>
              <dd className="mono">{fmtInt(e.obs_shuffled)}</dd>
              <dt>Paired real / shuffled</dt>
              <dd className="mono">
                {fmtInt(e.paired_real)} / {fmtInt(e.paired_shuffled)}
              </dd>
            </dl>
            <p className="quiet" style={{ fontSize: 'var(--step--1)' }}>
              The shuffled control re-assigns metabolite identities while keeping features, intensities,
              and grouping intact. A high real z with a high shuffled z means the recurrence is an
              annotation-depth artifact rather than a specific target.
            </p>
          </div>
        </div>
      </Section>

      <Section title="Stability">
        <dl className="kv">
          <dt>Leave-one-study-out</dt>
          <dd className="mono">
            worst fold z {fmt(e.loo_min_z)}, median {fmt(e.loo_median_z)} · {fmtInt(e.loo_folds_ge5)} of{' '}
            {fmtInt(e.loo_folds)} folds above z=5
          </dd>
          <dt>Independent halves</dt>
          <dd className="mono">
            worst half z {fmt(e.halves_min_z)} · positive sign rate {fmt(e.halves_pos_rate, 2)}
          </dd>
          <dt>Cross-study log likelihood</dt>
          <dd className="mono">{fmt(e.llr, 2)}</dd>
        </dl>
        <p className="quiet" style={{ fontSize: 'var(--step--1)' }}>
          Leave-one-study-out removes every contrast from one study, recomputes the degree-weighted
          expectation, and reports the worst fold. A target that survives all 42 folds is not carried by
          any single dataset.
        </p>
      </Section>

      {core ? (
        <Section title="Dose and axis evidence">
          <div className="grid-2">
            <div>
              <h3 style={{ marginBottom: 10 }}>Dose and time</h3>
              <dl className="kv">
                <dt>Blocks with ≥5 levels</dt>
                <dd className="mono">{core.blocks_ge5_levels}</dd>
                <dt>Monotone at mid-p &lt; 0.05</dt>
                <dd className="mono">{core.blocks_monotone_p05}</dd>
                <dt>Median |tau| where testable</dt>
                <dd className="mono">{fmt(core.median_abs_tau_ge5, 2)}</dd>
              </dl>
              {dose.data && dose.data.length > 0 ? (
                <p className="quiet" style={{ fontSize: 'var(--step--1)' }}>
                  {dose.data.length} dose points across {new Set(dose.data.map((d) => d.block)).size}{' '}
                  blocks are plotted on the core targets page. Three-level designs cannot reach
                  significance by construction and are counted separately.
                </p>
              ) : null}
            </div>
            <div>
              <h3 style={{ marginBottom: 10 }}>Exposure axes</h3>
              {e.axes && e.axes.length > 0 ? (
                <div className="table-scroll">
                  <table className="data">
                    <thead>
                      <tr>
                        <th>Axis</th>
                        <th className="n">Blocks</th>
                      </tr>
                    </thead>
                    <tbody>
                      {e.axes.slice(0, 10).map((a) => (
                        <tr key={a.axis}>
                          <td>
                            <Link to={`/axes/${encodeURIComponent(a.axis)}`}>{a.label}</Link>
                          </td>
                          <td className="n">{a.n_blocks_rank20}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="quiet">No axis record for this enzyme.</p>
              )}
            </div>
          </div>
        </Section>
      ) : null}

      <Section
        title="Contrasts where this enzyme ranked top 20"
        hint="Ordered by rank, then score. Each row opens the full contrast ranking."
      >
        {hits.isLoading ? (
          <Loading />
        ) : hits.error ? (
          <ErrorBox error={hits.error} />
        ) : hits.data && hits.data.contrasts.length === 0 ? (
          <p className="empty">This enzyme never reached the top 20 of a scored contrast in this release.</p>
        ) : (
          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th className="n">Rank</th>
                  <th>Contrast</th>
                  <th>Study</th>
                  <th>Groups</th>
                  <th className="n">Score</th>
                  <th>Axes</th>
                </tr>
              </thead>
              <tbody>
                {hits.data?.contrasts.map((h) => (
                  <tr key={h.contrast_id}>
                    <td className="n">{h.rank}</td>
                    <td>
                      <Link to={`/contrasts/${h.contrast_id}`} className="mono">
                        {h.contrast_id}
                      </Link>
                    </td>
                    <td>
                      <Link to={`/studies/${h.study}`} className="mono">
                        {h.study}
                      </Link>
                    </td>
                    <td style={{ maxWidth: '34ch' }}>
                      {h.group_a} vs {h.group_b}
                    </td>
                    <td className="n">{h.score.toFixed(3)}</td>
                    <td>
                      <Axes blob={h.axes} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <p className="quiet" style={{ fontSize: 'var(--step--1)' }}>
        EC nomenclature reference:{' '}
        <a href={`https://enzyme.expasy.org/EC/${e.ec}`} target="_blank" rel="noreferrer">
          ExPASy ENZYME entry for {e.ec}
        </a>
      </p>
    </div>
  )
}
