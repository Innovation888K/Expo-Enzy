"""Read-only JSON API for the atlas.

All list endpoints are paginated through ``atlas.pagination.AtlasPagination``
and accept a ``q`` free-text parameter where a search makes sense. Everything
is served from Postgres; there is no write path.
"""
import csv
import io

from django.conf import settings
from django.db import connection
from django.db.models import Count, F, Max, Q
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (Assay, Axis, Contrast, CoreTarget, DoseCurve, Enzyme,
                     EnzymeAxis, Figure, Study, Target)
from .serializers import (AssaySerializer, AxisSerializer, ContrastListSerializer,
                          ContrastSerializer, CoreTargetSerializer, DoseCurveSerializer,
                          EnzymeListSerializer, EnzymeSerializer, StudyListSerializer,
                          StudySerializer, TargetSerializer)

SENTINEL = -9999


class HealthView(APIView):
    def get(self, request):
        with connection.cursor() as cur:
            cur.execute('SELECT 1')
        return Response({'status': 'ok'})


class MetaView(APIView):
    """Provenance block reused by the About and About-data pages."""
    def get(self, request):
        with connection.cursor() as cur:
            cur.execute('SELECT count(*) FROM atlas_target')
            n_target = cur.fetchone()[0]
        n_study = Study.objects.count()
        n_contrast = Contrast.objects.count()
        return Response({
            'studies': n_study,
            'assays': Assay.objects.count(),
            'contrasts': n_contrast,
            'scored_contrasts': Contrast.objects.filter(has_targets=True).count(),
            'enzymes': Enzyme.objects.count(),
            'core_targets': Enzyme.objects.filter(is_core=True).count(),
            'axes': Axis.objects.count(),
            'target_rows': n_target,
            'releases': [
                {'name': 'atlas-2026.11', 'date': '2026-11',
                 'note': f'Enzyme target scores from {n_contrast:,} contrasts '
                         f'across {n_study} MetaboLights studies.'},
            ],
            'license': 'CC BY 4.0',
        })


class StudyViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Study.objects.all()
    lookup_field = 'accession'

    def get_serializer_class(self):
        return StudySerializer if self.action == 'retrieve' else StudyListSerializer

    def get_queryset(self):
        qs = Study.objects.all()
        q = self.request.query_params.get('q', '').strip()
        if q:
            qs = qs.filter(Q(accession__icontains=q) | Q(title__icontains=q) |
                           Q(abstract__icontains=q))
        axis = self.request.query_params.get('axis', '').strip()
        if axis:
            qs = qs.filter(axes__contains=axis)
        polarity = self.request.query_params.get('polarity', '').strip()
        if polarity:
            qs = qs.filter(polarity__contains=polarity)
        ordering = self.request.query_params.get('ordering', '-n_contrasts')
        if ordering.lstrip('-') in {'accession', 'n_contrasts', 'n_assays', 'n_features'}:
            qs = qs.order_by(ordering)
        return qs

    @action(detail=True, methods=['get'])
    def assays(self, request, accession=None):
        study = self.get_object()
        return Response(AssaySerializer(study.assays.all(), many=True).data)

    @action(detail=True, methods=['get'])
    def contrasts(self, request, accession=None):
        study = self.get_object()
        # Contrast hangs off Assay, not off Study, so there is no reverse
        # relation to traverse from a study; join through the block instead.
        qs = (Contrast.objects.filter(block__study_id=study.accession)
              .select_related('block').order_by('contrast_id'))
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(ContrastListSerializer(page, many=True).data)


class AssayViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Assay.objects.select_related('study')
    lookup_field = 'block'
    lookup_value_regex = '[^/]+'
    serializer_class = AssaySerializer

    def get_queryset(self):
        qs = self.queryset
        study = self.request.query_params.get('study', '').strip()
        if study:
            qs = qs.filter(study_id=study)
        return qs.order_by('block')


class ContrastViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ContrastListSerializer

    def get_queryset(self):
        qs = Contrast.objects.select_related('block').all()
        p = self.request.query_params
        if p.get('study'):
            qs = qs.filter(block__study_id=p['study'])
        if p.get('block'):
            qs = qs.filter(block_id=p['block'])
        if p.get('axis'):
            qs = qs.filter(axis_links__axis_id=p['axis'])
        if p.get('scored') in {'0', '1'}:
            qs = qs.filter(has_targets=p['scored'] == '1')
        if p.get('q'):
            q = p['q']
            qs = qs.filter(Q(group_a__icontains=q) | Q(group_b__icontains=q) |
                           Q(factor__icontains=q))
        if p.get('min_sig'):
            try:
                qs = qs.filter(n_sig_q05__gte=int(p['min_sig']))
            except ValueError:
                pass
        ordering = p.get('ordering', '-n_sig_q05')
        if ordering.lstrip('-') in {'contrast_id', 'n_sig_q05', 'n_ref', 'n_matched'}:
            qs = qs.order_by(ordering)
        return qs

    def get_serializer_class(self):
        return ContrastSerializer if self.action == 'retrieve' else ContrastListSerializer

    @action(detail=True, methods=['get'])
    def targets(self, request, pk=None):
        contrast = self.get_object()
        if not contrast.has_targets:
            return Response({'detail': 'This contrast was not scored in this release.',
                             'reason': 'target detail missing',
                             'targets': []}, status=status.HTTP_200_OK)
        limit = min(int(request.query_params.get('limit', 50)), 500)
        qs = (Target.objects.filter(contrast_id=contrast.pk, score__gt=SENTINEL)
              .select_related('enzyme').order_by('rank')[:limit])
        return Response({'contrast_id': contrast.pk, 'limit': limit,
                         'targets': TargetSerializer(qs, many=True).data})


class EnzymeViewSet(viewsets.ReadOnlyModelViewSet):
    lookup_field = 'ec'
    # EC numbers contain dots; DRF's default lookup regex excludes them.
    lookup_value_regex = '[^/]+'

    def get_queryset(self):
        qs = Enzyme.objects.all()
        p = self.request.query_params
        q = p.get('q', '').strip()
        if q:
            qs = qs.filter(Q(ec__istartswith=q) | Q(name__icontains=q))
        if p.get('core') in {'0', '1'}:
            qs = qs.filter(is_core=p['core'] == '1')
        if p.get('tier'):
            qs = qs.filter(tier=p['tier'])
        if p.get('class'):
            qs = qs.filter(ec_class_no=p['class'])
        if p.get('axis'):
            qs = qs.filter(axis_links__axis_id=p['axis'])
        ordering = p.get('ordering', '-n_top20')
        allowed = {'ec', 'name', 'n_top20', 'n_studies_top20', 'degree', 'core_z',
                   'loo_min_z', 'z_identity', 'sig_studies'}
        if ordering.lstrip('-') in allowed:
            qs = qs.order_by(ordering)
        return qs

    def get_serializer_class(self):
        return EnzymeSerializer if self.action == 'retrieve' else EnzymeListSerializer

    @action(detail=True, methods=['get'])
    def targets(self, request, ec=None):
        """Contrasts where this enzyme reached the per-contrast top 20."""
        enzyme = self.get_object()
        limit = min(int(request.query_params.get('limit', 50)), 500)
        qs = (Target.objects.filter(enzyme_id=ec, rank__lte=20, score__gt=SENTINEL)
              .select_related('contrast', 'contrast__block')
              .order_by('rank', '-score')[:limit])
        out = []
        for t in qs:
            out.append({
                'contrast_id': t.contrast_id,
                'block': t.contrast.block_id,
                'study': t.contrast.block.study_id,
                'group_a': t.contrast.group_a,
                'group_b': t.contrast.group_b,
                'axes': t.contrast.axes,
                'matrix': t.contrast.matrix,
                'score': t.score,
                'q': t.q,
                'rank': t.rank,
            })
        return Response({'ec': ec, 'limit': limit, 'contrasts': out})

    @action(detail=True, methods=['get'])
    def dose(self, request, ec=None):
        qs = DoseCurve.objects.filter(enzyme_id=ec).order_by('block', 'level')
        return Response(DoseCurveSerializer(qs, many=True).data)


class AxisViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Axis.objects.all()
    lookup_field = 'slug'
    serializer_class = AxisSerializer

    @action(detail=True, methods=['get'])
    def enzymes(self, request, slug=None):
        axis = self.get_object()
        limit = min(int(request.query_params.get('limit', 50)), 500)
        qs = (EnzymeAxis.objects.filter(axis_id=axis.slug)
              .select_related('enzyme').order_by('-n_blocks_rank20')[:limit])
        return Response({'axis': axis.slug, 'label': axis.label, 'enzymes': [
            {'ec': e.enzyme_id, 'name': e.enzyme.name, 'is_core': e.enzyme.is_core,
             'tier': e.enzyme.tier, 'n_blocks_rank20': e.n_blocks_rank20} for e in qs]})


class CoreViewSet(viewsets.ReadOnlyModelViewSet):
    """The 86-enzyme core set. Read-only, no detail route needed."""
    queryset = CoreTarget.objects.select_related('enzyme').all()
    serializer_class = CoreTargetSerializer
    lookup_field = 'enzyme_id'
    lookup_value_regex = '[^/]+'

    def get_queryset(self):
        qs = self.queryset
        if self.request.query_params.get('tier'):
            qs = qs.filter(tier=self.request.query_params['tier'])
        if self.request.query_params.get('identity_class'):
            qs = qs.filter(identity_class=self.request.query_params['identity_class'])
        return qs.order_by('tier', '-robust_z')

    @action(detail=False, methods=['get'])
    def ladder(self, request):
        """How often each of the 20 rank positions is filled by a core target."""
        with connection.cursor() as cur:
            cur.execute('''
                SELECT t.rank, count(*) FROM atlas_target t
                JOIN atlas_enzyme e ON e.ec = t.enzyme
                WHERE e.is_core AND t.rank <= 20 AND t.score > -9999
                GROUP BY t.rank ORDER BY t.rank''')
            counts = {r: n for r, n in cur.fetchall()}
        return Response({'positions': [counts.get(i, 0) for i in range(1, 21)]})


class FigureViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Figure.objects.all()
    lookup_field = 'slug'

    def list(self, request):
        return Response([{'slug': f.slug, 'title': f.title, 'caption': f.caption,
                          'section': f.section, 'order': f.order, 'file': f.file,
                          'url': settings.STATIC_URL + 'figures/' + f.file}
                         for f in self.get_queryset()])


class DownloadListView(APIView):
    datasets = [
        ('contrasts', 'Every contrast in the release, one row each.'),
        ('enzymes', 'Enzyme-level summary: recurrence, degree correction, identity control.'),
        ('core-targets', 'The 86-enzyme core target set with tier and evidence columns.'),
        ('targets-top20', 'Contrast x enzyme rows where the enzyme reached the top 20.'),
    ]

    def get(self, request):
        return Response([{'slug': s, 'description': d, 'url': '/api/download/%s/' % s,
                          'license': 'CC BY 4.0'} for s, d in self.datasets])


class _Echo(object):
    def write(self, value):
        return value


