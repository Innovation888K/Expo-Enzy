#!/usr/bin/env python3
"""Normalise the ES&T delivery mirror into CSVs that the Django importer loads.

Source of truth:
  data/exptarget_db.sqlite        assay / contrast / target / exposure_axis /
                                  contrast_axis / axis_targets / enzyme_recurrence
  data/*.tsv                      derived statistics produced by node2
  data/moa_benchmark/ml_studies.jsonl   MetaboLights study titles and abstracts
  data/ec_names.json              ExPASy names, produced by fetch_ec_names.py

Output (data/out/):
  study.csv assay.csv contrast.csv contrast_axis.csv axis.csv
  enzyme.csv enzyme_axis.csv core_target.csv core_axis_count.csv
  dose_curve.csv target.csv.gz meta.json

The LOO, identity and cross-study statistics are folded into enzyme.csv and
core_target.csv rather than exported as their own files.
"""
import csv
import gzip
import json
import math
import os
import re
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'out')

EC_CLASS = {
    '1': 'Oxidoreductases',
    '2': 'Transferases',
    '3': 'Hydrolases',
    '4': 'Lyases',
    '5': 'Isomerases',
    '6': 'Ligases',
    '7': 'Translocases',
}

# The ISA axis labels were curated in Chinese upstream. The site is English,
# and "药物/临床化合物" cannot be used as a URL segment (the slash is decoded
# before Django routes), so every axis gets an ASCII slug and an English label.
AXES = {
    '药物/临床化合物': ('drugs-clinical', 'Drugs / clinical compounds'),
    '生长/生理状态': ('growth-physiology', 'Growth / physiological state'),
    '未归类': ('unclassified', 'Unclassified'),
    '培养/实验处理': ('culture-treatment', 'Culture / experimental treatment'),
    '饮食/营养干预': ('diet-nutrition', 'Diet / nutritional intervention'),
    '病原/微生物挑战': ('pathogen-challenge', 'Pathogen / microbial challenge'),
    '代谢物/营养素补充': ('metabolite-supplement', 'Metabolite / nutrient supplementation'),
    '农药/环境化学品': ('pesticide-environment', 'Pesticide / environmental chemical'),
    '环境介质/生态': ('environment-ecology', 'Environmental media / ecology'),
    '矿物质/元素补充': ('mineral-supplement', 'Mineral / element supplementation'),
    '疫苗/免疫刺激': ('vaccine-immune', 'Vaccine / immune stimulation'),
    '生殖/育种性状': ('reproduction-breeding', 'Reproduction / breeding trait'),
    '物理因素/辐射': ('physical-radiation', 'Physical factor / radiation'),
}


# Labels that appear in almost every study and therefore say nothing about why
# a contrast landed on a particular axis. They are skipped when picking the
# example labels shown next to each axis.
GENERIC_LABELS = {
    'control', 'controls', 'none', 'sham', 'wt', 'group', 'groupa', 'groupb',
    'positive control', 'negative control', 'vehicle', 'untreated', 'normal',
    'mock', 'na', 'n/a', 'pbs', 'water', 'sample', 'blank', 'standard', 'pool',
    'yes', 'no', 'high', 'low',
}
# Words that carry no group identity on their own; a label made only of these
# ("Untreated (Control)") is dropped, but "PBS + Cortisone acetate" survives on
# the strength of "cortisone".
GENERIC_WORDS = {'control', 'controls', 'vehicle', 'untreated', 'mock', 'sham'}

TOKEN = re.compile(r'[\s/,;+()\[\]_\-]+')
# A dose and a unit ("0.5mM", "10 mg/kg") names a level, not a group.
DOSE_ONLY = re.compile(r'^[\d.,\s]*\s*(mM|µM|uM|nM|mg|kg|ml|g|L|%|h|d|min|M|m)?'
                       r'\s*[\d.,\s]*$', re.I)


