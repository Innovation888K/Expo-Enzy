from rest_framework import serializers

from .models import (Assay, Axis, Contrast, CoreAxisCount, CoreTarget, DoseCurve,
                     Enzyme, EnzymeAxis, Study, Target)


class StudySerializer(serializers.ModelSerializer):
    class Meta:
        model = Study
        fields = ['accession', 'title', 'abstract', 'n_assays', 'n_contrasts', 'n_features',
                  'polarity', 'matrix', 'factors', 'axes', 'has_metadata']


class StudyListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Study
        fields = ['accession', 'title', 'n_assays', 'n_contrasts', 'polarity', 'axes']


class AssaySerializer(serializers.ModelSerializer):
    study_accession = serializers.CharField(source='study_id', read_only=True)

    class Meta:
        model = Assay
        fields = ['block', 'study_accession', 'polarity', 'fraction', 'matrix', 'factor',
                  'n_contrasts', 'n_features']


class AxisSerializer(serializers.ModelSerializer):
    class Meta:
        model = Axis
        fields = ['slug', 'label', 'source_label', 'n_contrasts', 'examples']


class EnzymeListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enzyme
        fields = ['ec', 'name', 'ec_class', 'is_partial', 'degree', 'n_top20',
                  'n_contrasts_top20', 'n_studies_top20', 'is_core', 'tier',
                  'identity_class', 'core_z']


class EnzymeSerializer(serializers.ModelSerializer):
    core_detail = serializers.SerializerMethodField()
    axes = serializers.SerializerMethodField()

    class Meta:
        model = Enzyme
        fields = ['ec', 'name', 'ec_class', 'ec_class_no', 'is_partial', 'degree',
                  'n_top20', 'n_contrasts_top20', 'n_studies_top20',
                  'sig_contrasts', 'sig_studies',
                  'z_identity', 'z_shuffled', 'obs_real', 'obs_shuffled',
                  'loo_min_z', 'loo_median_z', 'loo_folds_ge5', 'loo_folds',
                  'halves_min_z', 'halves_pos_rate',
                  'paired_real', 'paired_shuffled', 'llr',
                  'is_core', 'tier', 'identity_class', 'core_z', 'core_axes',
                  'core_detail', 'axes']

    def get_core_detail(self, obj):
        try:
            return CoreTargetSerializer(obj.core_detail).data
        except CoreTarget.DoesNotExist:
            return None

    def get_axes(self, obj):
        qs = obj.axis_links.select_related('axis').order_by('-n_blocks_rank20')[:20]
        return [{'axis': a.axis.slug, 'label': a.axis.label,
                 'n_blocks_rank20': a.n_blocks_rank20} for a in qs]


class TargetSerializer(serializers.ModelSerializer):
    enzyme_name = serializers.CharField(source='enzyme.name', read_only=True)
    enzyme_is_core = serializers.BooleanField(source='enzyme.is_core', read_only=True)

    class Meta:
        model = Target
        fields = ['enzyme_id', 'enzyme_name', 'enzyme_is_core', 'score', 'p', 'q', 'rank']


class ContrastListSerializer(serializers.ModelSerializer):
    study = serializers.CharField(source='block.study_id', read_only=True)
    polarity = serializers.CharField(source='block.polarity', read_only=True)

    class Meta:
        model = Contrast
        fields = ['contrast_id', 'block_id', 'study', 'polarity', 'group_a', 'group_b',
                  'n_a', 'n_b', 'axes', 'matrix', 'n_sig_q05', 'has_targets']


class ContrastSerializer(ContrastListSerializer):
    class Meta(ContrastListSerializer.Meta):
        fields = ContrastListSerializer.Meta.fields + [
            'baseline', 'orientation', 'factor', 'n_features', 'n_matched', 'n_ref', 'subtype']


class CoreTargetSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source='enzyme.name', read_only=True)

    class Meta:
        model = CoreTarget
        fields = ['enzyme_id', 'name', 'degree', 'observed_top20', 'robust_z', 'loo_min_z',
                  'halves_min_z', 'halves_pos_rate', 'paired_real', 'paired_shuffled',
                  'delta_z', 'identity_class', 'tier', 'n_contrasts_top20', 'n_studies',
                  'n_axes', 'top_axes', 'blocks_ge5_levels', 'blocks_monotone_p05',
                  'median_abs_tau_ge5']


class CoreAxisCountSerializer(serializers.ModelSerializer):
    label = serializers.CharField(source='axis.label', read_only=True)

    class Meta:
        model = CoreAxisCount
        fields = ['enzyme_id', 'axis_id', 'label', 'n_contrasts']


class DoseCurveSerializer(serializers.ModelSerializer):
    class Meta:
        model = DoseCurve
        fields = ['enzyme_id', 'block', 'level', 'score', 'n_levels', 'kendall_tau', 'mid_p']
