import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { api } from '../api'
import { ErrorBox, Figure, Loading, Notice, Section, Specimen } from '../components'

export default function LimitationsPage() {
  const figures = useQuery({ queryKey: ['figures'], queryFn: api.figures })
  const appendix = figures.data?.filter((f) => f.section === 'appendix') ?? []

  return (
    <div className="page wrap">
      <Specimen
        title="Limitations and negative results"
        lead="Four analyses were run, failed their own controls, and are reported here rather than dropped. One of them closes off a whole class of claims about this method."
      />

      <Notice alert>
        <strong>This method does not recognise mode of action.</strong> A curated benchmark of 20
        pollutant–enzyme pairs produced zero recoveries. The median rank of a reference enzyme was
        1,024 out of 1,126 — worse than chance. Any figure, abstract, or slide that says otherwise is
        contradicted by these files.
      </Notice>

      <Section title="What failed, and the control that failed it">
        <div className="table-scroll">
          <table className="data">
            <thead>
              <tr>
                <th>Claim that cannot be made</th>
                <th>What refuted it</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Raw recurrence counts identify the strongest targets</td>
                <td>
                  Recurrence tracks substrate degree. After degree correction every one of the top 15
                  raw hubs falls below rank 1,000.
                </td>
              </tr>
              <tr>
                <td>Fingerprint clustering separates modes of action</td>
                <td>
                  The silhouette score under shuffled annotation is no lower than under real annotation.
                  Clustering is therefore an artifact of annotation depth.
                </td>
              </tr>
              <tr>
                <td>Fingerprints predict the exposure axis</td>
                <td>
                  Macro-F1 0.0977 on the paired set, below the permutation baseline of 0.1066.
                </td>
              </tr>
              <tr>
                <td>Axis enrichment is significant on its own</td>
                <td>
                  The shuffled column reaches z 10.49 against 7.73 for the real column.
                </td>
              </tr>
              <tr>
                <td>Target scores recover known mechanisms of action</td>
                <td>
                  20 testable curated pairs, zero hits, permutation hit rate 0.0, mis-paired control
                  0.0, reference enzymes ranked below chance.
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Why the mechanism benchmark fails structurally">
        <p>
          MetTD infers enzymes from endogenous metabolites moving through the HMDB enzyme–substrate
          graph. That works when a perturbation reshapes host metabolism. It cannot work when the
          exposure is a xenobiotic that has almost no graph presence: of 114,005 HMDB MS1 export
          records, perfluorooctanoate, bisphenol A, atrazine, chlorpyrifos, paraquat and nonylphenol have
          one record each and glyphosate has none, while carnitine has 103 and glucose 55.
        </p>
        <p>
          So an exposure can only appear in the data as its downstream host metabolites, and those are
          dominated by study design and physiology. A power check rules out the excuse that the test was
          simply underpowered: within each chemical&rsquo;s own contrast set between 20 and 54 enzymes
          reach z ≥ 5, far above the 2 to 5 percent chance rate. Zero recovery is below chance, not a
          failure to detect.
        </p>
      </Section>

      <Section title="Coverage that is still open">
        <p>
          In this release 863 of 4,014 contrasts carry no per-enzyme detail. They are listed, filtered,
          and flagged on every page. Filling them changes the core set: recurrence statistics and the
          leave-one-out analysis must be recomputed before any claim about set size is updated.
        </p>
        <p>
          Enzyme names come from ExPASy and are correct as of the release date, but the mapping from EC
          number to protein target was not independently verified against IUBMB entries. Before a
          target is taken into a wet-lab experiment, check the EC entry by hand.
        </p>
        <p className="quiet">
          Two known figure defects remain in the legacy appendix: one panel mixes quantities on a symlog
          axis, another can be misread as a stacked series. Both are flagged in the figure captions and
          will be redrawn for a future release.
        </p>
      </Section>

      <Section title="What this means for citing the atlas">
        <p>
          Cite the atlas for recurrence and identity, and for dose monotonicity where a design has at
          least four levels. Do not cite it as evidence that an exposure has a particular mode of action.
          The <Link to="/core">core target set</Link> is the part that survives every control; the{' '}
          <Link to="/enzymes">full index</Link> is useful for asking whether a specific enzyme was ever
          ranked, not for ranking enzymes against each other without the degree correction.
        </p>
      </Section>

      {figures.isLoading ? (
        <Loading />
      ) : figures.error ? (
        <ErrorBox error={figures.error} />
      ) : (
        <Section title="Appendix figures" hint="Published as produced. Captions note the known defects.">
          {appendix.map((f) => (
            <Figure key={f.slug} url={f.url} title={f.title} caption={f.caption} />
          ))}
        </Section>
      )}
    </div>
  )
}