def obvious_label(label):
    """True when a group label reads as a biological group rather than a
    leftover metadata path such as ``group_candidate::sample::Factor Value[Ab``
    or a bare study code such as ``TRF-4``."""
    label = (label or '').strip()
    if not label or len(label) > 70:
        return False
    if '::' in label:
        return False
    words = [w for w in TOKEN.split(label) if w and w.lower() not in GENERIC_WORDS]
    if not words or DOSE_ONLY.match(label):
        return False
    # Require one real word (three letters, with a lowercase letter) so study
    # codes and bare abbreviations do not become the headline example.
    return any(len(w) >= 3 and any(c.islower() for c in w) for w in words)


def ec_name(ec, names):
    """ExPASy name, with transferred entries rewritten as "transferred to X".

    About 80 EC numbers in this universe were merged into another number. The
    ExPASy title reads "Transferred entry: 7.6.22"; spelling that out makes the
    row readable and keeps the site from implying the enzyme still exists
    under the old number.
    """
    name = (names.get(ec) or {}).get('name') or ''
    if name.startswith('Transferred entry:'):
        target = name.split(':', 1)[1].strip()
        return 'Transferred to %s' % target
    return name


def rows(path):
    with open(path, newline='', encoding='utf-8') as fh:
        return list(csv.DictReader(fh, delimiter='\t'))


def num(value, default=None):
    if value in (None, ''):
        return default
    try:
        value = float(value)
    except ValueError:
        return default
    # Upstream emits nan/inf where a statistic is undefined. JSON has no way to
    # carry either, so they are treated as missing all the way through.
    return value if math.isfinite(value) else default


def write(name, header, records):
    path = os.path.join(OUT, name)
    with open(path, 'w', newline='\n', encoding='utf-8') as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(records)
    print('%-24s %8d rows' % (name, len(records)))


