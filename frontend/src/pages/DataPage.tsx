import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { api } from '../api'
import { ErrorBox, Loading, Notice, Section, Specimen, fmtInt, monthLabel } from '../components'

export default function DataPage() {
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })
  const axes = useQuery({ queryKey: ['axes'], queryFn: api.axes })

  return (
    <div className="page wrap">
      <Specimen
        title="The data"
        lead="Four scales, one snapshot: studies, analysis blocks, contrasts, and enzyme scores. Every level is browsable and every identifier is stable."
        meta={
          meta.data
            ? [
                { label: 'studies', value: fmtInt(meta.data.studies) },
                { label: 'blocks', value: fmtInt(meta.data.assays) },
                { label: 'contrasts', value: fmtInt(meta.data.contrasts) },
                { label: 'enzymes', value: fmtInt(meta.data.enzymes) },
              ]
            : undefined
        }
      />

      {meta.data ? (
        <Notice>
          {fmtInt(meta.data.scored_contrasts)} of {fmtInt(meta.data.contrasts)} contrasts carry full
          enzyme detail in this release. The remaining{' '}
          {fmtInt(meta.data.contrasts - meta.data.scored_contrasts)} are listed with their group pair
          and marked &ldquo;target detail pending&rdquo; on every page. They are never presented as
          having found no targets.
        </Notice>
      ) : null}

      <Section
        title="Studies"
        hint="442 MetaboLights accessions, each with the title and abstract recorded in the ISA metadata."
      >
        <p>
          A study contributes one analysis block per polarity or fraction it was acquired in. Studies
          with a single block and a single group pair contribute exactly one contrast; a large study
          can contribute dozens.
        </p>
        <p>
          <Link className="btn ghost" to="/studies">
            Browse studies
          </Link>
        </p>
      </Section>

      <Section
        title="Analysis blocks"
        hint="A block is one study × polarity × fraction. Contrasts are only formed inside a block."
      >
        <p>
          Blocks carry the number of features detected, the number that matched a metabolite, and the
          number that mapped onto the metabolic graph. Those three numbers are the honest measure of how
          much a block can support: a block with forty features and two matched metabolites is not
          equivalent evidence to one with 20,000 features and 3,000 matched metabolites.
        </p>
      </Section>

      <Section
        title="Contrasts"
        hint="3,151 scored, 863 awaiting target detail in this release."
      >
        <p>
          Each contrast is one unordered group pair with sample sizes, a baseline direction where the
          annotation supported one, and a count of how many enzymes cleared q &lt; 0.05. The direction
          labels come in two flavours: <span className="mono">keyword</span> where a control-like label
          was recognised, and <span className="mono">arbitrary</span> where the direction is a display
          choice only.
        </p>
        <p>
          <Link className="btn ghost" to="/contrasts">
            Browse contrasts
          </Link>
        </p>
      </Section>

      <Section
        title="Enzymes and targets"
        hint="1,126 enzymes scored in every contrast; 3.55 million target rows in this release."
      >
        <p>
          The enzyme universe is fixed across contrasts so that ranks are comparable. An enzyme without
          a usable substrate in a given contrast is recorded with a sentinel score and skipped by every
          aggregate on the site.
        </p>
        <p>
          <Link className="btn ghost" to="/enzymes">
            Browse the enzyme index
          </Link>
        </p>
      </Section>

      <Section title="Exposure axes" hint="Thirteen curated categories assigned from group labels and study metadata.">
        {axes.isLoading ? (
          <Loading />
        ) : axes.error ? (
          <ErrorBox error={axes.error} />
        ) : (
          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th>Axis</th>
                  <th className="n">Contrasts</th>
                  <th>Leading enzymes</th>
                </tr>
              </thead>
              <tbody>
                {axes.data?.results.map((a) => (
                  <tr key={a.slug}>
                    <td>
                      <Link to={`/axes/${encodeURIComponent(a.slug)}`}>{a.label}</Link>
                    </td>
                    <td className="n">{fmtInt(a.n_contrasts)}</td>
                    <td className="mono" style={{ fontSize: '0.75rem' }}>
                      {a.examples || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section title="Release history">
        {meta.isLoading ? (
          <Loading />
        ) : meta.data ? (
          <dl className="kv">
            {meta.data.releases.map((r) => (
              <div key={r.name} style={{ display: 'contents' }}>
                <dt>{r.name}</dt>
                <dd>
                  {monthLabel(r.date)}. {r.note}
                </dd>
              </div>
            ))}
          </dl>
        ) : null}
        <p className="quiet">
          Releases are immutable. A correction produces a new release with a new date rather than
          editing rows in place.
        </p>
      </Section>
    </div>
  )
}
