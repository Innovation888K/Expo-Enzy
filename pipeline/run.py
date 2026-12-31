#!/usr/bin/env python3
"""Reference C-pipeline adapter for uploaded jobs.

Usage: run.py <input-dir> <output-dir>

The input directory must contain design_resolved.tsv with columns
sample, group, polarity, block, file. The output directory receives
peak tables, MetTD scores, figures and an HTML report.

Environment:
  MSPROC_BIN   path to the C peak-extraction executable
  METTD_DIR    directory containing mettd_core, model_dist.bin,
               enzyme.csv, hmdb_ms1_export.csv and db_object.csv
"""
import array
import bisect
import csv
import json
import math
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

IN = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
(OUT / 'figures').mkdir(exist_ok=True)
(OUT / 'peak_tables').mkdir(exist_ok=True)
(OUT / 'scores').mkdir(exist_ok=True)

MSPROC = os.environ.get('MSPROC_BIN', '')
METTD_DIR = Path(os.environ.get('METTD_DIR', '/app/mettd'))
METTD = Path(os.environ.get('METTD_BIN', str(METTD_DIR / 'mettd_core')))
MODEL = METTD_DIR / 'model_dist.bin'
ENZYME = METTD_DIR / 'enzyme.csv'
HMDB = METTD_DIR / 'hmdb_ms1_export.csv'
DBO = METTD_DIR / 'db_object.csv'
PPM = float(os.environ.get('MS1_PPM', '15'))
MS2_PPM = float(os.environ.get('MS2_PPM', '15'))
CAND, MIN_N, MIN_REF = 5, 3, 10
SN = float(os.environ.get('SN_THRESHOLD', '5'))
NOISE = float(os.environ.get('NOISE', '500'))
PEAK_WIDTH_MIN = float(os.environ.get('PEAK_WIDTH_MIN', '5'))
PEAK_WIDTH_MAX = float(os.environ.get('PEAK_WIDTH_MAX', '30'))
RT_BW = float(os.environ.get('RT_BANDWIDTH', '5'))
MIN_FRACTION = float(os.environ.get('MIN_FRACTION', '0.2'))
THREADS = int(os.environ.get('THREADS', '4'))
PERMS = int(os.environ.get('PERMS', '5000'))
SEED = int(os.environ.get('SEED', '1'))
if MS2_PPM:
    print('note: ms2_ppm is recorded but the current MetTD path is MS1-only', file=sys.stderr)

if not MSPROC or not Path(MSPROC).exists():
    raise SystemExit('MSPROC_BIN is not set or does not exist')
for p in (METTD, MODEL, ENZYME, HMDB, DBO):
    if not p.exists():
        raise SystemExit(f'missing MetTD file: {p}')

design = pd.read_csv(IN / 'design_resolved.tsv', sep='\t')
required = {'sample', 'group', 'polarity', 'block', 'file'}
if not required.issubset(design.columns):
    raise SystemExit('design_resolved.tsv is missing required columns')

lab2rows = defaultdict(list)
with open(DBO, encoding='utf-8', errors='replace', newline='') as f:
    for rowno, r in enumerate(csv.DictReader(f), start=1):
        lab = (r.get('HMDB.ID') or '').strip()
        if lab:
            lab2rows[lab].append(rowno)
hm = []
with open(HMDB, encoding='utf-8', errors='replace', newline='') as f:
    for r in csv.DictReader(f):
        try:
            mz = float(r['mz'])
        except (ValueError, KeyError, TypeError):
            continue
        hm.append((mz, (r.get('Lab.ID') or '').strip()))
hm.sort()
MZ = [m for m, _ in hm]


def candidates(mzf):
    tol = mzf * PPM / 1e6
    i = bisect.bisect_left(MZ, mzf - tol)
    j = bisect.bisect_right(MZ, mzf + tol)
    if j - i > 400:
        j = i + 400
    hits = sorted(hm[i:j], key=lambda t: abs(t[0] - mzf))
    labs = []
    for _, lab in hits:
        if lab and lab not in labs:
            labs.append(lab)
        if len(labs) >= CAND:
            break
    return [x for x in labs if x in lab2rows]


def tmean(vals, k):
    m = sum(vals) / len(vals)
    if len(vals) < 3:
        return m
    var = sum((v - m) ** 2 for v in vals) / (len(vals) - 1)
    s = var ** 0.5
    band = [v for v in vals if m - k * s < v < m + k * s]
    return sum(band) / len(band) if band else m