def _csv_response(header, rows, filename):
    def stream():
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(header)
        yield buf.getvalue()
        buf.seek(0)
        buf.truncate(0)
        for row in rows:
            w.writerow(row)
            yield buf.getvalue()
            buf.seek(0)
            buf.truncate(0)
    resp = StreamingHttpResponse(stream(), content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = 'attachment; filename="%s"' % filename
    resp['X-Robots-Tag'] = 'all'
    return resp


class DownloadView(APIView):
    throttle_scope = 'download'

    def get(self, request, slug):
        if slug == 'contrasts':
            qs = Contrast.objects.only('contrast_id', 'block_id', 'group_a', 'group_b', 'n_a',
                                       'n_b', 'baseline', 'orientation', 'factor', 'matrix',
                                       'n_features', 'n_matched', 'n_ref', 'n_sig_q05', 'axes',
                                       'has_targets').order_by('contrast_id')
            rows = ((c.contrast_id, c.block_id, c.group_a, c.group_b, c.n_a, c.n_b, c.baseline,
                     c.orientation, c.factor, c.matrix, c.n_features, c.n_matched, c.n_ref,
                     c.n_sig_q05, c.axes, int(c.has_targets)) for c in qs.iterator(chunk_size=2000))
            return _csv_response(
                ['contrast_id', 'block', 'group_a', 'group_b', 'n_a', 'n_b', 'baseline',
                 'orientation', 'factor', 'matrix', 'n_features', 'n_matched', 'n_ref',
                 'n_sig_q05', 'axes', 'has_targets'], rows, 'atlas_contrasts.csv')

        if slug == 'enzymes':
            qs = Enzyme.objects.order_by('-n_top20')
            rows = ((e.ec, e.name, e.ec_class, e.degree, e.n_top20, e.n_studies_top20,
                     e.sig_contrasts, e.sig_studies, e.z_identity, e.z_shuffled,
                     e.loo_min_z, e.loo_folds_ge5, e.paired_real, e.paired_shuffled,
                     int(e.is_core), e.tier, e.identity_class) for e in qs.iterator(chunk_size=1000))
            return _csv_response(
                ['ec', 'name', 'ec_class', 'degree', 'n_top20', 'n_studies_top20',
                 'sig_contrasts', 'sig_studies', 'z_identity', 'z_shuffled', 'loo_min_z',
                 'loo_folds_ge5', 'paired_real', 'paired_shuffled', 'is_core', 'tier',
                 'identity_class'], rows, 'atlas_enzymes.csv')

        if slug == 'core-targets':
            qs = CoreTarget.objects.select_related('enzyme').order_by('tier', '-robust_z')
            rows = ((c.enzyme_id, c.enzyme.name, c.tier, c.identity_class, c.degree,
                     c.robust_z, c.loo_min_z, c.halves_min_z, c.paired_real,
                     c.paired_shuffled, c.n_studies, c.top_axes) for c in qs.iterator())
            return _csv_response(
                ['ec', 'name', 'tier', 'identity_class', 'degree', 'robust_z', 'loo_min_z',
                 'halves_min_z', 'paired_real', 'paired_shuffled', 'n_studies', 'top_axes'],
                rows, 'atlas_core_targets.csv')

        if slug == 'targets-top20':
            with connection.cursor() as cur:
                cur.execute('SELECT count(*) FROM atlas_target WHERE rank <= 20')
                total = cur.fetchone()[0]
            cur_qs = (Target.objects.filter(rank__lte=20).order_by('contrast_id', 'rank')
                      .values_list('contrast_id', 'enzyme_id', 'score', 'p', 'q', 'rank'))
            return _csv_response(['contrast_id', 'enzyme', 'score', 'p', 'q', 'rank'],
                                 (r for r in cur_qs.iterator(chunk_size=5000)),
                                 'atlas_targets_top20.csv')

        return Response({'detail': 'unknown dataset'}, status=status.HTTP_404_NOT_FOUND)


class ReleaseNotesView(APIView):
    def get(self, request):
        return Response({
            'release': 'atlas-2026.11',
            'build': 'atlas-2026.11',
            'coverage': {
                'contrasts_total': Contrast.objects.count(),
                'contrasts_with_targets': Contrast.objects.filter(has_targets=True).count(),
                'contrasts_without_targets': Contrast.objects.filter(has_targets=False).count(),
            },
            'known_gaps': [
                'Contrasts without target detail are flagged on every page and are never '
                'counted as having zero significant targets.',
                'Enzyme names come from ExPASy ENZYME; partial EC numbers (for example '
                '5.4.4.-) have no single accepted name.',
                'Target scores use the rank-20 recurrence criterion; q values in this design '
                'are saturated and are reported only as a secondary column.',
            ],
        })
