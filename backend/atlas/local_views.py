import io
import json
import os
import zipfile
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView


class BundleThrottle(ScopedRateThrottle):
    scope = 'upload'


class LocalBundleView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [BundleThrottle]

    def post(self, request):
        data = request.data
        required = ['input_queue', 'output_queue', 'mettd_dir']
        missing = [k for k in required if not data.get(k)]
        if missing:
            return Response({'detail': 'missing fields: ' + ', '.join(missing)},
                            status=status.HTTP_400_BAD_REQUEST)
        cfg = {
            'input_queue': str(data['input_queue']),
            'output_queue': str(data['output_queue']),
            'mettd_dir': str(data['mettd_dir']),
            'ms1_ppm': float(data.get('ms1_ppm', 25)),
            'ms2_ppm': float(data.get('ms2_ppm', 15)),
            'sn_threshold': float(data.get('sn_threshold', 5)),
            'noise': float(data.get('noise', 500)),
            'peak_width_min': float(data.get('peak_width_min', 5)),
            'peak_width_max': float(data.get('peak_width_max', 30)),
            'rt_bandwidth': float(data.get('rt_bandwidth', 5)),
            'min_fraction': float(data.get('min_fraction', 0.2)),
            'threads': int(data.get('threads', 4)),
            'memory_gb': int(data.get('memory_gb', 30)),
            'perms': int(data.get('perms', 5000)),
            'seed': int(data.get('seed', 1)),
            'poll_seconds': int(data.get('poll_seconds', 5)),
        }
        root = Path(os.environ.get('ATLAS_LOCAL_BUNDLE_DIR', str(Path(settings.PROJECT_DIR) / 'local_bundle')))
        if not root.exists():
            return Response({'detail': 'local bundle is not installed on this deployment'},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('config.json', json.dumps(cfg, ensure_ascii=False, indent=2))
            for p in sorted(root.rglob('*')):
                if p.is_file() and '__pycache__' not in p.parts:
                    zf.write(p, p.relative_to(root).as_posix())
        buf.seek(0)
        resp = HttpResponse(buf.getvalue(), content_type='application/zip')
        resp['Content-Disposition'] = 'attachment; filename="expo-enzy-local.zip"'
        return resp


class LocalAgentDownloadView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        root = Path(os.environ.get('ATLAS_LOCAL_BUNDLE_DIR', str(Path(settings.PROJECT_DIR) / 'local_bundle')))
        exe = root / 'ExpoEnzyAgent.exe'
        if not exe.exists():
            return Response({'detail': 'local helper is not installed'}, status=status.HTTP_404_NOT_FOUND)
        return FileResponse(open(exe, 'rb'), as_attachment=True, filename='ExpoEnzyAgent.exe')