def score_block(block, polarity, sub):
    tag_base = re.sub(r'[^A-Za-z0-9._-]', '_', f'{block}_{polarity}')
    bdir = OUT.parent / 'blocks' / tag_base
    pdir = OUT / 'peak_tables' / tag_base
    bdir.mkdir(parents=True, exist_ok=True)
    pdir.mkdir(parents=True, exist_ok=True)
    for _, r in sub.iterrows():
        src = IN / r['file']
        dst = bdir / r['file']
        if not dst.exists():
            dst.symlink_to(src)
    subprocess.run([
        MSPROC, str(bdir), polarity, str(pdir),
        '--ms1-ppm', str(PPM), '--ms2-ppm', str(MS2_PPM),
        '--sn', str(SN), '--noise', str(NOISE),
        '--peak-width-min', str(PEAK_WIDTH_MIN), '--peak-width-max', str(PEAK_WIDTH_MAX),
        '--rt-bw', str(RT_BW), '--min-fraction', str(MIN_FRACTION), '--threads', str(THREADS),
    ], check=True)
    tables = list(pdir.glob('*_peaktable.csv'))
    if not tables:
        raise RuntimeError(f'no peak table produced for {tag_base}')
    pt = pd.read_csv(tables[0])
    samples = list(pt.columns[3:])
    pt[samples] = pt[samples].fillna(0.0)
    pt.to_csv(OUT / 'peak_tables' / f'{tag_base}_peaktable.csv', index=False, float_format='%.10g')

    rows = []
    groups = sorted(sub['group'].unique())
    for i in range(len(groups)):
        for j in range(i + 1, len(groups)):
            ga, gb = groups[i], groups[j]
            sa = sub[sub.group == ga]['sample'].tolist()
            sb = sub[sub.group == gb]['sample'].tolist()
            if len(sa) < MIN_N or len(sb) < MIN_N:
                continue
            ia = [samples.index(s) for s in sa if s in samples]
            ib = [samples.index(s) for s in sb if s in samples]
            if len(ia) < MIN_N or len(ib) < MIN_N:
                continue
            base, mod = (ga, gb) if ga.lower() in {'control', 'ctl', 'vehicle', 'untreated'} else (
                gb, ga) if gb.lower() in {'control', 'ctl', 'vehicle', 'untreated'} else (ga, gb)
            ref = []
            nmatch = 0
            for _, feature in pt.iterrows():
                labs = candidates(float(feature['mz']))
                if not labs:
                    continue
                nodes = []
                for lab in labs:
                    nodes.extend(lab2rows[lab])
                if not nodes:
                    continue
                ma = tmean([float(feature.iloc[3 + k]) for k in ia], 1.96)
                mb = tmean([float(feature.iloc[3 + k]) for k in ib], 3.0)
                md = mb - ma if base == ga else ma - mb
                bm = ma if base == ga else mb
                fc = md / bm if bm else 0.0
                nmatch += 1
                ref.extend((nd, md, fc) for nd in nodes)
            tag = re.sub(r'[^A-Za-z0-9._-]', '_', f'{tag_base}__{ga}__{gb}')
            refp = OUT / 'scores' / f'{tag}_ref.csv'
            outp = OUT / 'scores' / f'{tag}_mettd.csv'
            with open(refp, 'w', encoding='utf-8', newline='') as f:
                w = csv.writer(f)
                w.writerow(['idx', 'lv_md', 'lv_fc'])
                for nd, md, fc in ref:
                    w.writerow([nd, '%.10g' % md, '%.10g' % fc])
            if len(ref) >= MIN_REF:
                subprocess.run([
                    str(METTD), '--dist', str(MODEL), '--n', '9492', '--enzyme', str(ENZYME),
                    '--ref', str(refp), '--zscore', 'sd', '--level', 'meandiff', '--pcorr', 'add1',
                    '--gamma', '2', '--perms', str(PERMS), '--seed', str(SEED), '--out', str(outp),
                ], check=True)
                res = pd.read_csv(outp)
                res = res[res['score'] > -9999].sort_values('score', ascending=False).reset_index(drop=True)
                res['rank'] = np.arange(1, len(res) + 1)
                res['block'] = block
                res['polarity'] = polarity
                res['group_a'] = ga
                res['group_b'] = gb
                res['contrast'] = f'{ga}_vs_{gb}'
                rows.append(res)
                rows_summary = {
                    'block': block, 'polarity': polarity, 'group_a': ga, 'group_b': gb,
                    'n_a': len(ia), 'n_b': len(ib), 'n_features': len(pt), 'n_matched': nmatch,
                    'n_ref': len(ref), 'n_q05': int((res['q'] < 0.05).sum()),
                    'top1': res.iloc[0]['enzyme'] if len(res) else '',
                    'top1_score': float(res.iloc[0]['score']) if len(res) else None,
                }
                yield res, rows_summary
            else:
                yield pd.DataFrame(), {
                    'block': block, 'polarity': polarity, 'group_a': ga, 'group_b': gb,
                    'n_a': len(ia), 'n_b': len(ib), 'n_features': len(pt), 'n_matched': nmatch,
                    'n_ref': len(ref), 'n_q05': 0, 'top1': '', 'top1_score': None,
                    'status': 'too_few_ref',
                }


