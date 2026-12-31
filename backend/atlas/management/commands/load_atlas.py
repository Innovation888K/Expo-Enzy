"""Load the published snapshot from data/out/ into Postgres.

Usage:
  python manage.py load_atlas              # full load of everything
  python manage.py load_atlas --skip-targets   # metadata only, targets kept
  python manage.py load_atlas --targets-only   # targets only, metadata kept
  python manage.py load_atlas --truncate   # wipe and reload everything

The export CSVs are produced by etl/build_dataset.py. Target rows are the
bulk of the data (3.5M), so they go in through COPY rather than ORM inserts.

Parent tables (studies, assays, enzymes, contrasts) are upserted rather than
deleted and recreated: atlas_target has an ON DELETE CASCADE to contrast, so a
delete would take the 3.5M target rows with it even when they are not being
reloaded.
"""
import csv
import gzip
import json
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from atlas.models import (Assay, Axis, Contrast, ContrastAxis, CoreAxisCount, CoreTarget,
                          DoseCurve, Enzyme, EnzymeAxis, Figure, Study, Target)

DATA_OUT = Path(settings.ATLAS_DATA_OUT)

UPSERT_BATCH = 1000


def rows(name):
    path = DATA_OUT / name
    if not path.exists():
        raise CommandError('missing %s; run etl/build_dataset.py first' % path)
    with open(path, newline='', encoding='utf-8') as fh:
        yield from csv.DictReader(fh)


def fnum(v):
    return float(v) if v not in (None, '') else None


def inum(v):
    return int(float(v)) if v not in (None, '') else None


def upsert(model, objs, pk, batch_size=UPSERT_BATCH):
    """Insert rows, replacing the non-key columns of rows that already exist."""
    if not objs:
        return
    fields = [f.name for f in model._meta.concrete_fields if f.name != pk]
    model.objects.bulk_create(objs, batch_size=batch_size, update_conflicts=True,
                              unique_fields=[pk], update_fields=fields)


