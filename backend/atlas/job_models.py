import uuid

from django.db import models


def job_input_path(instance, filename):
    return f'{instance.id}/input.zip'


def job_result_path(instance, filename):
    return f'{instance.id}/results.zip'


class AnalysisJob(models.Model):
    """A user upload waiting for or having completed the C analysis pipeline.

    The job is deliberately a database row, not a Celery task: the deployment
    runs one worker container, so a row lock is enough to keep the queue FIFO
    and the resource limit is enforced by the container itself.
    """

    class Status(models.TextChoices):
        QUEUED = 'queued', 'Queued'
        RUNNING = 'running', 'Running'
        DONE = 'done', 'Done'
        FAILED = 'failed', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED, db_index=True)
    original_filename = models.CharField(max_length=255, blank=True)
    input_file = models.FileField(upload_to=job_input_path, max_length=512, blank=True, null=True)
    result_zip = models.FileField(upload_to=job_result_path, max_length=512, blank=True, null=True)
    design = models.JSONField(default=dict, blank=True)
    progress = models.IntegerField(default=0)
    message = models.CharField(max_length=255, blank=True)
    log = models.TextField(blank=True)
    result_manifest = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    cpu_limit = models.IntegerField(default=4)
    memory_limit_mb = models.IntegerField(default=30720)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']
        indexes = [models.Index(fields=['status', 'created_at'], name='atlas_job_status_created_idx')]

    def __str__(self):
        return str(self.id)
