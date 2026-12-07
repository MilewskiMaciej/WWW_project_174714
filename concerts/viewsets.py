from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from .models import Concert, Stage
from .serializers import ConcertSerializer, ConcertListSerializer, StageSerializer
from rest_framework.permissions import IsAuthenticatedOrReadOnly, IsAuthenticated
from django.db.models import Q
from .permissions import IsAdminOrReadOnly, IsOrganizerOrReadOnly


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
    def get_queryset(self):
        user = self.request.user
        base_qs = Concert.objects.select_related('stage', 'organizer').prefetch_related(
            'sponsors', 'lineup_slots__artist', 'ticket_tiers'
        ).all()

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

    @action(detail=False, methods=['get'])
    def upcoming_highlights(self, request):
        upcoming = self.get_queryset().filter(
            start_time__gte=timezone.now(),
            is_published=True,
            status='CONFIRMED'
        ).order_by('start_time')
        serializer = self.get_serializer(upcoming, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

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
            "message": f"Koncert został anulowany.",
            "status": concert.status
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=['get'])
    def my_organized(self, request):
        my_concerts = self.get_queryset().filter(organizer=request.user).order_by('-start_time')
        serializer = self.get_serializer(my_concerts, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)