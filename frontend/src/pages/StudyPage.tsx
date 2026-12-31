import { useQuery } from '@tanstack/react-query'
import { Link, useParams, useSearchParams } from 'react-router-dom'

import { api } from '../api'
import { Axes, ErrorBox, Loading, Notice, Pager, Section, Specimen, fmtInt } from '../components'

export default function StudyPage() {
  const { accession = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const page = Number(params.get('page') ?? 1)

  const study = useQuery({ queryKey: ['study', accession], queryFn: () => api.study(accession) })
  const assays = useQuery({ queryKey: ['study-assays', accession], queryFn: () => api.studyAssays(accession) })
  const contrasts = useQuery({
    queryKey: ['study-contrasts', accession, page],
    queryFn: () => api.studyContrasts(accession, { page }),
  })

  if (study.isLoading) return <div className="page wrap"><Loading /></div>
  if (study.error) return <div className="page wrap"><ErrorBox error={study.error} /></div>
  if (!study.data) return null
  const s = study.data

  return (
    <div className="page wrap">
      <Specimen
        title={s.title || s.accession}
        lead={
          <>
            MetaboLights <span className="mono">{s.accession}</span>.{' '}
            <a href={`https://www.ebi.ac.uk/metabolights/${s.accession}`} rel="noreferrer" target="_blank">
              Open the source record
            </a>
          </>
        }
        meta={[
          { label: 'blocks', value: s.n_assays },
          { label: 'contrasts', value: s.n_contrasts },
          { label: 'features', value: fmtInt(s.n_features) },
        ]}
      />

      <Section title="Study record">
        {s.abstract ? (
          <p style={{ maxWidth: '74ch' }}>{s.abstract}</p>
        ) : (
          <p className="quiet">No abstract was recorded in the ISA metadata for this accession.</p>
        )}
        <dl className="kv" style={{ marginTop: 22 }}>
          <dt>Polarity</dt>
          <dd className="mono">{s.polarity || '—'}</dd>
          <dt>Matrix</dt>
          <dd>{s.matrix || 'not stated'}</dd>
          <dt>Factors</dt>
          <dd>{s.factors ? s.factors.split(',').join(', ') : '—'}</dd>
          <dt>Exposure axes</dt>
          <dd>
            <Axes blob={s.axes} />
          </dd>
        </dl>
      </Section>

      <Section title="Analysis blocks" hint="Contrasts are formed only inside a single block.">
        {assays.isLoading ? (
          <Loading />
        ) : assays.error ? (
          <ErrorBox error={assays.error} />
        ) : (
          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th>Block</th>
                  <th>Polarity</th>
                  <th>Fraction</th>
                  <th>Matrix</th>
                  <th className="n">Features</th>
                  <th className="n">Contrasts</th>
                </tr>
              </thead>
              <tbody>
                {assays.data?.map((a) => (
                  <tr key={a.block}>
                    <td className="mono">{a.block}</td>
                    <td>{a.polarity}</td>
                    <td>{a.fraction}</td>
                    <td>{a.matrix}</td>
                    <td className="n">{fmtInt(a.n_features)}</td>
                    <td className="n">{a.n_contrasts}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section title="Contrasts">
        {contrasts.isLoading ? (
          <Loading />
        ) : contrasts.error ? (
          <ErrorBox error={contrasts.error} />
        ) : contrasts.data && contrasts.data.results.length === 0 ? (
          <p className="empty">This study has no scored contrast in the release.</p>
        ) : (
          <>
            <div className="table-scroll">
              <table className="data">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Group A</th>
                    <th>Group B</th>
                    <th className="n">n</th>
                    <th className="n">q&lt;0.05</th>
                    <th>Axes</th>
                    <th>Status</th>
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
                      <td style={{ maxWidth: '24ch' }}>{c.group_a}</td>
                      <td style={{ maxWidth: '24ch' }}>{c.group_b}</td>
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
                          <span className="tag warn">detail pending</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {contrasts.data ? (
              <Pager
                page={contrasts.data}
                onPage={(n) => {
                  const next = new URLSearchParams(params)
                  next.set('page', String(n))
                  setParams(next)
                }}
                noun="contrasts"
              />
            ) : null}
          </>
        )}
      </Section>

      {contrasts.data && contrasts.data.results.some((c) => !c.has_targets) ? (
        <Notice>
          Some contrasts in this study carry no enzyme detail in release 2026.11. Their group pair and
          sample sizes are correct; only the per-enzyme scores are missing.
        </Notice>
      ) : null}
    </div>
  )
}
