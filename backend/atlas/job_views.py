import csv
import io
import json
import os
import zipfile
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .job_models import AnalysisJob


class UploadThrottle(ScopedRateThrottle):
    scope = 'upload'


class JobReadThrottle(ScopedRateThrottle):
    scope = 'job_read'


def _job_payload(job, request):
    base = request.build_absolute_uri(f'/api/jobs/{job.id}/')
    artifacts = []
    for a in (job.result_manifest or {}).get('artifacts', []):
        artifacts.append({
            **a,
            'url': request.build_absolute_uri(
                f'/api/jobs/{job.id}/files/?path={a["path"]}'
            ),
        })
    return {
        'id': str(job.id),
        'status': job.status,
        'progress': job.progress,
        'message': job.message,
        'log': job.log,
        'error': job.error,
        'design': job.design,
        'created_at': job.created_at.isoformat() if job.created_at else None,
        'started_at': job.started_at.isoformat() if job.started_at else None,
        'finished_at': job.finished_at.isoformat() if job.finished_at else None,
        'artifacts': artifacts,
        'download_url': request.build_absolute_uri(f'/api/jobs/{job.id}/download/'),
    }


def _inspect_archive(fileobj, max_bytes):
    if fileobj.size > max_bytes:
        raise ValueError(f'archive exceeds {max_bytes // (1024 * 1024)} MB')
    if not fileobj.name.lower().endswith('.zip'):
        raise ValueError('upload a zip archive')
    try:
        zf = zipfile.ZipFile(fileobj)
    except zipfile.BadZipFile:
        raise ValueError('the file is not a readable zip archive')
    with zf:
        names = [i.filename.replace('\\', '/') for i in zf.infolist() if not i.is_dir()]
        for n in names:
            if n.startswith('/') or '..' in Path(n).parts:
                raise ValueError('unsafe path inside the archive')
        allowed = {'.mzml', '.mzxml', '.csv'}
        for n in names:
            if Path(n).suffix.lower() not in allowed:
                raise ValueError(f'unsupported file in archive: {n}')
        design_name = next((n for n in names if n.lower() == 'design.csv'), None)
        if not design_name:
            raise ValueError('design.csv is missing')
        with zf.open(design_name) as f:
            text = io.TextIOWrapper(f, encoding='utf-8-sig')
            rows = list(csv.DictReader(text))
        if not rows:
            raise ValueError('design.csv has no rows')
        rows = [{(k or '').strip().lower(): (v or '').strip() for k, v in r.items()} for r in rows]
        if 'sample' not in rows[0] or 'group' not in rows[0]:
            raise ValueError('design.csv needs sample and group columns')
        samples = {r['sample'] for r in rows if r.get('sample')}
        files = {Path(n).stem.lower() for n in names if n.lower().endswith(('.mzml', '.mzxml'))}
        missing = [s for s in samples if s.lower() not in files]
        if missing:
            raise ValueError('missing data file for sample(s): ' + ', '.join(sorted(missing)[:5]))
        groups = {}
        for r in rows:
            groups.setdefault(r.get('group', ''), []).append(r.get('sample', ''))
        if len(groups) < 2:
            raise ValueError('at least two groups are required')
        small = {g: len(v) for g, v in groups.items() if len(v) < 3}
        if small:
            raise ValueError('each group needs at least three samples; got ' + json.dumps(small))
        return {'n_samples': len(rows), 'groups': {g: len(v) for g, v in groups.items()}}


class JobUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]
    throttle_classes = [UploadThrottle]

    def post(self, request):
        f = request.FILES.get('file')
        if f is None:
            return Response({'detail': 'multipart field "file" is required'}, status=status.HTTP_400_BAD_REQUEST)
        max_bytes = int(getattr(settings, 'ATLAS_JOB_MAX_UPLOAD_MB', 2048)) * 1024 * 1024
        try:
            design = _inspect_archive(f, max_bytes)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        job = AnalysisJob.objects.create(
            original_filename=f.name,
            design=design,
            cpu_limit=int(getattr(settings, 'ATLAS_JOB_CPU_LIMIT', 4)),
            memory_limit_mb=int(getattr(settings, 'ATLAS_JOB_MEMORY_LIMIT_MB', 30720)),
        )
        f.seek(0)
        job.input_file.save('input.zip', f, save=True)
        return Response(_job_payload(job, request), status=status.HTTP_202_ACCEPTED)


class JobDetailView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [JobReadThrottle]

    def get(self, request, job_id):
        job = get_object_or_404(AnalysisJob, pk=job_id)
        return Response(_job_payload(job, request))


class JobDownloadView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [JobReadThrottle]

    def get(self, request, job_id):
        job = get_object_or_404(AnalysisJob, pk=job_id)
        if not job.result_zip:
            raise Http404('result is not ready')
        return FileResponse(open(job.result_zip.path, 'rb'), as_attachment=True, filename='atlas-results.zip')


class JobFileView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [JobReadThrottle]

    def get(self, request, job_id):
        job = get_object_or_404(AnalysisJob, pk=job_id)
        if not job.result_zip:
            raise Http404('result is not ready')
        rel = request.query_params.get('path', '')
        if not rel:
            raise Http404('path is required')
        base = Path(job.result_zip.path).parent / 'output'
        target = (base / rel).resolve()
        try:
            target.relative_to(base.resolve())
        except ValueError:
            raise Http404('invalid path')
        if not target.is_file():
            raise Http404('file not found')
        return FileResponse(open(target, 'rb'), as_attachment=False, filename=target.name)


class JobConfigView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        cmd = getattr(settings, 'ATLAS_PIPELINE_CMD', '')
        preprocessor = os.environ.get('MSPROC_BIN', '')
        mettd = os.environ.get('METTD_DIR', '/app/mettd')
        return Response({
            'configured': bool(cmd and Path(cmd).exists()),
            'preprocessor': bool(preprocessor and Path(preprocessor).exists()),
            'mettd': Path(mettd).exists(),
            'ready': bool(cmd and Path(cmd).exists() and preprocessor and Path(preprocessor).exists()
                      and Path(mettd).exists()),
            'max_upload_mb': int(getattr(settings, 'ATLAS_JOB_MAX_UPLOAD_MB', 2048)),
            'cpu_limit': int(getattr(settings, 'ATLAS_JOB_CPU_LIMIT', 4)),
            'memory_limit_mb': int(getattr(settings, 'ATLAS_JOB_MEMORY_LIMIT_MB', 30720)),
            'queue': AnalysisJob.objects.filter(status=AnalysisJob.Status.QUEUED).count(),
            'running': AnalysisJob.objects.filter(status=AnalysisJob.Status.RUNNING).count(),
        })
