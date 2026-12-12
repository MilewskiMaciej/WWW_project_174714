import django_filters

from .models import Concert


class ConcertFilter(django_filters.FilterSet):
    date_from = django_filters.IsoDateTimeFilter(field_name='start_time', lookup_expr='gte')
    date_to = django_filters.IsoDateTimeFilter(field_name='start_time', lookup_expr='lte')
    min_capacity = django_filters.NumberFilter(field_name='stage__capacity', lookup_expr='gte')
    max_capacity = django_filters.NumberFilter(field_name='stage__capacity', lookup_expr='lte')
    min_ticket_price = django_filters.NumberFilter(field_name='ticket_tiers__price', lookup_expr='gte')
    max_ticket_price = django_filters.NumberFilter(field_name='ticket_tiers__price', lookup_expr='lte')
    sponsor = django_filters.CharFilter(field_name='sponsors__name', lookup_expr='icontains')

    class Meta:
        model = Concert
        fields = ['stage', 'status', 'is_published', 'organizer']