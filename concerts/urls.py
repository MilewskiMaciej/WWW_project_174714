from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views, cbv_views
from .viewsets import StageViewSet, ConcertViewSet

app_name = 'concerts'

router = DefaultRouter()
router.register(r'stages', StageViewSet, basename='stage')
router.register(r'concerts', ConcertViewSet, basename='concert')

urlpatterns = [
    path('', views.concert_list, name='concert-list'),
    path('api/v1/summary', cbv_views.StageHubSummaryAPIView.as_view(), name='api-summary'),
    path('api/v1', include(router.urls)),
]