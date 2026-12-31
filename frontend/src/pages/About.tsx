import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { api } from '../api'
import { ErrorBox, Loading, Section, Specimen, fmtInt } from '../components'

export default function About() {
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })

  return (
    <div className="page wrap">
      <Specimen
        title="About this atlas"
        lead="A read-only mirror of the MetTD exposure-target analysis. It exists so that every number in the accompanying paper can be checked against the rows that produced it."
        meta={
          meta.data
            ? [
                { label: 'release', value: '2026.11' },
                { label: 'contrasts', value: fmtInt(meta.data.contrasts) },
                { label: 'enzymes', value: fmtInt(meta.data.enzymes) },
              ]
            : undefined
        }
      />

      <Section title="What the database contains">
        <p>
          MetTD takes the differential metabolite list from a two-group metabolomics comparison and
          scores every enzyme in a fixed 1,126-enzyme universe against it. The score combines how many
          of the enzyme&rsquo;s substrates moved, in which direction, and how far. Each contrast gets a
          complete ranking, so an enzyme can be compared to its own behaviour in other studies rather
          than to an arbitrary significance threshold.
        </p>
        <p>
          Contrasts are only built inside one analysis block, meaning one study, one polarity, and one
          fraction, so matrix and instrument effects cancel before any scoring happens. Group pairs
          were read from the MetaboLights sample annotations; a tissue-consistency check drops pairs
          whose group names point at different organs.
        </p>
        <p className="quiet">
          A note on the threshold story, because it is the most common misreading: BH-FDR q values in
          this design saturate. Thousands of enzymes clear q &lt; 0.05 in a single contrast, which makes
          cross-contrast significance counts meaningless on their own. The database therefore reports
          q as a secondary column and builds every recurrence statistic on the per-contrast top 20.
        </p>
      </Section>

      <Section title="How to read a score">
        <dl className="kv">
          <dt>score</dt>
          <dd>
            Signed enrichment of an enzyme&rsquo;s substrate set in the contrast. Higher is stronger.
            A value at or below −9999 is a sentinel, not a score: the enzyme had no usable substrate in
            that contrast and is excluded from every ranking.
          </dd>
          <dt>rank</dt>
          <dd>
            Position within the contrast, 1 to 1,126. Rank 20 is the cut used throughout the site;
            recurrence means &ldquo;appeared in the top 20&rdquo;.
          </dd>
          <dt>degree</dt>
          <dd>
            Number of direct substrate neighbours of the enzyme in the metabolic graph. Median is 7,
            but it runs to 324, and that spread is what produces false recurrence.
          </dd>
          <dt>corrected z</dt>
          <dd>
            Observed recurrence against a degree-weighted null that samples enzymes with probability
            proportional to substrate count. Reported at the worst of four weighting exponents
            (α = 0.5, 1, 1.5, 2).
          </dd>
          <dt>identity class</dt>
          <dd>
            <em>identity only</em> means an enzyme recurs under real annotation and never under
            shuffled annotation. <em>identity excess</em> means it recurs more under real annotation
            than under the shuffled control, but does recur under both.
          </dd>
        </dl>
      </Section>

      <Section title="Provenance">
        <p>
          The scores come from a single deterministic pass of the MetTD core binary over every
          contrast, with a fixed seed, so recomputation gives identical values. The upstream peak
          tables come from a C reimplementation of the tidyMass preprocessing chain. Every analysis
          block that could not be scored carries a measured reason rather than being silently dropped;
          the accounting table closes at 1,255 blocks with zero unaccounted.
        </p>
        <p>
          Study titles and abstracts are read from the MetaboLights ISA metadata for each accession.
          Enzyme names come from the ExPASy ENZYME database. Partial EC numbers such as 5.4.4.- have no
          single accepted name and are shown with their class instead.
        </p>
        {meta.isLoading ? <Loading /> : meta.error ? <ErrorBox error={meta.error} /> : null}
      </Section>

      <Section title="Citing this resource">
        <p>
          The accompanying manuscript is in preparation and has not been peer reviewed. Until it is
          published, cite the atlas directly:
        </p>
        <p className="mono" style={{ fontSize: '0.8125rem', background: 'var(--paper-raised)', padding: '14px 18px', borderLeft: '2px solid var(--rule-strong)', maxWidth: '100%' }}>
          ExpoEnzy, release 2026.11. MetTD enzyme target scores from 4,014 metabolomics
          contrasts. 
          {/* Accessed {new Date().toISOString().slice(0, 10)}. */}
        </p>
        <p>
          Data are released under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
          Reuse requires attribution. See the <Link to="/download">download page</Link> for machine
          readable exports and column definitions.
        </p>
      </Section>

      <Section title="Corrections and contact">
        <p>
          This is a published snapshot, not a live calculation. If a row looks wrong, quote the contrast
          identifier and the enzyme EC number; both are stable across releases. Corrections are applied
          in a new release rather than in place, so a citation to 2026.11 will keep resolving to the
          same numbers.
        </p>
        <dl className="kv">
          <dt>correspondence</dt>
          <dd>
            Tengfei Xu, PhD &mdash; Principal Investigator, Xu Lab
            <br />
            <a href="mailto:tfxu@zju.edu.cn">tfxu@zju.edu.cn</a>
          </dd>
          <dt>affiliation</dt>
          <dd>
            College of Pharmaceutical Sciences
            <br />
            Zhejiang University
            <br />
            Hangzhou 310058, China
          </dd>
        </dl>
        <p className="quiet">
          The site is read-only by design. There are no accounts, no uploads, and no write endpoints.
        </p>
      </Section>
    </div>
  )
}
