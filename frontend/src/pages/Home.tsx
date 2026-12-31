import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'

import { api } from '../api'
import { ErrorBox, Figure, Loading, Notice, Section, fmtInt } from '../components'

/**
 * The rank ladder is the site's signature element: twenty notches standing for
 * the top-20 cut the whole database is built on. On the home page it works as the
 * visual identity beside the search box, not as the main message.
 */
function RankLadder({ counts }: { counts: number[] }) {
  const max = Math.max(...counts, 1)
  return (
    <div>
      <div
        className="ladder"
        role="img"
        aria-label="Top-20 rank positions and the number of contrasts where each position was occupied by a core target"
      >
        {counts.map((n, i) => (
          <div
            key={i}
            className={`ladder-notch${n === 0 ? ' out' : ''}`}
            style={{ height: `${Math.max(8, (n / max) * 100)}%` }}
            title={`rank ${i + 1} · ${n} core hits`}
            tabIndex={0}
          >
            <span>
              rank {i + 1} · {n} core hits
            </span>
          </div>
        ))}
      </div>
      <div className="ladder-caption">
        <span>rank 1</span>
        <span>rank 20 — the cut used for every recurrence count</span>
      </div>
    </div>
  )
}

/**
 * Hero schematic: the route a contrast takes before it becomes a target claim.
 * Four narrowing bars carry the live release counts, and the inset states the
 * confounder the whole design is built around, substrate degree.
 */
function AtlasSchematic({ contrasts, enzymes, core }: { contrasts: number; enzymes: number; core: number }) {
  const bars = [
    { w: 300, y: 38, label: `${fmtInt(contrasts)} contrasts` },
    { w: 244, y: 80, label: `${fmtInt(enzymes)} enzymes scored` },
    { w: 188, y: 122, label: 'top 20 ranks kept' },
    { w: 128, y: 178, label: `${fmtInt(core)} core targets`, final: true },
  ]

  const spokes = (cx: number, cy: number, n: number, r0: number, r1: number) =>
    Array.from({ length: n }, (_, i) => {
      const a = (Math.PI * 2 * i) / n - Math.PI / 2
      return { x1: cx + Math.cos(a) * r0, y1: cy + Math.sin(a) * r0, x2: cx + Math.cos(a) * r1, y2: cy + Math.sin(a) * r1 }
    })

  return (
    <svg
      className="schematic"
      viewBox="0 0 560 212"
      role="img"
      aria-label="From contrasts to enzymes scored per contrast, to the top 20 ranks kept, to the core target set after substrate-degree correction. The inset contrasts a hub enzyme with many substrates against an identity-specific enzyme with two."
    >
      <text className="sc-kicker" x="0" y="15">
        FROM CONTRAST TO CORE SET
      </text>

      {bars.map((b) => (
        <g key={b.label}>
          <rect className={b.final ? 'sc-bar final' : 'sc-bar'} x="0" y={b.y} width={b.w} height="28" rx="2" />
          <text className="sc-bar-label" x="11" y={b.y + 18}>
            {b.label}
          </text>
        </g>
      ))}

      <line className="sc-rule" x1="0" y1="160" x2="300" y2="160" />
      <text className="sc-note" x="0" y="173">
        recurrence corrected for substrate degree
      </text>

      {spokes(372, 92, 9, 19, 33).map((s, i) => (
        <g key={`hub-${i}`}>
          <line className="sc-edge" x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} />
          <circle className="sc-dot" cx={s.x2} cy={s.y2} r="2.6" />
        </g>
      ))}
      <circle className="sc-node hub" cx="372" cy="92" r="16" />

      {spokes(478, 92, 2, 14, 27).map((s, i) => (
        <g key={`spec-${i}`}>
          <line className="sc-edge real" x1={s.x1} y1={s.y1} x2={s.x2} y2={s.y2} />
          <circle className="sc-dot real" cx={s.x2} cy={s.y2} r="2.6" />
        </g>
      ))}
      <circle className="sc-node" cx="478" cy="92" r="11" />

      <text className="sc-note" x="372" y="140" textAnchor="middle">
        hub
      </text>
      <text className="sc-note" x="478" y="140" textAnchor="middle">
        specific
      </text>
      <text className="sc-note" x="326" y="173">
        edges are substrate records
      </text>
    </svg>
  )
}

function ActionCard({
  to,
  kicker,
  title,
  text,
  cta,
}: {
  to: string
  kicker: string
  title: string
  text: string
  cta: string
}) {
  return (
    <Link to={to} className="action-card">
      <span className="kicker">{kicker}</span>
      <h3>{title}</h3>
      <p>{text}</p>
      <span className="cta">{cta}</span>
    </Link>
  )
}

