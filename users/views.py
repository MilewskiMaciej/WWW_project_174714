from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions

from .serializers import RegisterSerializer, UserProfileSerializer
from .models import UserProfile

User = get_user_model()


@extend_schema(
    tags=["Users"],
    summary="Rejestracja nowego użytkownika",
    description="Tworzy nowe konto użytkownika w systemie StageHub. Dostępne publicznie.",
)
class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]
    serializer_class = RegisterSerializer


@extend_schema(
    tags=["Users"],
    summary="Profil zalogowanego użytkownika",
    description="Zwraca dane konta powiązanego z aktualnym tokenem JWT.",
)
class UserProfileView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserProfileSerializer

    def get_object(self):
        UserProfile.objects.get_or_create(user=self.request.user)
        return self.request.user