all_scores = []
summary_rows = []
for (block, polarity), sub in design.groupby(['block', 'polarity']):
    for res, row in score_block(block, polarity, sub):
        if len(res):
            all_scores.append(res)
        summary_rows.append(row)

if not all_scores:
    raise SystemExit('no contrast produced a MetTD score table')

scores = pd.concat(all_scores, ignore_index=True)
scores.to_csv(OUT / 'all_enzyme_scores.tsv', sep='\t', index=False)
summary = pd.DataFrame(summary_rows)
summary.to_csv(OUT / 'contrast_summary.tsv', sep='\t', index=False)

top20 = scores[scores['rank'] <= 20].copy()
top20.to_csv(OUT / 'top20_targets.tsv', sep='\t', index=False)
rec = (top20.groupby('enzyme')
       .agg(contrasts=('contrast', 'nunique'), blocks=('block', 'nunique'),
            mean_rank=('rank', 'mean'), mean_score=('score', 'mean'))
       .reset_index()
       .sort_values(['contrasts', 'mean_rank'], ascending=[False, True]))
rec.to_csv(OUT / 'target_recurrence.tsv', sep='\t', index=False)

# simple degree-matched null, same weighted sampling without replacement
try:
    deg = pd.read_csv(METTD_DIR / 'enzyme_degree.tsv', sep='\t').set_index('enzyme')['deg_direct'].to_dict()
except Exception:
    deg = {}
if not deg:
    try:
        enz_df = pd.read_csv(ENZYME)
        n_nodes = 9492
        n_comp = n_nodes - len(enz_df)
        with open(MODEL, 'rb') as f:
            for _, e in enz_df.iterrows():
                idx = int(e['idx']) - 1
                f.seek(idx * n_nodes * 8)
                a = array.array('d')
                a.fromfile(f, n_comp)
                if sys.byteorder != 'little':
                    a.byteswap()
                pos = [x for x in a if math.isfinite(x) and x > 0]
                if pos:
                    d1 = min(pos)
                    deg[str(e['enzyme']).strip('"')] = sum(1 for x in pos if x == d1)
    except Exception:
        deg = {}
rng = np.random.default_rng(20261125)
B = 300
obs = defaultdict(int)
exp = defaultdict(float)
var = defaultdict(float)
for _, d in scores.groupby(['block', 'polarity', 'contrast']):
    enz = d['enzyme'].to_numpy()
    dd = np.array([deg.get(e, 0) for e in enz], dtype=float)
    ok = dd > 0
    if ok.sum() < 21:
        continue
    enz, dd = enz[ok], dd[ok]
    for e in enz[:20]:
        obs[e] += 1
    w = dd
    key = rng.random((len(enz), B)) ** (1.0 / w[:, None])
    sel = np.argpartition(-key, 19, axis=0)[:20, :]
    cnt = np.bincount(sel.ravel(), minlength=len(enz)).astype(float) / B
    for e, pv in zip(enz, cnt):
        exp[e] += pv
        var[e] += pv * (1 - pv)
hub = []
for e, o in obs.items():
    sd = max(var.get(e, 0.0) ** 0.5, 0.5)
    hub.append({'enzyme': e, 'observed_top20': o, 'expected_degree_matched': exp.get(e, 0.0),
                'fold': o / exp[e] if exp.get(e) else np.nan, 'hub_z': (o - exp.get(e, 0.0)) / sd,
                'deg_direct': int(deg.get(e, 0))})
hub = pd.DataFrame(hub)
if not hub.empty:
    hub = hub.sort_values('hub_z', ascending=False)
hub.to_csv(OUT / 'hub_corrected_targets.tsv', sep='\t', index=False)

