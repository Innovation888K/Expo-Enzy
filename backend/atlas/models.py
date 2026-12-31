"""Read-only data model for the Exposure Target Atlas.

Every table here is loaded from the ES&T delivery mirror by
``manage.py load_atlas``. Nothing in the site writes to these rows: the
database is a published snapshot, not an editable store.
"""
from django.db import models


class Study(models.Model):
    accession = models.CharField(max_length=32, primary_key=True)
    title = models.TextField(blank=True)
    abstract = models.TextField(blank=True)
    n_assays = models.IntegerField(default=0)
    n_contrasts = models.IntegerField(default=0)
    n_features = models.BigIntegerField(default=0)
    polarity = models.CharField(max_length=64, blank=True)
    matrix = models.CharField(max_length=128, blank=True)
    factors = models.TextField(blank=True)
    axes = models.CharField(max_length=256, blank=True)
    has_metadata = models.BooleanField(default=False)

    class Meta:
        ordering = ['accession']
        indexes = [models.Index(fields=['-n_contrasts'])]

    def __str__(self):
        return self.accession


class Assay(models.Model):
    block = models.CharField(max_length=96, primary_key=True)
    study = models.ForeignKey(Study, on_delete=models.CASCADE, related_name='assays')
    polarity = models.CharField(max_length=24, blank=True)
    fraction = models.CharField(max_length=32, blank=True)
    matrix = models.CharField(max_length=64, blank=True)
    factor = models.TextField(blank=True)
    n_contrasts = models.IntegerField(default=0)
    n_features = models.IntegerField(default=0)

    class Meta:
        ordering = ['block']

    def __str__(self):
        return self.block


class Axis(models.Model):
    """A curated exposure category.

    The upstream labels are Chinese and one contains a slash. A slash cannot
    survive as a URL segment (Django decodes %2F before routing), so the URL
    key is an ASCII slug and the readable title lives in its own column.
    """
    slug = models.CharField(max_length=48, primary_key=True)
    label = models.CharField(max_length=96)
    source_label = models.CharField(max_length=64, blank=True)
    n_contrasts = models.IntegerField(default=0)
    examples = models.TextField(blank=True)

    class Meta:
        ordering = ['-n_contrasts']

    def __str__(self):
        return self.label


class Enzyme(models.Model):
    ec = models.CharField(max_length=32, primary_key=True)
    name = models.CharField(max_length=256, blank=True)
    ec_class = models.CharField(max_length=64, blank=True)
    ec_class_no = models.CharField(max_length=4, blank=True)
    is_partial = models.BooleanField(default=False)
    degree = models.IntegerField(null=True, blank=True)

    n_top20 = models.IntegerField(default=0)
    n_contrasts_top20 = models.IntegerField(default=0)
    n_studies_top20 = models.IntegerField(default=0)
    sig_contrasts = models.IntegerField(default=0)
    sig_studies = models.IntegerField(default=0)

    z_identity = models.FloatField(null=True, blank=True)
    z_shuffled = models.FloatField(null=True, blank=True)
    obs_real = models.IntegerField(null=True, blank=True)
    obs_shuffled = models.IntegerField(null=True, blank=True)

    loo_min_z = models.FloatField(null=True, blank=True)
    loo_median_z = models.FloatField(null=True, blank=True)
    loo_folds_ge5 = models.IntegerField(null=True, blank=True)
    loo_folds = models.IntegerField(null=True, blank=True)
    halves_min_z = models.FloatField(null=True, blank=True)
    halves_pos_rate = models.FloatField(null=True, blank=True)

    paired_real = models.IntegerField(null=True, blank=True)
    paired_shuffled = models.IntegerField(null=True, blank=True)
    llr = models.FloatField(null=True, blank=True)

    is_core = models.BooleanField(default=False)
    tier = models.CharField(max_length=4, blank=True)
    identity_class = models.CharField(max_length=24, blank=True)
    core_z = models.FloatField(null=True, blank=True)
    core_axes = models.TextField(blank=True)

    class Meta:
        ordering = ['-n_top20']
        indexes = [
            models.Index(fields=['-n_top20']),
            models.Index(fields=['is_core', 'tier']),
            models.Index(fields=['ec_class_no']),
        ]

    def __str__(self):
        return self.ec


class Contrast(models.Model):
    contrast_id = models.IntegerField(primary_key=True)
    block = models.ForeignKey(Assay, on_delete=models.CASCADE, related_name='contrasts', db_column='block')
    group_a = models.CharField(max_length=512)
    group_b = models.CharField(max_length=512)
    n_a = models.IntegerField(default=0)
    n_b = models.IntegerField(default=0)
    baseline = models.CharField(max_length=512, blank=True)
    orientation = models.CharField(max_length=24, blank=True)
    factor = models.TextField(blank=True)
    matrix = models.CharField(max_length=64, blank=True)
    n_features = models.IntegerField(default=0)
    n_matched = models.IntegerField(default=0)
    n_ref = models.IntegerField(default=0)
    n_sig_q05 = models.IntegerField(default=0)
    axes = models.CharField(max_length=256, blank=True)
    subtype = models.TextField(blank=True)
    has_targets = models.BooleanField(default=True)

    class Meta:
        ordering = ['contrast_id']
        indexes = [
            models.Index(fields=['block']),
            models.Index(fields=['has_targets']),
            models.Index(fields=['n_sig_q05']),
        ]

    def __str__(self):
        return '%s: %s vs %s' % (self.block_id, self.group_a, self.group_b)


