import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { api, downloadUrl } from '../api'
import { ErrorBox, Loading, Section, Specimen, fmtInt } from '../components'

export default function DownloadPage() {
  const list = useQuery({ queryKey: ['download-list'], queryFn: api.downloadList })
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta })

  const sizes: Record<string, string> = {
    contrasts: '~1 MB',
    enzymes: '~120 KB',
    'core-targets': '~12 KB',
    'targets-top20': '~6 MB',
  }

  return (
    <div className="page wrap">
      <Specimen
        title="Download"
        lead="Plain CSV, one header row, UTF-8, no quoting surprises. Every export is regenerated from the same release the site reads."
        meta={[{ label: 'license', value: 'CC BY 4.0' }]}
      />

      <Section title="Files">
        {list.isLoading ? (
          <Loading />
        ) : list.error ? (
          <ErrorBox error={list.error} />
        ) : (
          <div className="table-scroll">
            <table className="data">
              <thead>
                <tr>
                  <th>Dataset</th>
                  <th>Contents</th>
                  <th className="n">Size</th>
                  <th>Download</th>
                </tr>
              </thead>
              <tbody>
                {list.data?.map((d) => (
                  <tr key={d.slug}>
                    <td className="mono">{d.slug}.csv</td>
                    <td style={{ maxWidth: '52ch' }}>{d.description}</td>
                    <td className="n quiet">{sizes[d.slug] ?? '—'}</td>
                    <td>
                      <a className="btn ghost" href={downloadUrl(d.slug)} style={{ padding: '3px 10px', fontSize: '0.75rem' }}>
                        Download
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="quiet" style={{ marginTop: 18, fontSize: 'var(--step--1)' }}>
          Bulk downloads are rate limited per address. For repeated access, cache the file rather than
          re-downloading; releases are immutable, so a copy stays valid indefinitely.
        </p>
      </Section>

      <Section title="Column reference">
        <dl className="kv">
          <dt>contrast_id</dt>
          <dd>Stable integer identifier for a contrast. Use this in citations and bug reports.</dd>
          <dt>block</dt>
          <dd>Study × polarity × fraction. All contrasts form inside one block.</dd>
          <dt>has_targets</dt>
          <dd>
            1 when the contrast has full enzyme detail; 0 when only the group pair is available. A zero
            here never means zero targets.
          </dd>
          <dt>score</dt>
          <dd>
            MetTD enrichment score. Values at or below −9999 are sentinels meaning no usable substrate.
          </dd>
          <dt>q</dt>
          <dd>
            BH-FDR adjusted p. Saturated in this design; secondary to rank. Not exported in the top-20
            file because every row there is already rank-bounded.
          </dd>
          <dt>degree</dt>
          <dd>Direct substrate neighbours of the enzyme in the MetTD graph.</dd>
          <dt>is_core / tier</dt>
          <dd>Membership in the 86-enzyme core set and its descriptive tier.</dd>
        </dl>
      </Section>

      <Section title="License and attribution">
        <p>
          The data are released under{' '}
          <a href="https://creativecommons.org/licenses/by/4.0/">Creative Commons Attribution 4.0</a>.
          You may redistribute and adapt them commercially or not, provided you give appropriate credit.
        </p>
        <p className="mono" style={{ fontSize: '0.78rem', background: 'var(--paper-raised)', padding: '14px 18px', borderLeft: '2px solid var(--rule-strong)' }}>
          ExpoEnzy, release 2026.11 (CC BY 4.0). MetTD enzyme target scores from{' '}
          {meta.data ? fmtInt(meta.data.contrasts) : '4,014'} metabolomics contrasts.
        </p>
        <p className="quiet">
          Source peak tables and MetaboLights metadata keep their original licenses; only the derived
          scores produced in this project are covered by the statement above. See the{' '}
          <Link to="/about">about page</Link> for the pipeline provenance.
        </p>
      </Section>
    </div>
  )
}
