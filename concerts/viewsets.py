from datetime import timedelta

from django.db import transaction
from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import filters, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .filters import ConcertFilter
from .models import Concert, Stage, TicketOrder
from .pagination import StandardResultsSetPagination
from .permissions import IsAdminOrReadOnly, IsOrganizerOrReadOnly, IsOrganizerRole
from .serializers import (
    ConcertListSerializer,
    ConcertSerializer,
    StageSerializer,
    TicketOrderSerializer,
)


class StageViewSet(viewsets.ModelViewSet):
    queryset = Stage.objects.all()
    serializer_class = StageSerializer
    permission_classes = [IsAdminOrReadOnly]
    def destroy(self, request, *args, **kwargs):
        stage = self.get_object()
        if stage.concerts.exists():
            return Response(
                {"error": "Nie można usunąć sceny, która ma zaplanowane koncerty."},
                status=status.HTTP_400_BAD_REQUEST
            )
        return super().destroy(request, *args, **kwargs)

class ConcertViewSet(viewsets.ModelViewSet):
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = ConcertFilter
    search_fields = ['title', 'stage__name', 'stage__location', 'sponsors__name']
    ordering_fields = ['start_time', 'created_at', 'stage__capacity']
    ordering = ['start_time']
    
    def get_queryset(self):
        user = self.request.user
        base_qs = Concert.objects.select_related('stage', 'organizer').prefetch_related(
            'sponsors', 'lineup_slots__artist', 'ticket_tiers'
        ).distinct()

        if user.is_authenticated and user.is_staff:
            return base_qs

        if user.is_authenticated:
            return base_qs.filter(Q(is_published=True) | Q(organizer=user))

        return base_qs.filter(is_published=True)

    def get_serializer_class(self):
        if self.action in ['list', 'upcoming_highlights']:
            return ConcertListSerializer
        return ConcertSerializer

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)

    def get_permissions(self):
        if self.action in ['list', 'retrieve', 'upcoming_highlights']:
            permission_classes = [permissions.AllowAny]
        elif self.action in ['create', 'my_organized']:
            permission_classes = [permissions.IsAuthenticated, IsOrganizerRole]
        else:
            permission_classes = [permissions.IsAuthenticated, IsOrganizerRole, IsOrganizerOrReadOnly]
        return [permission() for permission in permission_classes]
    
    @action(detail=False, methods=['get'])
    def upcoming_highlights(self, request):
        upcoming = self.get_queryset().filter(
            start_time__gte=timezone.now(),
            is_published=True,
            status='CONFIRMED'
        ).order_by('start_time')
        serializer = self.get_serializer(upcoming, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(request=None)
    @action(detail=True, methods=['post'])
    def cancel_reservation(self, request, pk=None):
        concert = self.get_object()
        if concert.status == 'CANCELLED':
            return Response({"error": "Ten koncert został już anulowany."}, status=status.HTTP_400_BAD_REQUEST)
        if concert.status == 'COMPLETED':
            return Response({"error": "Nie można anulować pomyślnie zakończonego koncertu."}, status=status.HTTP_400_BAD_REQUEST)
        concert.status = 'CANCELLED'
        concert.is_published = False
        concert.save(update_fields=['status', 'is_published', 'updated_at'])
        return Response({
            "message": "Koncert został anulowany.",
            "status": concert.status
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'])
    def my_organized(self, request):
        my_concerts = self.get_queryset().filter(organizer=request.user).order_by('-start_time')
        serializer = self.get_serializer(my_concerts, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Transakcyjna zmiana terminu koncertu",
        description="Zmienia start_time i end_time koncertu z blokadą sceny (select_for_update) w celu uniknięcia kolizji terminów.",
        request={
            'application/json': {
                'type': 'object',
                'properties': {
                    'new_start_time': {'type': 'string', 'format': 'date-time'},
                    'new_end_time': {'type': 'string', 'format': 'date-time'},
                },
                'required': ['new_start_time', 'new_end_time'],
            }
        },
        responses={
            200: OpenApiResponse(description="Termin koncertu został pomyślnie zmieniony."),
            400: OpenApiResponse(description="Błędny format daty lub naruszenie reguł biznesowych."),
            403: OpenApiResponse(description="Brak uprawnień."),
            409: OpenApiResponse(description="Scena jest już zajęta w tym terminie."),
        }
    )
    @action(detail=True, methods=['post'])
    def reschedule(self, request, pk=None):
        concert_obj = self.get_object()
        raw_start = request.data.get('new_start_time')
        raw_end = request.data.get('new_end_time')
        if not raw_start or not raw_end:
            return Response(
                {"error": "Wymagane są pola 'new_start_time' oraz 'new_end_time'."},
                status=status.HTTP_400_BAD_REQUEST
            )

        new_start = parse_datetime(raw_start)
        new_end = parse_datetime(raw_end)
        if not new_start or not new_end:
            return Response(
                {"error": "Nieprawidłowy format daty."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if timezone.is_naive(new_start):
            new_start = timezone.make_aware(new_start)
        if timezone.is_naive(new_end):
            new_end = timezone.make_aware(new_end)

        if new_start >= new_end or (new_end - new_start).total_seconds() < 7200:
            return Response(
                {"error": "Koncert musi trwać co najmniej 2 godziny."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if new_start < timezone.now() + timedelta(days=7):
            return Response(
                {"error": "Nowy termin musi być oddalony o co najmniej 7 dni."},
                status=status.HTTP_400_BAD_REQUEST
            )

        
        with transaction.atomic():
            stage = Stage.objects.select_for_update().get(pk=concert_obj.stage_id)
            concert = Concert.objects.select_for_update().get(pk=concert_obj.pk)
            has_conflict = Concert.objects.filter(
                stage=stage,
                start_time__lt=new_end,
                end_time__gt=new_start
            ).exclude(pk=concert.pk).exclude(status='CANCELLED').exists()
            if has_conflict:
                return Response(
                    {"error": "Scena jest już zarezerwowana w podanym przedziale czasowym."},
                    status=status.HTTP_409_CONFLICT
                )

            old_start = concert.start_time
            concert.start_time = new_start
            concert.end_time = new_end
            concert.save(update_fields=['start_time', 'end_time', 'updated_at'])

        return Response({
            "message": "Termin koncertu został zaktualizowany.",
            "old_start_time": old_start,
            "new_start_time": concert.start_time,
            "new_end_time": concert.end_time,
        }, status=status.HTTP_200_OK)

    @extend_schema(
        summary="Raport finansowy i statystyczny koncertu",
        description="Zwraca zagregowane dane ORM (Count, Sum, Avg) dotyczące sponsorów, gaży artystów i pul biletowych.",
        responses={
            200: OpenApiResponse(description="Raport wygenerowany pomyślnie."),
            403: OpenApiResponse(description="Dostęp tylko dla organizatora lub administratora."),
        }
    )
    @action(detail=True, methods=['get'])
    def financial_report(self, request, pk=None):
        concert = self.get_object()
        if not (request.user.is_staff or request.user.is_superuser or concert.organizer_id == request.user.id):
            return Response(
                {"detail": "Dostęp tylko dla organizatora tego koncertu lub administratora."},
                status=status.HTTP_403_FORBIDDEN,
            )
        sponsor_stats = concert.sponsors.aggregate(
            sponsors_count=Count('id'),
            total_sponsorship=Sum('sponsorship_amount')
        )
        lineup_stats = concert.lineup_slots.aggregate(
            artists_count=Count('id'),
            total_artist_fees=Sum('artist_fee')
        )
        ticket_stats = concert.ticket_tiers.aggregate(
            tiers_count=Count('id'),
            total_tickets_available=Sum('quantity_available'),
            avg_ticket_price=Avg('price')
        )

        return Response({
            "concert_id": concert.id,
            "title": concert.title,
            "sponsors_count": sponsor_stats['sponsors_count'],
            "total_sponsorship_pln": float(sponsor_stats['total_sponsorship'] or 0),
            "artists_count": lineup_stats['artists_count'],
            "total_artist_fees_pln": float(lineup_stats['total_artist_fees'] or 0),
            "ticket_tiers_count": ticket_stats['tiers_count'],
            "total_tickets_available": ticket_stats['total_tickets_available'] or 0,
            "average_ticket_price_pln": round(float(ticket_stats['avg_ticket_price'] or 0), 2),
        }, status=status.HTTP_200_OK)

@extend_schema(tags=["Tickets"])
class TicketOrderViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = TicketOrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False) or not self.request.user.is_authenticated:
            return TicketOrder.objects.none()
        qs = TicketOrder.objects.select_related('ticket_tier__concert', 'buyer')
        if self.request.user.is_superuser or self.request.user.is_staff:
            return qs
        return qs.filter(buyer=self.request.user)