from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import cbv_views, views
from .viewsets import ConcertViewSet, StageViewSet

app_name = 'concerts'

router = DefaultRouter()
router.register(r'stages', StageViewSet, basename='stage')
router.register(r'concerts', ConcertViewSet, basename='concert')

urlpatterns = [
    path('', views.concert_list, name='concert-list'),
    path('api/v1/summary', cbv_views.StageHubSummaryAPIView.as_view(), name='api-summary'),
    path('api/v1/', include(router.urls)),
    path('api/register/', cbv_views.UserRegisterView.as_view(), name='api-register'),
    path('api/me/', cbv_views.CurrentUserProfileView.as_view(), name='api-me'),
]