# figures
plt.rcParams.update({'figure.dpi': 150, 'font.size': 9})
fig, ax = plt.subplots(figsize=(10, 4.5))
peak_counts = []
for p in sorted((OUT / 'peak_tables').glob('*_peaktable.csv')):
    d = pd.read_csv(p)
    for s in d.columns[3:]:
        peak_counts.append({'sample': s, 'features': int((d[s] > 0).sum())})
if peak_counts:
    pc = pd.DataFrame(peak_counts)
    ax.bar(range(len(pc)), pc['features'], color='#1f4fa8')
    ax.set_xticks(range(len(pc)))
    ax.set_xticklabels(pc['sample'], rotation=90, fontsize=6)
    ax.set_ylabel('Features with signal')
    ax.set_title('Peak extraction per sample')
    fig.tight_layout()
    fig.savefig(OUT / 'figures' / 'fig1_peak_counts.png')
plt.close(fig)

fig, ax = plt.subplots(figsize=(8, 6))
ht = hub.head(20).iloc[::-1]
ax.barh(ht['enzyme'], ht['hub_z'], color='#1f4fa8')
ax.axvline(0, color='black', lw=0.8)
ax.set_xlabel('Degree-matched top-20 z')
ax.set_ylabel('Enzyme EC number')
ax.set_title('Top targets after connectivity correction')
fig.tight_layout()
fig.savefig(OUT / 'figures' / 'fig2_hub_targets.png')
plt.close(fig)

lead = rec.head(20)['enzyme'].tolist()
if lead:
    mat = (top20[top20.enzyme.isin(lead)]
           .pivot_table(index='enzyme', columns='contrast', values='rank', aggfunc='min')
           .reindex(lead))
    fig, ax = plt.subplots(figsize=(max(7, 0.55 * mat.shape[1] + 3), max(4, 0.3 * len(lead) + 2)))
    im = ax.imshow(mat.values, aspect='auto', cmap='Blues_r')
    ax.set_xticks(range(mat.shape[1]))
    ax.set_xticklabels(mat.columns, rotation=90, fontsize=6)
    ax.set_yticks(range(mat.shape[0]))
    ax.set_yticklabels(mat.index, fontsize=6)
    ax.set_xlabel('Contrast')
    ax.set_ylabel('Enzyme EC number')
    ax.set_title('Leading target ranks across contrasts')
    fig.colorbar(im, ax=ax, label='Rank')
    fig.tight_layout()
    fig.savefig(OUT / 'figures' / 'fig3_target_heatmap.png')
    plt.close(fig)

summary_json = {
    'parameters': {
        'ms1_ppm': PPM, 'ms2_ppm': MS2_PPM, 'sn_threshold': SN, 'noise': NOISE,
        'peak_width_min': PEAK_WIDTH_MIN, 'peak_width_max': PEAK_WIDTH_MAX,
        'rt_bandwidth': RT_BW, 'min_fraction': MIN_FRACTION, 'threads': THREADS,
        'perms': PERMS, 'seed': SEED,
    },
    'n_blocks': int(design.groupby(['block', 'polarity']).ngroups),
    'n_contrasts': int(len(summary)),
    'n_scored_contrasts': int(scores.groupby(['block', 'polarity', 'contrast']).ngroups),
    'n_enzymes': int(scores['enzyme'].nunique()),
    'top_targets': rec.head(20).to_dict('records'),
    'hub_targets': hub.head(20).to_dict('records'),
}
(OUT / 'summary.json').write_text(json.dumps(summary_json, ensure_ascii=False, indent=2), encoding='utf-8')

html = ['<!doctype html><html><head><meta charset="utf-8"><title>Analysis report</title>',
        '<style>body{font-family:system-ui;max-width:1100px;margin:32px auto;padding:0 20px}',
        'table{border-collapse:collapse;width:100%;font-size:13px}td,th{border:1px solid #ccc;padding:5px}',
        'img{max-width:100%;height:auto}</style></head><body>',
        '<h1>Uploaded analysis</h1>',
        f'<p>{summary_json["n_blocks"]} blocks · {summary_json["n_contrasts"]} contrasts · {summary_json["n_scored_contrasts"]} scored</p>',
        '<h2>Leading targets</h2>', rec.head(20).to_html(index=False), 
        '<h2>Degree-corrected targets</h2>', hub.head(20).to_html(index=False)]
for p in sorted((OUT / 'figures').glob('*.png')):
    html.append(f'<h2>{p.stem}</h2><img src="figures/{p.name}">')
html.append('</body></html>')
(OUT / 'report.html').write_text('\n'.join(html), encoding='utf-8')
print(json.dumps(summary_json, ensure_ascii=False))