class ContrastAxis(models.Model):
    contrast = models.ForeignKey(Contrast, on_delete=models.CASCADE, related_name='axis_links')
    axis = models.ForeignKey(Axis, on_delete=models.CASCADE, related_name='contrast_links')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['contrast', 'axis'], name='uniq_contrast_axis')]
        indexes = [models.Index(fields=['axis'])]


class Target(models.Model):
    """One enzyme scored in one contrast. score <= -9999 means the enzyme had
    no usable substrate in that contrast and is excluded from every ranking."""
    contrast = models.ForeignKey(Contrast, on_delete=models.CASCADE, related_name='targets')
    enzyme = models.ForeignKey(Enzyme, on_delete=models.CASCADE, related_name='targets', db_column='enzyme')
    score = models.FloatField()
    p = models.FloatField(null=True)
    q = models.FloatField(null=True)
    rank = models.IntegerField()

    class Meta:
        indexes = [
            models.Index(fields=['contrast']),
            models.Index(fields=['enzyme']),
            models.Index(fields=['rank']),
            models.Index(fields=['contrast', 'rank']),
        ]


class EnzymeAxis(models.Model):
    axis = models.ForeignKey(Axis, on_delete=models.CASCADE, related_name='enzyme_links')
    enzyme = models.ForeignKey(Enzyme, on_delete=models.CASCADE, related_name='axis_links', db_column='enzyme')
    n_blocks_rank20 = models.IntegerField(default=0)

    class Meta:
        ordering = ['-n_blocks_rank20']
        indexes = [models.Index(fields=['axis', '-n_blocks_rank20'])]


class CoreTarget(models.Model):
    enzyme = models.OneToOneField(Enzyme, on_delete=models.CASCADE, related_name='core_detail', primary_key=True)
    degree = models.IntegerField(null=True)
    observed_top20 = models.IntegerField(null=True)
    robust_z = models.FloatField(null=True)
    loo_min_z = models.FloatField(null=True)
    halves_min_z = models.FloatField(null=True)
    halves_pos_rate = models.FloatField(null=True)
    paired_real = models.IntegerField(null=True)
    paired_shuffled = models.IntegerField(null=True)
    delta_z = models.FloatField(null=True)
    identity_class = models.CharField(max_length=24, blank=True)
    tier = models.CharField(max_length=4, blank=True)
    n_contrasts_top20 = models.IntegerField(null=True)
    n_studies = models.IntegerField(null=True)
    n_axes = models.IntegerField(null=True)
    top_axes = models.TextField(blank=True)
    blocks_ge5_levels = models.IntegerField(null=True)
    blocks_monotone_p05 = models.IntegerField(null=True)
    median_abs_tau_ge5 = models.FloatField(null=True)

    class Meta:
        ordering = ['tier', '-robust_z']


class CoreAxisCount(models.Model):
    enzyme = models.ForeignKey(Enzyme, on_delete=models.CASCADE, related_name='core_axis_counts', db_column='enzyme')
    axis = models.ForeignKey(Axis, on_delete=models.CASCADE, related_name='core_counts')
    n_contrasts = models.IntegerField(default=0)

    class Meta:
        ordering = ['-n_contrasts']
        indexes = [models.Index(fields=['enzyme', '-n_contrasts'])]


class DoseCurve(models.Model):
    enzyme = models.ForeignKey(Enzyme, on_delete=models.CASCADE, related_name='dose_points', db_column='enzyme')
    tier = models.CharField(max_length=4, blank=True)
    block = models.CharField(max_length=96, blank=True)
    level = models.FloatField()
    score = models.FloatField()
    n_levels = models.IntegerField(default=0)
    kendall_tau = models.FloatField(null=True)
    mid_p = models.FloatField(null=True)

    class Meta:
        ordering = ['enzyme', 'block', 'level']
        indexes = [models.Index(fields=['enzyme', 'block'])]


class Figure(models.Model):
    """A published figure. Images themselves live in the static volume."""
    slug = models.SlugField(primary_key=True)
    title = models.CharField(max_length=200)
    caption = models.TextField(blank=True)
    section = models.CharField(max_length=16, default='main')
    order = models.IntegerField(default=0)
    file = models.CharField(max_length=120)

    class Meta:
        ordering = ['section', 'order']

    def __str__(self):
        return self.slug


from .job_models import AnalysisJob  # noqa: E402,F401
