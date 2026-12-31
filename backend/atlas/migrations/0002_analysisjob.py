import uuid

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('atlas', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='AnalysisJob',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('status', models.CharField(choices=[('queued', 'Queued'), ('running', 'Running'), ('done', 'Done'), ('failed', 'Failed')], db_index=True, default='queued', max_length=16)),
                ('original_filename', models.CharField(blank=True, max_length=255)),
                ('input_file', models.FileField(blank=True, max_length=512, null=True, upload_to='atlas.job_models.job_input_path')),
                ('result_zip', models.FileField(blank=True, max_length=512, null=True, upload_to='atlas.job_models.job_result_path')),
                ('design', models.JSONField(blank=True, default=dict)),
                ('progress', models.IntegerField(default=0)),
                ('message', models.CharField(blank=True, max_length=255)),
                ('log', models.TextField(blank=True)),
                ('result_manifest', models.JSONField(blank=True, default=dict)),
                ('error', models.TextField(blank=True)),
                ('cpu_limit', models.IntegerField(default=4)),
                ('memory_limit_mb', models.IntegerField(default=30720)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('started_at', models.DateTimeField(blank=True, null=True)),
                ('finished_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={
                'ordering': ['created_at'],
                'indexes': [models.Index(fields=['status', 'created_at'], name='atlas_job_status_created_idx')],
            },
        ),
    ]