def main():
    os.makedirs(OUT, exist_ok=True)
    db = sqlite3.connect(os.path.join(DATA, 'exptarget_db.sqlite'))
    db.row_factory = sqlite3.Row

    # ---------------------------------------------------------------- studies
    ml = {}
    ml_path = os.path.join(DATA, 'moa_benchmark', 'ml_studies.jsonl')
    for line in open(ml_path, encoding='utf-8'):
        rec = json.loads(line)
        ml[rec['accession']] = rec

    assay = [dict(r) for r in db.execute('select * from assay')]
    per_study = {}
    for a in assay:
        s = per_study.setdefault(a['study'], {'assays': 0, 'contrasts': 0, 'features': 0,
                                              'polarity': set(), 'matrix': set(), 'factor': set()})
        s['assays'] += 1
        s['contrasts'] += a['n_contrasts'] or 0
        s['features'] += a['n_features'] or 0
        s['polarity'].add(a['polarity'])
        s['matrix'].add(a['matrix'])
        s['factor'].add(a['factor'].split('[')[-1].rstrip(']') if a['factor'] else '')

    study_rows = []
    for acc in sorted(per_study):
        s = per_study[acc]
        meta = ml.get(acc, {})
        axes = sorted({ax for (ax,) in db.execute(
            'select distinct ca.axes from contrast_axis ca join contrast c '
            'on ca.block=c.block and ca.group_a=c.group_a and ca.group_b=c.group_b '
            'join assay a on a.block=c.block where a.study=?', (acc,))})
        axis_set = set()
        for blob in axes:
            axis_set.update(AXES[x][0] for x in blob.split('|') if x in AXES)
        study_rows.append([
            acc,
            (meta.get('title') or '').strip(),
            (meta.get('description') or '').strip(),
            s['assays'], s['contrasts'], s['features'],
            ','.join(sorted(x for x in s['polarity'] if x)),
            ','.join(sorted(x for x in s['matrix'] if x)),
            ','.join(sorted(x for x in s['factor'] if x)),
            '|'.join(sorted(axis_set)),
            int(bool(meta)),
        ])
    write('study.csv',
          ['accession', 'title', 'abstract', 'n_assays', 'n_contrasts', 'n_features',
           'polarity', 'matrix', 'factors', 'axes', 'has_metadata'], study_rows)

    # ----------------------------------------------------------------- assays
    write('assay.csv',
          ['block', 'study', 'polarity', 'fraction', 'matrix', 'factor', 'n_contrasts', 'n_features'],
          [[a['block'], a['study'], a['polarity'], a['fraction'], a['matrix'], a['factor'],
            a['n_contrasts'], a['n_features']] for a in assay])

    def slug_axes(blob):
        return '|'.join(sorted({AXES[ax][0] for ax in (blob or '').split('|')
                                if ax in AXES}))

    # -------------------------------------------------------------- contrasts
    scored = {r[0] for r in db.execute('select distinct contrast_id from target')}
    axis_of = {}
    for r in db.execute('select block, group_a, group_b, axes, subtype from contrast_axis'):
        axis_of[(r['block'], r['group_a'], r['group_b'])] = (r['axes'], r['subtype'])
    contrast_rows = []
    for c in db.execute('select * from contrast'):
        key = (c['block'], c['group_a'], c['group_b'])
        axes, subtype = axis_of.get(key, ('', ''))
        contrast_rows.append([
            c['contrast_id'], c['block'], c['group_a'], c['group_b'], c['n_a'], c['n_b'],
            c['baseline'] or '', c['orientation'], c['factor'] or '', c['matrix'] or '',
            c['n_features'], c['n_matched'], c['n_ref'], c['n_sig_q05'],
            slug_axes(axes), subtype or '', 1 if c['contrast_id'] in scored else 0,
        ])
    write('contrast.csv',
          ['contrast_id', 'block', 'group_a', 'group_b', 'n_a', 'n_b', 'baseline', 'orientation',
           'factor', 'matrix', 'n_features', 'n_matched', 'n_ref', 'n_sig_q05',
           'axes', 'subtype', 'has_targets'], contrast_rows)

    ca_rows = []
    for r in db.execute('select block, group_a, group_b, axes from contrast_axis'):
        for ax in (r['axes'] or '').split('|'):
            if ax in AXES:
                ca_rows.append([r['block'], r['group_a'], r['group_b'], AXES[ax][0]])
    write('contrast_axis.csv', ['block', 'group_a', 'group_b', 'axis'], ca_rows)

    # ------------------------------------------------------------------ axes
    # Examples are the contrast group labels that earned the axis its
    # classification. The upstream dump also lists raw metadata paths
    # (group_candidate::sample::Factor Value[...]); those are dropped because a
    # reader cannot tell what they mean, and the axis detail page shows the
    # actual contrasts anyway.
    examples = {}
    totals = {}
    for r in db.execute('''select ca.axes, c.group_a, c.group_b, count(*) n
                           from contrast_axis ca join contrast c
                           on ca.block=c.block and ca.group_a=c.group_a and ca.group_b=c.group_b
                           group by ca.axes, c.group_a, c.group_b'''):
        for ax in (r['axes'] or '').split('|'):
            bucket = examples.setdefault(ax, {})
            for label in (r['group_a'], r['group_b']):
                if obvious_label(label) and label.lower() not in GENERIC_LABELS:
                    bucket[label] = bucket.get(label, 0) + r['n']
                    totals[label] = totals.get(label, 0) + r['n']
    axis_rows = []
    for r in db.execute('select * from exposure_axis order by n_contrasts desc'):
        slug, label = AXES.get(r['axis'], (None, None))
        if slug is None:
            continue
        # Rank by how characteristic a label is of this axis (share of its
        # occurrences that land here), preferring labels used at least three
        # times so one-off study codes such as "TRF-8" do not become the
        # headline example.
        ranked = sorted(examples.get(r['axis'], {}).items(),
                        key=lambda kv: (kv[1] < 3, -(kv[1] / totals[kv[0]]), -kv[1], kv[0]))
        picked = [name for name, _ in ranked[:6]]
        axis_rows.append([slug, label, r['axis'], r['n_contrasts'], '; '.join(picked)])
    write('axis.csv', ['slug', 'label', 'source_label', 'n_contrasts', 'examples'], axis_rows)

    # --------------------------------------------------------------- enzymes
    ec_names = {}
    ec_path = os.path.join(DATA, 'ec_names.json')
    if os.path.exists(ec_path):
        ec_names = json.load(open(ec_path, encoding='utf-8'))

    recurrence = {r['enzyme']: (r['sig_contrasts'], r['sig_studies'])
                  for r in db.execute('select * from enzyme_recurrence')}
    # enzyme_recurrence stores only enzymes with q<0.05 somewhere, so the
    # target table is the authority on the enzyme universe (1,126 rows).
    universe = sorted({r[0] for r in db.execute('select distinct enzyme from target')}
                      | set(recurrence))
    top20 = {}
    for r in db.execute('select enzyme, count(*) n, count(distinct contrast_id) nc '
                        'from target where rank<=20 and score>-9999 group by enzyme'):
        top20[r['enzyme']] = (r['n'], r['nc'])
    studies_per_enzyme = {}
    for r in db.execute('''select t.enzyme, count(distinct a.study) s
                           from target t join contrast c using(contrast_id)
                           join assay a on a.block=c.block
                           where t.rank<=20 and t.score>-9999 group by t.enzyme'''):
        studies_per_enzyme[r['enzyme']] = r['s']

    def load_map(path, key='enzyme', fields=('deg_direct',)):
        out = {}
        if not os.path.exists(path):
            return out
        for r in rows(path):
            out[r[key]] = {f: num(r.get(f)) for f in fields}
        return out

    identity = load_map(os.path.join(DATA, 'anno_null_enzyme_z.tsv'),
                        fields=('deg_direct', 'obs_real', 'obs_shuffled',
                                'z_real_robust', 'z_shuffled_robust'))
    loo = load_map(os.path.join(DATA, 'deliverables', 'loo_enzyme_z.tsv'),
                   fields=('deg_direct', 'loo_min_z', 'loo_median_z', 'folds_z_ge_5',
                           'folds_total', 'halves_min_z', 'halves_pos_rate'))
    xstudy = load_map(os.path.join(DATA, 'xstudy_enzyme_delta.tsv'),
                      fields=('deg_direct', 'obs_real_paired', 'obs_shuffled_paired',
                              'log_likelihood_ratio'))
    core = {r['enzyme']: r for r in rows(os.path.join(DATA, 'core_targets.tsv'))}

    degree = {}
    for d in (identity, loo, xstudy):
        for ec, vals in d.items():
            if vals.get('deg_direct') is not None:
                degree[ec] = int(vals['deg_direct'])

    enzyme_rows = []
    for ec in universe:
        core_rec = core.get(ec, {})
        idn = identity.get(ec, {})
        lor = loo.get(ec, {})
        xs = xstudy.get(ec, {})
        n_top20, n_contrast_top20 = top20.get(ec, (0, 0))
        cls = ec.split('.')[0] if ec[0].isdigit() else ''
        enzyme_rows.append([
            ec,
            ec_name(ec, ec_names),
            EC_CLASS.get(cls, ''),
            cls,
            1 if re.search(r'-', ec) else 0,
            degree.get(ec),
            n_top20, n_contrast_top20, studies_per_enzyme.get(ec, 0),
            recurrence.get(ec, (0, 0))[0], recurrence.get(ec, (0, 0))[1],
            idn.get('z_real_robust'), idn.get('z_shuffled_robust'),
            idn.get('obs_real'), idn.get('obs_shuffled'),
            lor.get('loo_min_z'), lor.get('loo_median_z'),
            lor.get('folds_z_ge_5'), lor.get('folds_total'),
            lor.get('halves_min_z'), lor.get('halves_pos_rate'),
            xs.get('obs_real_paired'), xs.get('obs_shuffled_paired'),
            xs.get('log_likelihood_ratio'),
            1 if core_rec else 0,
            core_rec.get('tier', ''),
            core_rec.get('identity_class', ''),
            core_rec.get('robust_z'),
            '|'.join(AXES[a.split(':')[0].strip()][0] for a in core_rec.get('top_axes', '').split(';')
                     if a.split(':')[0].strip() in AXES),
        ])
    write('enzyme.csv',
          ['ec', 'name', 'ec_class', 'ec_class_no', 'is_partial', 'degree',
           'n_top20', 'n_contrasts_top20', 'n_studies_top20',
           'sig_contrasts', 'sig_studies',
           'z_identity', 'z_shuffled', 'obs_real', 'obs_shuffled',
           'loo_min_z', 'loo_median_z', 'loo_folds_ge5', 'loo_folds',
           'halves_min_z', 'halves_pos_rate',
           'paired_real', 'paired_shuffled', 'llr',
           'is_core', 'tier', 'identity_class', 'core_z', 'core_axes'], enzyme_rows)

    ea_rows = [[AXES[r['axis']][0], r['enzyme'], r['n_blocks_rank20']]
               for r in db.execute('select * from axis_targets order by axis, n_blocks_rank20 desc')
               if r['axis'] in AXES]
    write('enzyme_axis.csv', ['axis', 'enzyme', 'n_blocks_rank20'], ea_rows)

    # ------------------------------------------------------------ core tables
    core_rows = [[r['enzyme'], r['deg_direct'], r['observed_top20_all'], r['robust_z'],
                  r['loo_min_z'], r['halves_min_z'], r['halves_pos_rate'], r['obs_real_paired'],
                  r['obs_shuffled_paired'], r['delta_z'], r['identity_class'], r['tier'],
                  r['n_contrasts_top20'], r['n_studies'], r['n_axes_robust'],
                  '; '.join('%s: %s' % (AXES[a.split(':')[0].strip()][1], a.split(':', 1)[1].strip())
                            for a in (r['top_axes'] or '').split(';')
                            if a.split(':')[0].strip() in AXES),
                  r['blocks_ge5_levels'], r['blocks_monotone_p05'], r['median_abs_tau_ge5']]
                 for r in rows(os.path.join(DATA, 'core_targets.tsv'))]
    write('core_target.csv',
          ['ec', 'degree', 'observed_top20', 'robust_z', 'loo_min_z', 'halves_min_z',
           'halves_pos_rate', 'paired_real', 'paired_shuffled', 'delta_z', 'identity_class',
           'tier', 'n_contrasts_top20', 'n_studies', 'n_axes', 'top_axes',
           'blocks_ge5_levels', 'blocks_monotone_p05', 'median_abs_tau_ge5'], core_rows)

    write('core_axis_count.csv', ['enzyme', 'axis', 'n_contrasts'],
          [[r['enzyme'], AXES[r['axis']][0], r['n_contrasts']]
           for r in rows(os.path.join(DATA, 'core_axis_counts.tsv'))
           if r['axis'] in AXES])

    write('dose_curve.csv',
          ['enzyme', 'tier', 'block', 'level', 'score', 'n_levels', 'kendall_tau', 'mid_p'],
          [[r['enzyme'], r['tier'], r['block'], r['level'], r['score'], r['n_levels'],
            r['kendall_tau'], r['mid_p']]
           for r in rows(os.path.join(DATA, 'core_dose_curves.tsv'))])

    # ---------------------------------------------- targets, streamed to gzip
    path = os.path.join(OUT, 'target.csv.gz')
    n = 0
    with gzip.open(path, 'wt', newline='\n', encoding='utf-8', compresslevel=6) as fh:
        w = csv.writer(fh)
        w.writerow(['contrast_id', 'enzyme', 'score', 'p', 'q', 'rank'])
        for r in db.execute('select contrast_id, enzyme, score, p, q, rank from target'):
            w.writerow([r['contrast_id'], r['enzyme'], round(r['score'], 6), r['p'], r['q'], r['rank']])
            n += 1
    print('%-24s %8d rows (gzip %.0f MB)' % ('target.csv.gz', n, os.path.getsize(path) / 1e6))

    # ------------------------------------------------------------- meta file
    meta = {
        'enzymes': len(universe),
        'assays': len(assay),
        'studies': len(per_study),
        'contrasts': len(contrast_rows),
        'scored_contrasts': len(scored),
        'target_rows': n,
        'axes': db.execute('select count(*) from exposure_axis').fetchone()[0],
        'core': len(core_rows),
        'ec_names': len(ec_names),
    }
    json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w'), indent=2)
    print(json.dumps(meta, indent=2))


if __name__ == '__main__':
    main()
