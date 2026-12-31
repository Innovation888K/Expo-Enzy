from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import job_views, local_views, views

router = DefaultRouter()
router.register('studies', views.StudyViewSet, basename='study')
router.register('assays', views.AssayViewSet, basename='assay')
router.register('contrasts', views.ContrastViewSet, basename='contrast')
router.register('enzymes', views.EnzymeViewSet, basename='enzyme')
router.register('axes', views.AxisViewSet, basename='axis')
router.register('core', views.CoreViewSet, basename='core')
router.register('figures', views.FigureViewSet, basename='figure')

urlpatterns = [
    path('health/', views.HealthView.as_view()),
    path('meta/', views.MetaView.as_view()),
    path('releases/', views.ReleaseNotesView.as_view()),
    path('download/', views.DownloadListView.as_view()),
    path('download/<slug:slug>/', views.DownloadView.as_view()),
    path('local/bundle/', local_views.LocalBundleView.as_view()),
    path('local/agent/', local_views.LocalAgentDownloadView.as_view()),
    path('jobs/', job_views.JobUploadView.as_view()),
    path('jobs/config/', job_views.JobConfigView.as_view()),
    path('jobs/<uuid:job_id>/', job_views.JobDetailView.as_view()),
    path('jobs/<uuid:job_id>/download/', job_views.JobDownloadView.as_view()),
    path('jobs/<uuid:job_id>/files/', job_views.JobFileView.as_view()),
    path('', include(router.urls)),
]
