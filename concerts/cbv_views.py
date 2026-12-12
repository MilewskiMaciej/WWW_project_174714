from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db.models import Count, Avg
from django.utils import timezone
from .models import Concert, Stage, Artist, Sponsor
from django.contrib.auth.models import User
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from .serializers import UserRegistrationSerializer, CurrentUserSerializer
from drf_spectacular.utils import extend_schema, OpenApiTypes

class StageHubSummaryAPIView(APIView):
    @extend_schema(
            summary='Statystyki platformy StageHub',
            responses={200: OpenApiTypes.OBJECT}
    )
    def get(self, request):
        now = timezone.now()
        total_concerts = Concert.objects.count()
        upcoming_concerts = Concert.objects.filter(start_time__gte=now, is_published=True).count()
        total_stages = Stage.objects.count()
        total_artists = Artist.objects.count()
        sponsorship_stats = Sponsor.objects.aggregate(avg_contribution=Avg('sponsorship_amount'))
        avg_sponsor_cost = sponsorship_stats['avg_contribution'] or 0.00
        return Response({
            "total_concerts": total_concerts,
            "upcoming_published_concerts": upcoming_concerts,
            "total_stages": total_stages,
            "total_artists": total_artists,
            "average_sponsorship_cost": round(avg_sponsor_cost, 2)
        }, status=status.HTTP_200_OK)

class UserRegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegistrationSerializer
    permission_classes = [AllowAny]

class CurrentUserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = CurrentUserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user