export default function Home() {
  const navigate = useNavigate()
  const [query, setQuery] = useState('')

  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })
  const core = useQuery({ queryKey: ['core-home'], queryFn: () => api.core({ page_size: 6 }) })
  const axes = useQuery({ queryKey: ['axes'], queryFn: () => api.axes() })
  const figures = useQuery({ queryKey: ['figures'], queryFn: api.figures })
  const ladder = useQuery({ queryKey: ['ladder'], queryFn: api.ladder })

  const ladderCounts = ladder.data?.positions ?? Array(20).fill(0)
  const release = meta.data?.releases?.[0]
  const heroFigure = figures.data?.find((f) => f.slug === 'fig2-core')

  function search(e: React.FormEvent) {
    e.preventDefault()
    const q = query.trim()
    navigate(q ? `/enzymes?q=${encodeURIComponent(q)}` : '/enzymes')
  }

  return (
    <div>
      <section className="hero">
        <div className="wrap hero-inner">
          <div>
            <p className="eyebrow">
              ExpoEnzy{release ? ` · release ${release.name}` : ''}
            </p>
            <h1>Which enzyme does this metabolome keep pointing at?</h1>
            <p className="hero-sub">
              ExpoEnzy scores 1,126 enzymes in every two-group comparison of public
              metabolomics studies, then keeps only the targets that recur across studies once
              substrate degree is controlled. Search an enzyme, open a contrast, or run the same
              pipeline on your own files.
            </p>

            <form className="hero-search" onSubmit={search} role="search">
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="EC number or enzyme name, e.g. 3.7.1.3"
                aria-label="Search the enzyme index"
              />
              <button className="btn" type="submit">
                Search
              </button>
            </form>

            <div className="hero-actions">
              <Link className="btn ghost" to="/analyze">
                Upload your own data
              </Link>
              <Link className="btn ghost" to="/core">
                Browse core targets
              </Link>
              <Link className="btn ghost" to="/download">
                Download CSV
              </Link>
            </div>
          </div>

          <aside className="hero-side">
            {meta.data ? (
              <AtlasSchematic
                contrasts={meta.data.contrasts}
                enzymes={meta.data.enzymes}
                core={meta.data.core_targets}
              />
            ) : meta.isLoading ? (
              <Loading label="Reading the release summary" />
            ) : (
              <ErrorBox error={meta.error} />
            )}
            <p className="hero-side-note">
              Differential features are mapped onto the HMDB enzyme graph, MetTD scores every enzyme by
              its substrate set inside each contrast, and only recurrence across studies survives the
              hub structure of that graph.
            </p>
          </aside>
        </div>

        <div className="wrap">
          {meta.data ? (
            <div className="meta-strip hero-stats">
              <div>
                <b>{fmtInt(meta.data.studies)}</b>studies
              </div>
              <div>
                <b>{fmtInt(meta.data.assays)}</b>analysis blocks
              </div>
              <div>
                <b>{fmtInt(meta.data.contrasts)}</b>contrasts
              </div>
              <div>
                <b>{fmtInt(meta.data.enzymes)}</b>enzymes scored
              </div>
              <div>
                <b>{fmtInt(meta.data.core_targets)}</b>core targets
              </div>
              <div>
                <b>{(meta.data.target_rows / 1e6).toFixed(1)}M</b>target rows
              </div>
            </div>
          ) : null}
        </div>
      </section>

      <div className="wrap">
        <Section title="Start here" hint="Three ways into the same release. Everything below is reachable from any of them.">
          <div className="grid-3">
            <ActionCard
              to="/enzymes"
              kicker="Lookup"
              title="Enzyme index"
              text="Search by EC number or name, filter by class, core status and exposure axis, then read the identity control and leave-one-study-out evidence behind each rank."
              cta="Open the enzyme index"
            />
            <ActionCard
              to="/contrasts"
              kicker="Browse"
              title="Contrast browser"
              text="Every scored group pair, with its study, matrix, polarity, exposure axes and the ranked target table MetTD produced for it."
              cta="Browse contrasts"
            />
            <ActionCard
              to="/core"
              kicker="Result"
              title="Core target set"
              text="The enzyme set that recurs across studies after degree correction, tiered by evidence, with per-enzyme robustness statistics."
              cta="Open the core set"
            />
          </div>
        </Section>

        <Section title="Browse by exposure axis" hint="Curated categories grouping the contrasts in the release.">
          {axes.data ? (
            <div className="axis-chips">
              {axes.data.results.map((a) => (
                <Link key={a.slug} to={`/axes/${encodeURIComponent(a.slug)}`} className="axis-chip">
                  <span>{a.label}</span>
                  <b>{fmtInt(a.n_contrasts)}</b>
                </Link>
              ))}
            </div>
          ) : axes.isLoading ? (
            <Loading label="Loading exposure axes" />
          ) : (
            <ErrorBox error={axes.error} />
          )}
        </Section>

        {core.data ? (
          <Section
            title="Core targets at a glance"
            hint="Ordered by corrected z. The ladder shows how often each rank position from 1 to 20 was held by a core enzyme."
          >
            <div className="ladder-strip">
              <RankLadder counts={ladderCounts} />
            </div>
            <div className="table-scroll">
              <table className="data">
                <thead>
                  <tr>
                    <th>EC</th>
                    <th>Enzyme</th>
                    <th>Tier</th>
                    <th className="n">Degree</th>
                    <th className="n">Top-20 hits</th>
                    <th className="n">Studies</th>
                    <th className="n">Corrected z</th>
                  </tr>
                </thead>
                <tbody>
                  {core.data.results.map((c) => (
                    <tr key={c.enzyme_id}>
                      <td>
                        <Link to={`/enzymes/${encodeURIComponent(c.enzyme_id)}`} className="ec">
                          {c.enzyme_id}
                        </Link>
                      </td>
                      <td>{c.name || <span className="quiet">unnamed EC class</span>}</td>
                      <td>
                        <span className={`tag ${c.tier.toLowerCase()}`}>{c.tier}</span>
                      </td>
                      <td className="n">{c.degree ?? '—'}</td>
                      <td className="n">{c.observed_top20}</td>
                      <td className="n">{c.n_studies}</td>
                      <td className="n">{c.robust_z.toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p style={{ marginTop: 16 }}>
              <Link to="/core">All core targets</Link>
            </p>
          </Section>
        ) : null}

        <Section title="Run the same pipeline on your own data" hint="Two routes, identical peak extraction and scoring code underneath.">
          <div className="grid-2">
            <div className="tool-card">
              <h3>Server queue</h3>
              <p>
                Upload a zip containing <code>design.csv</code> plus mzML or mzXML files. Jobs run one
                at a time on a fixed budget of 4 CPU cores and 30 GB memory, and return the full result
                set: peak table, per-contrast MetTD scores, recurrence, degree-corrected hubs, figures,
                report and a single download zip.
              </p>
              <p>
                <Link className="btn" to="/analyze">
                  Upload and analyse
                </Link>
              </p>
            </div>
            <div className="tool-card">
              <h3>Local run</h3>
              <p>
                Keep the files on your own machine. The local page launches the bundled C preprocessing
                and MetTD binaries through a small helper, so nothing is uploaded. Native Windows and
                Linux binaries, and a downloadable bundle for headless use.
              </p>
              <p>
                <Link className="btn ghost" to="/local">
                  Run locally
                </Link>
              </p>
            </div>
          </div>
        </Section>

        <Section title="What the release supports" hint="Positive evidence, and the negative result that shapes how the atlas should be cited.">
          <div className="grid-3">
            <div className="finding">
              <span className="big">86</span>
              <h3>Core target set</h3>
              <p>
                Enzymes that recur across studies once substrate degree is controlled. All 42
                leave-one-study-out folds pass, with the worst fold z between 27 and 46.
              </p>
              <Link to="/core">See the list</Link>
            </div>
            <div className="finding">
              <span className="big">13</span>
              <h3>Identity-only targets</h3>
              <p>
                Thirteen core enzymes never recur when the metabolite annotation is shuffled. Target
                identity, not recurrence strength, is what real annotation buys.
              </p>
              <Link to="/core?identity=identity_only">Filter identity-only</Link>
            </div>
            <div className="finding">
              <span className="big">1.67×</span>
              <h3>Dose and time</h3>
              <p>
                1,032 of 12,353 testable enzyme-study units rise monotonically with dose or time,
                against 618 expected, p = 1.4e-55. Three-level designs are reported separately.
              </p>
              <Link to="/enzymes?ordering=-core_z">Open dose evidence</Link>
            </div>
          </div>
          <Notice alert>
            <strong>Mode-of-action recognition does not work here.</strong> Against 20 curated
            pollutant-enzyme pairs the recovery rate was zero, with a median reference-enzyme rank of
            1,024 of 1,126. The cause is structural: most xenobiotics have a single HMDB record and no
            enzyme edges, so exposure can only appear as downstream host metabolites.{' '}
            <Link to="/limitations">Read the full accounting</Link>.
          </Notice>
        </Section>

        {heroFigure ? (
          <Section title="Figures" hint="Published as produced, at original resolution.">
            <Figure url={heroFigure.url} title={heroFigure.title} caption={heroFigure.caption} />
          </Section>
        ) : figures.isLoading ? (
          <Loading label="Loading figures" />
        ) : null}

        {release ? (
          <Section title="Release">
            <p className="quiet">
              <code>{release.name}</code>, {release.date}. {release.note} Released under{' '}
              <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. See{' '}
              <Link to="/about">about the project</Link> for scope and provenance.
            </p>
          </Section>
        ) : null}
      </div>
    </div>
  )
}