class Command(BaseCommand):
    help = 'Load the published atlas snapshot into Postgres.'

    def add_arguments(self, parser):
        parser.add_argument('--targets-only', action='store_true')
        parser.add_argument('--skip-targets', action='store_true')
        parser.add_argument('--truncate', action='store_true')

    def handle(self, *args, **opts):
        t0 = time.time()
        if opts['truncate']:
            self.stdout.write('truncating atlas tables')
            with connection.cursor() as cur:
                cur.execute('TRUNCATE atlas_target, atlas_contrastaxis, atlas_enzymeaxis, '
                            'atlas_coreaxiscount, atlas_dosecurve, atlas_coretarget, atlas_figure, '
                            'atlas_contrast, atlas_assay, atlas_study, atlas_axis, atlas_enzyme '
                            'RESTART IDENTITY CASCADE')

        if not opts['targets_only']:
            self.load_axes()
            self.load_studies()
            self.load_assays()
            self.load_enzymes()
            self.load_contrasts()
            self.load_contrast_axes()
            self.load_enzyme_axes()
            self.load_core()
            self.load_dose()
            self.load_figures()
        if not opts['skip_targets']:
            self.load_targets()
        self.stdout.write(self.style.SUCCESS('loaded in %.1fs' % (time.time() - t0)))

    def load_axes(self):
        upsert(Axis, [
            Axis(slug=r['slug'], label=r['label'], source_label=r['source_label'],
                 n_contrasts=inum(r['n_contrasts']) or 0, examples=r['examples'])
            for r in rows('axis.csv')], pk='slug')
        Axis.objects.exclude(slug__in=[r['slug'] for r in rows('axis.csv')]).delete()
        self.stdout.write('axes %d' % Axis.objects.count())

    def load_studies(self):
        upsert(Study, [
            Study(accession=r['accession'], title=r['title'], abstract=r['abstract'],
                  n_assays=inum(r['n_assays']) or 0, n_contrasts=inum(r['n_contrasts']) or 0,
                  n_features=inum(r['n_features']) or 0, polarity=r['polarity'],
                  matrix=r['matrix'], factors=r['factors'], axes=r['axes'],
                  has_metadata=r['has_metadata'] == '1')
            for r in rows('study.csv')], pk='accession')
        self.stdout.write('studies %d' % Study.objects.count())

    def load_assays(self):
        upsert(Assay, [
            Assay(block=r['block'], study_id=r['study'], polarity=r['polarity'],
                  fraction=r['fraction'], matrix=r['matrix'], factor=r['factor'],
                  n_contrasts=inum(r['n_contrasts']) or 0, n_features=inum(r['n_features']) or 0)
            for r in rows('assay.csv')], pk='block')
        self.stdout.write('assays %d' % Assay.objects.count())

    def load_enzymes(self):
        upsert(Enzyme, [
            Enzyme(ec=r['ec'], name=r['name'], ec_class=r['ec_class'], ec_class_no=r['ec_class_no'],
                   is_partial=r['is_partial'] == '1', degree=inum(r['degree']),
                   n_top20=inum(r['n_top20']) or 0, n_contrasts_top20=inum(r['n_contrasts_top20']) or 0,
                   n_studies_top20=inum(r['n_studies_top20']) or 0,
                   sig_contrasts=inum(r['sig_contrasts']) or 0, sig_studies=inum(r['sig_studies']) or 0,
                   z_identity=fnum(r['z_identity']), z_shuffled=fnum(r['z_shuffled']),
                   obs_real=inum(r['obs_real']), obs_shuffled=inum(r['obs_shuffled']),
                   loo_min_z=fnum(r['loo_min_z']), loo_median_z=fnum(r['loo_median_z']),
                   loo_folds_ge5=inum(r['loo_folds_ge5']), loo_folds=inum(r['loo_folds']),
                   halves_min_z=fnum(r['halves_min_z']), halves_pos_rate=fnum(r['halves_pos_rate']),
                   paired_real=inum(r['paired_real']), paired_shuffled=inum(r['paired_shuffled']),
                   llr=fnum(r['llr']), is_core=r['is_core'] == '1', tier=r['tier'],
                   identity_class=r['identity_class'], core_z=fnum(r['core_z']), core_axes=r['core_axes'])
            for r in rows('enzyme.csv')], pk='ec', batch_size=500)
        self.stdout.write('enzymes %d' % Enzyme.objects.count())

    def load_contrasts(self):
        assays = set(Assay.objects.values_list('block', flat=True))
        missing = set()
        objs = []
        for r in rows('contrast.csv'):
            if r['block'] not in assays:
                missing.add(r['block'])
                continue
            objs.append(Contrast(
                contrast_id=inum(r['contrast_id']), block_id=r['block'], group_a=r['group_a'],
                group_b=r['group_b'], n_a=inum(r['n_a']) or 0, n_b=inum(r['n_b']) or 0,
                baseline=r['baseline'], orientation=r['orientation'], factor=r['factor'],
                matrix=r['matrix'], n_features=inum(r['n_features']) or 0,
                n_matched=inum(r['n_matched']) or 0, n_ref=inum(r['n_ref']) or 0,
                n_sig_q05=inum(r['n_sig_q05']) or 0, axes=r['axes'], subtype=r['subtype'],
                has_targets=r['has_targets'] == '1'))
        upsert(Contrast, objs, pk='contrast_id', batch_size=1000)
        if missing:
            self.stdout.write(self.style.WARNING('skipped blocks without assay: %s' % sorted(missing)))
        self.stdout.write('contrasts %d' % Contrast.objects.count())

    def load_contrast_axes(self):
        axes = set(Axis.objects.values_list('slug', flat=True))
        pairs = set(Contrast.objects.values_list('block_id', 'group_a', 'group_b', 'contrast_id'))
        cmap = {(b, a, g): cid for b, a, g, cid in pairs}
        objs, unknown = [], 0
        for r in rows('contrast_axis.csv'):
            cid = cmap.get((r['block'], r['group_a'], r['group_b']))
            if cid is None or r['axis'] not in axes:
                unknown += 1
                continue
            objs.append(ContrastAxis(contrast_id=cid, axis_id=r['axis']))
        ContrastAxis.objects.all().delete()
        ContrastAxis.objects.bulk_create(objs, batch_size=2000, ignore_conflicts=True)
        self.stdout.write('contrast_axis %d (unmatched %d)' % (ContrastAxis.objects.count(), unknown))

    def load_enzyme_axes(self):
        ecs = set(Enzyme.objects.values_list('ec', flat=True))
        axes = set(Axis.objects.values_list('slug', flat=True))
        objs = [EnzymeAxis(axis_id=r['axis'], enzyme_id=r['enzyme'],
                           n_blocks_rank20=inum(r['n_blocks_rank20']) or 0)
                for r in rows('enzyme_axis.csv') if r['enzyme'] in ecs and r['axis'] in axes]
        EnzymeAxis.objects.all().delete()
        EnzymeAxis.objects.bulk_create(objs, batch_size=2000, ignore_conflicts=True)
        self.stdout.write('enzyme_axis %d' % EnzymeAxis.objects.count())

    def load_core(self):
        ecs = set(Enzyme.objects.values_list('ec', flat=True))
        CoreTarget.objects.all().delete()
        CoreTarget.objects.bulk_create([
            CoreTarget(enzyme_id=r['ec'], degree=inum(r['degree']),
                       observed_top20=inum(r['observed_top20']), robust_z=fnum(r['robust_z']),
                       loo_min_z=fnum(r['loo_min_z']), halves_min_z=fnum(r['halves_min_z']),
                       halves_pos_rate=fnum(r['halves_pos_rate']), paired_real=inum(r['paired_real']),
                       paired_shuffled=inum(r['paired_shuffled']), delta_z=fnum(r['delta_z']),
                       identity_class=r['identity_class'], tier=r['tier'],
                       n_contrasts_top20=inum(r['n_contrasts_top20']), n_studies=inum(r['n_studies']),
                       n_axes=inum(r['n_axes']), top_axes=r['top_axes'],
                       blocks_ge5_levels=inum(r['blocks_ge5_levels']),
                       blocks_monotone_p05=inum(r['blocks_monotone_p05']),
                       median_abs_tau_ge5=fnum(r['median_abs_tau_ge5']))
            for r in rows('core_target.csv') if r['ec'] in ecs])
        self.stdout.write('core_target %d' % CoreTarget.objects.count())

        axes = set(Axis.objects.values_list('slug', flat=True))
        CoreAxisCount.objects.all().delete()
        CoreAxisCount.objects.bulk_create([
            CoreAxisCount(enzyme_id=r['enzyme'], axis_id=r['axis'], n_contrasts=inum(r['n_contrasts']) or 0)
            for r in rows('core_axis_count.csv') if r['enzyme'] in ecs and r['axis'] in axes],
            batch_size=2000, ignore_conflicts=True)
        self.stdout.write('core_axis_count %d' % CoreAxisCount.objects.count())

    def load_dose(self):
        ecs = set(Enzyme.objects.values_list('ec', flat=True))
        DoseCurve.objects.all().delete()
        DoseCurve.objects.bulk_create([
            DoseCurve(enzyme_id=r['enzyme'], tier=r['tier'], block=r['block'],
                      level=fnum(r['level']) or 0.0, score=fnum(r['score']) or 0.0,
                      n_levels=inum(r['n_levels']) or 0, kendall_tau=fnum(r['kendall_tau']),
                      mid_p=fnum(r['mid_p']))
            for r in rows('dose_curve.csv') if r['enzyme'] in ecs], batch_size=2000)
        self.stdout.write('dose_curve %d' % DoseCurve.objects.count())

    def load_figures(self):
        meta_path = Path(__file__).resolve().parents[2] / 'figures.json'
        Figure.objects.all().delete()
        if meta_path.exists():
            objs = [Figure(**rec) for rec in json.loads(meta_path.read_text())]
            Figure.objects.bulk_create(objs)
        self.stdout.write('figures %d' % Figure.objects.count())

    def load_targets(self):
        path = DATA_OUT / 'target.csv.gz'
        if not path.exists():
            raise CommandError('missing %s' % path)
        self.stdout.write('loading %s' % path)
        t0 = time.time()
        with connection.cursor() as cur:
            cur.execute('TRUNCATE atlas_target RESTART IDENTITY')
            # psycopg3 dropped copy_expert; COPY is issued through the raw
            # cursor so the gzip stream is never materialised in memory.
            with gzip.open(path, 'rt', newline='', encoding='utf-8') as fh:
                with cur.cursor.copy(
                        'COPY atlas_target (contrast_id, enzyme, score, p, q, rank) '
                        'FROM STDIN WITH (FORMAT csv, HEADER true)') as cp:
                    for line in fh:
                        cp.write(line)
            cur.execute('ANALYZE atlas_target')
        with connection.cursor() as cur:
            cur.execute('SELECT count(*) FROM atlas_target')
            n = cur.fetchone()[0]
        self.stdout.write('target %d rows in %.1fs' % (n, time.time() - t0))
