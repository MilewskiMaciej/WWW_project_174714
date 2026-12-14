from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserProfile(models.Model):
    class Role(models.TextChoices):
        USER = 'USER', 'Uczestnik (kupowanie biletów)'
        ORGANIZER = 'ORGANIZER', 'Organizator (zarządzanie eventami)'

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.USER)

    class Meta:
        verbose_name = 'Profil użytkownika'
        verbose_name_plural = 'Profile użytkowników'

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        default_role = UserProfile.Role.ORGANIZER if instance.is_superuser else UserProfile.Role.USER
        UserProfile.objects.get_or_create(user=instance, defaults={'role': default_role})