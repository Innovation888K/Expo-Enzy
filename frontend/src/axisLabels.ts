/**
 * The exposure axes are curated upstream in Chinese and stored here by ASCII
 * slug, because one of the upstream labels contains a slash that cannot survive
 * as a URL segment. Every list row, contrast and enzyme carries only the slug,
 * so the readable titles live in this one map.
 */
export const AXIS_LABELS: Record<string, string> = {
  'drugs-clinical': 'Drugs / clinical compounds',
  'growth-physiology': 'Growth / physiological state',
  unclassified: 'Unclassified',
  'culture-treatment': 'Culture / experimental treatment',
  'diet-nutrition': 'Diet / nutritional intervention',
  'pathogen-challenge': 'Pathogen / microbial challenge',
  'metabolite-supplement': 'Metabolite / nutrient supplementation',
  'pesticide-environment': 'Pesticide / environmental chemical',
  'environment-ecology': 'Environmental media / ecology',
  'mineral-supplement': 'Mineral / element supplementation',
  'vaccine-immune': 'Vaccine / immune stimulation',
  'reproduction-breeding': 'Reproduction / breeding trait',
  'physical-radiation': 'Physical factor / radiation',
}

export const axisLabel = (slug: string) => AXIS_LABELS[slug] ?? slug
