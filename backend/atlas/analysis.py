"""Run one uploaded job through the external C pipeline.

The contract is intentionally narrow:

    <pipeline-command> <input-dir> <output-dir>

The input directory contains design_resolved.csv plus the mzML/mzXML files.
The output directory must contain the peak table, per-contrast target tables,
figures and a summary.json. Everything else stays inside the job directory.
"""
import csv
import json
import os
import shutil
import signal
import subprocess
import time
import zipfile
from pathlib import Path

from django.conf import settings
from django.utils import timezone


class JobError(Exception):
    pass


def _append_log(job, text):
    job.log = (job.log + text)[-80000:]
    job.save(update_fields=['log'])


def _safe_extract(zip_path: Path, dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = info.filename.replace('\\', '/')
            if name.startswith('/') or '..' in Path(name).parts:
                raise JobError(f'unsafe path in archive: {name}')
            if info.is_dir():
                continue
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, 'wb') as dst:
                shutil.copyfileobj(src, dst)


def _read_design(path: Path):
    with open(path, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise JobError('design.csv has no data rows')
    rows = [{(k or '').strip().lower(): (v or '').strip() for k, v in r.items()} for r in rows]
    required = {'sample', 'group'}
    if not required.issubset(rows[0]):
        raise JobError('design.csv must contain sample and group columns')
    for r in rows:
        if not r.get('sample') or not r.get('group'):
            raise JobError('design.csv has an empty sample or group')
        r['polarity'] = (r.get('polarity') or '').lower()
        r['block'] = r.get('block') or 'upload'
    if len(rows) < 6:
        raise JobError('at least six samples are required')
    groups = {}
    for r in rows:
        groups.setdefault(r['group'], []).append(r['sample'])
    if len(groups) < 2:
        raise JobError('at least two groups are required')
    small = {g: len(v) for g, v in groups.items() if len(v) < 3}
    if small:
        raise JobError('each group needs at least three samples; got ' + json.dumps(small))
    return rows


def _resolve_polarity(rows, input_dir: Path):
    files = {p.name.lower(): p for p in input_dir.iterdir() if p.is_file()}
    for r in rows:
        stem = Path(r['sample']).stem.lower()
        matches = [p for n, p in files.items() if Path(n).stem.lower() == stem and n.endswith(('.mzml', '.mzxml'))]
        if not matches:
            raise JobError(f'no mzML or mzXML file for sample {r["sample"]}')
        r['file'] = matches[0].name
        if not r['polarity']:
            name = (r['sample'] + ' ' + r['file']).lower()
            if 'neg' in name:
                r['polarity'] = 'negative'
            elif 'pos' in name:
                r['polarity'] = 'positive'
            else:
                raise JobError(f'cannot infer polarity for {r["sample"]}; add a polarity column')


def _write_resolved(rows, path: Path):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['sample', 'group', 'polarity', 'block', 'file'], delimiter='\t')
        w.writeheader()
        w.writerows(rows)


def _scan_output(output_dir: Path):
    artifacts = []
    for p in sorted(output_dir.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(output_dir).as_posix()
        suffix = p.suffix.lower()
        kind = 'other'
        if suffix in {'.png', '.jpg', '.jpeg', '.svg'}:
            kind = 'figure'
        elif suffix in {'.csv', '.tsv'}:
            kind = 'table'
        elif suffix in {'.html', '.md', '.txt', '.json'}:
            kind = 'report'
        artifacts.append({'path': rel, 'name': p.name, 'size': p.stat().st_size, 'kind': kind})
    if not artifacts:
        raise JobError('pipeline produced no output files')
    return artifacts


def _make_zip(output_dir: Path, zip_path: Path):
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(output_dir.rglob('*')):
            if p.is_file():
                zf.write(p, p.relative_to(output_dir).as_posix())


def run_job(job):
    from .job_models import AnalysisJob

    job.status = AnalysisJob.Status.RUNNING
    job.started_at = timezone.now()
    job.progress = 5
    job.message = 'Preparing input'
    job.error = ''
    job.save(update_fields=['status', 'started_at', 'progress', 'message', 'error'])

    work = Path(job.input_file.path).parent
    input_dir = work / 'input'
    output_dir = work / 'output'
    try:
        if input_dir.exists():
            shutil.rmtree(input_dir)
        if output_dir.exists():
            shutil.rmtree(output_dir)
        _safe_extract(Path(job.input_file.path), input_dir)

        design = input_dir / 'design.csv'
        if not design.exists():
            raise JobError('design.csv is missing from the archive root')
        rows = _read_design(design)
        _resolve_polarity(rows, input_dir)
        _write_resolved(rows, input_dir / 'design_resolved.tsv')
        job.design = {
            'n_samples': len(rows),
            'groups': {g: sum(1 for r in rows if r['group'] == g) for g in sorted({r['group'] for r in rows})},
            'blocks': sorted({f'{r["block"]}:{r["polarity"]}' for r in rows}),
        }
        job.progress = 15
        job.message = 'Running C pipeline'
        job.save(update_fields=['design', 'progress', 'message'])

        cmd = getattr(settings, 'ATLAS_PIPELINE_CMD', '')
        if not cmd:
            raise JobError('analysis pipeline is not configured; set ATLAS_PIPELINE_CMD')
        cmd_path = Path(cmd)
        if not cmd_path.exists():
            raise JobError(f'pipeline command not found: {cmd}')

        env = os.environ.copy()
        env.update({
            'ATLAS_JOB_ID': str(job.id),
            'ATLAS_JOB_INPUT': str(input_dir),
            'ATLAS_JOB_OUTPUT': str(output_dir),
            'ATLAS_CPU_LIMIT': str(job.cpu_limit),
            'ATLAS_MEMORY_LIMIT_MB': str(job.memory_limit_mb),
        })
        proc = subprocess.Popen(
            [str(cmd_path), str(input_dir), str(output_dir)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
            env=env,
            start_new_session=True,
        )
        timeout = int(getattr(settings, 'ATLAS_JOB_TIMEOUT', 21600))
        start = time.time()
        lines = 0
        assert proc.stdout is not None
        for line in proc.stdout:
            lines += 1
            _append_log(job, line)
            if lines % 20 == 0:
                job.progress = min(85, 15 + int(70 * min(1.0, lines / 400)))
                job.save(update_fields=['progress'])
            if time.time() - start > timeout:
                os.killpg(proc.pid, signal.SIGKILL)
                raise JobError(f'pipeline exceeded {timeout} seconds')
        rc = proc.wait()
        if rc != 0:
            raise JobError(f'pipeline exited with code {rc}')

        job.progress = 90
        job.message = 'Packaging results'
        job.save(update_fields=['progress', 'message'])
        artifacts = _scan_output(output_dir)
        zip_path = work / 'results.zip'
        _make_zip(output_dir, zip_path)
        job.result_zip.name = f'{job.id}/results.zip'
        job.result_manifest = {'artifacts': artifacts}
        job.status = AnalysisJob.Status.DONE
        job.progress = 100
        job.message = 'Done'
        job.finished_at = timezone.now()
        job.save()
    except Exception as exc:
        job.status = AnalysisJob.Status.FAILED
        job.error = str(exc)
        job.message = 'Failed'
        job.progress = 100
        job.finished_at = timezone.now()
        job.save()
        raise
