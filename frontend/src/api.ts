/** Thin typed client for the read-only atlas API. */

export type Page<T> = {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export type Study = {
  accession: string
  title: string
  n_assays: number
  n_contrasts: number
  polarity: string
  axes: string
  abstract?: string
  n_features?: number
  matrix?: string
  factors?: string
  has_metadata?: boolean
}

export type Assay = {
  block: string
  study_accession: string
  polarity: string
  fraction: string
  matrix: string
  factor: string
  n_contrasts: number
  n_features: number
}

export type Contrast = {
  contrast_id: number
  block_id: string
  study: string
  polarity: string
  group_a: string
  group_b: string
  n_a: number
  n_b: number
  axes: string
  matrix: string
  n_sig_q05: number
  has_targets: boolean
  baseline?: string
  orientation?: string
  factor?: string
  n_features?: number
  n_matched?: number
  n_ref?: number
  subtype?: string
}

export type Enzyme = {
  ec: string
  name: string
  ec_class: string
  ec_class_no?: string
  is_partial: boolean
  degree: number | null
  n_top20: number
  n_contrasts_top20: number
  n_studies_top20: number
  is_core: boolean
  tier: string
  identity_class: string
  core_z: number | null
  sig_contrasts?: number
  sig_studies?: number
  z_identity?: number | null
  z_shuffled?: number | null
  obs_real?: number | null
  obs_shuffled?: number | null
  loo_min_z?: number | null
  loo_median_z?: number | null
  loo_folds_ge5?: number | null
  loo_folds?: number | null
  halves_min_z?: number | null
  halves_pos_rate?: number | null
  paired_real?: number | null
  paired_shuffled?: number | null
  llr?: number | null
  core_axes?: string
  core_detail?: CoreTarget | null
  axes?: { axis: string; label: string; n_blocks_rank20: number }[]
}

export type CoreTarget = {
  enzyme_id: string
  name: string
  degree: number | null
  observed_top20: number
  robust_z: number
  loo_min_z: number
  halves_min_z: number
  halves_pos_rate: number
  paired_real: number
  paired_shuffled: number
  delta_z: number
  identity_class: string
  tier: string
  n_contrasts_top20: number
  n_studies: number
  n_axes: number
  top_axes: string
  blocks_ge5_levels: number
  blocks_monotone_p05: number
  median_abs_tau_ge5: number
}

export type Target = {
  enzyme_id: string
  enzyme_name: string
  enzyme_is_core: boolean
  score: number
  p: number
  q: number
  rank: number
}

export type Axis = {
  slug: string
  label: string
  source_label: string
  n_contrasts: number
  examples: string
}

export type EnzymeContrast = {
  contrast_id: number
  block: string
  study: string
  group_a: string
  group_b: string
  axes: string
  matrix: string
  score: number
  q: number
  rank: number
}

export type DosePoint = {
  enzyme_id: string
  block: string
  level: number
  score: number
  n_levels: number
  kendall_tau: number
  mid_p: number
}

export type FigureRec = {
  slug: string
  title: string
  caption: string
  section: string
  order: number
  file: string
  url: string
}

export type Meta = {
  studies: number
  assays: number
  contrasts: number
  scored_contrasts: number
  enzymes: number
  core_targets: number
  axes: number
  target_rows: number
  license: string
  releases: { name: string; date: string; note: string }[]
}

const BASE = import.meta.env.VITE_API_BASE ?? '/api'

async function get<T>(path: string, params?: Record<string, string | number | undefined>): Promise<T> {
  const url = new URL(BASE + path, window.location.origin)
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== '') url.searchParams.set(k, String(v))
    }
  }
  const res = await fetch(url.toString(), { headers: { Accept: 'application/json' } })
  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`${res.status} ${res.statusText}${detail ? `: ${detail.slice(0, 200)}` : ''}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  meta: () => get<Meta>('/meta/'),
  releases: () => get<Record<string, unknown>>('/releases/'),
  figures: () => get<FigureRec[]>('/figures/'),
  studies: (p: Record<string, string | number | undefined>) => get<Page<Study>>('/studies/', p),
  study: (acc: string) => get<Study>(`/studies/${acc}/`),
  studyAssays: (acc: string) => get<Assay[]>(`/studies/${acc}/assays/`),
  studyContrasts: (acc: string, p: Record<string, string | number | undefined>) =>
    get<Page<Contrast>>(`/studies/${acc}/contrasts/`, p),
  contrasts: (p: Record<string, string | number | undefined>) => get<Page<Contrast>>('/contrasts/', p),
  contrast: (id: number) => get<Contrast>(`/contrasts/${id}/`),
  contrastTargets: (id: number, limit = 50) =>
    get<{ contrast_id: number; targets: Target[]; detail?: string; reason?: string }>(
      `/contrasts/${id}/targets/`,
      { limit },
    ),
  enzymes: (p: Record<string, string | number | undefined>) => get<Page<Enzyme>>('/enzymes/', p),
  enzyme: (ec: string) => get<Enzyme>(`/enzymes/${encodeURIComponent(ec)}/`),
  enzymeTargets: (ec: string, limit = 50) =>
    get<{ ec: string; contrasts: EnzymeContrast[] }>(`/enzymes/${encodeURIComponent(ec)}/targets/`, { limit }),
  enzymeDose: (ec: string) => get<DosePoint[]>(`/enzymes/${encodeURIComponent(ec)}/dose/`),
  axes: () => get<Page<Axis>>('/axes/', { page_size: 50 }),
  axis: (name: string) => get<Axis>(`/axes/${encodeURIComponent(name)}/`),
  axisEnzymes: (name: string, limit = 40) =>
    get<{ axis: string; label: string; enzymes: { ec: string; name: string; is_core: boolean; tier: string; n_blocks_rank20: number }[] }>(
      `/axes/${encodeURIComponent(name)}/enzymes/`,
      { limit },
    ),
  core: (p: Record<string, string | number | undefined>) => get<Page<CoreTarget>>('/core/', p),
  ladder: () => get<{ positions: number[] }>('/core/ladder/'),
  downloadList: () =>
    get<{ slug: string; description: string; url: string; license: string }[]>('/download/'),
}

export const downloadUrl = (slug: string) => `${BASE}/download/${slug}/`

/** Enzyme display: "EC 5.1.3.8" plus name when ExPASy supplied one. */
export function enzymeLabel(ec: string, name?: string) {
  return name ? name : ec
}
