from django.urls import path
from . import views, api_views

app_name = 'concerts'

urlpatterns = [
    path('', views.concert_list, name='concert-list'),
    path('api/concerts/', api_views.concert_list_create_api, name='api-concert-list'),
    path('api/concerts/<int:pk>/', api_views.concert_detail_api, name='api-concert-detail'),
    path('api/stages/', api_views.stage_list_create_api, name='api-stage-list'),
    path('api/stages/<int:pk>/', api_views.stage_detail_api, name='api-stage-detail'),
]