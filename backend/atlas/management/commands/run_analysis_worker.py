import time

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from atlas.job_models import AnalysisJob


class Command(BaseCommand):
    help = 'Claim and run queued analysis jobs one at a time.'

    def add_arguments(self, parser):
        parser.add_argument('--once', action='store_true', help='process at most one job and exit')
        parser.add_argument('--poll', type=float, default=5.0, help='seconds between queue checks')
        parser.add_argument('--job-id', default='', help='run one specific queued job and exit')

    def handle(self, *args, **options):
        from atlas.analysis import run_job

        once = options['once']
        poll = max(1.0, options['poll'])
        job_id = options['job_id']
        while True:
            if job_id:
                job = AnalysisJob.objects.filter(pk=job_id).first()
                if not job:
                    raise CommandError(f'job {job_id} not found')
                if job.status != AnalysisJob.Status.QUEUED:
                    raise CommandError(f'job {job_id} is {job.status}, not queued')
            else:
                with transaction.atomic():
                    job = (
                        AnalysisJob.objects.select_for_update(skip_locked=True)
                        .filter(status=AnalysisJob.Status.QUEUED)
                        .order_by('created_at')
                        .first()
                    )
                    if job:
                        job.status = AnalysisJob.Status.RUNNING
                        job.started_at = timezone.now()
                        job.message = 'Starting'
                        job.save(update_fields=['status', 'started_at', 'message'])
            if job:
                self.stdout.write(f'RUN {job.id}')
                try:
                    run_job(job)
                except Exception as exc:
                    self.stderr.write(f'FAILED {job.id}: {exc}')
                job.refresh_from_db()
                self.stdout.write(f'END {job.id} {job.status}')
                if once or job_id:
                    return
            else:
                if once:
                    self.stdout.write('IDLE')
                    return
                time.sleep(poll)
