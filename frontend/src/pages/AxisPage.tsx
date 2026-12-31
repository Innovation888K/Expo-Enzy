import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { api } from '../api'
import { ErrorBox, Loading, Notice, Section, Specimen, fmtInt } from '../components'

export default function AxisPage() {
  const { name } = useParams()
  const navigate = useNavigate()
  const axes = useQuery({ queryKey: ['axes'], queryFn: api.axes })
  const active = useQuery({
    queryKey: ['axis', name],
    queryFn: () => api.axis(name as string),
    enabled: !!name,
  })
  const enzymes = useQuery({
    queryKey: ['axis-enzymes', name],
    queryFn: () => api.axisEnzymes(name as string, 50),
    enabled: !!name,
  })

  if (axes.isLoading) return <div className="page wrap"><Loading /></div>
  if (axes.error) return <div className="page wrap"><ErrorBox error={axes.error} /></div>

  const list = axes.data?.results ?? []
  const names = new Set(list.map((a) => a.slug))
  if (name && axes.data && !names.has(name)) {
    return (
      <div className="page wrap">
        <div className="empty">
          <h2 style={{ marginBottom: 10 }}>No such axis</h2>
          <p>
            &ldquo;{name}&rdquo; is not one of the thirteen curated categories. Pick one from the{' '}
            <Link to="/axes">axis index</Link>.
          </p>
        </div>
      </div>
    )
  }

  const current = list.find((a) => a.slug === name)

  return (
    <div className="page wrap">
      <Specimen
        title={current?.label ?? 'Exposure axes'}
        lead={
          name
            ? `Enzymes that lead this exposure category, ranked by the number of blocks in which they reached the top 20. The upstream label is ${current?.source_label ?? 'not recorded'}.`
            : 'Thirteen curated exposure categories. Group labels and study metadata were classified into these axes; contrasts without enough signal fall into the unclassified bucket and are labelled as such.'
        }
        meta={name ? [{ label: 'contrasts', value: fmtInt(current?.n_contrasts ?? 0) }]
                     : [{ label: 'axes', value: list.length }]}
      />

      {name ? null : (
        <div className="table-scroll" style={{ marginBottom: 40 }}>
          <table className="data">
            <thead>
              <tr>
                <th>Axis</th>
                <th className="n">Contrasts</th>
                <th>Example group labels</th>
              </tr>
            </thead>
            <tbody>
              {list.map((a) => (
                <tr key={a.slug}>
                  <td>
                    <button
                      type="button"
                      onClick={() => navigate(`/axes/${encodeURIComponent(a.slug)}`)}
                      style={{
                        background: 'none',
                        border: 0,
                        padding: 0,
                        font: 'inherit',
                        color: 'var(--real)',
                        cursor: 'pointer',
                        textAlign: 'left',
                      }}
                    >
                      {a.label}
                    </button>
                  </td>
                  <td className="n">{fmtInt(a.n_contrasts)}</td>
                  <td className="quiet" style={{ maxWidth: '52ch', fontSize: '0.75rem' }}>
                    {a.examples || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {name ? (
        <Section
          title={`Leading enzymes — ${current?.label ?? name}`}
          hint="Count is the number of analysis blocks in which the enzyme ranked in the top 20 for this axis."
        >
          {active.data && active.data.n_contrasts < 30 ? (
            <Notice>
              This axis covers only {active.data.n_contrasts} contrasts. Leading-enzyme counts here are
              descriptive; they are not powered for a separate significance claim.
            </Notice>
          ) : null}
          {enzymes.isLoading ? (
            <Loading />
          ) : enzymes.error ? (
            <ErrorBox error={enzymes.error} />
          ) : (
            <div className="table-scroll">
              <table className="data">
                <thead>
                  <tr>
                    <th>EC</th>
                    <th>Enzyme</th>
                    <th className="n">Blocks</th>
                    <th>Set</th>
                  </tr>
                </thead>
                <tbody>
                  {enzymes.data?.enzymes.map((e) => (
                    <tr key={e.ec} className={e.is_core ? 'is-core' : undefined}>
                      <td>
                        <Link to={`/enzymes/${encodeURIComponent(e.ec)}`} className="ec">
                          {e.ec}
                        </Link>
                      </td>
                      <td>{e.name || <span className="quiet">unnamed EC class</span>}</td>
                      <td className="n">{e.n_blocks_rank20}</td>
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
          )}
          <p style={{ marginTop: 18 }}>
            <Link to={`/contrasts?axis=${encodeURIComponent(name)}`}>Browse the contrasts on this axis</Link>
          </p>
        </Section>
      ) : null}
    </div>
  )
}
