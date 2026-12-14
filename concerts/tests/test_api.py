from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from concerts.models import Concert, Sponsor, Stage
from users.models import UserProfile


class StageHubAPITestCase(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username='organizer', password='SafePassword123!')
        self.organizer.profile.role = UserProfile.Role.ORGANIZER
        self.organizer.profile.save()
        self.other_user = User.objects.create_user(username='other_user', password='SafePassword123!')
        self.stage = Stage.objects.create(
            name="Ergo Arena",
            slug="ergo-arena",
            location="Gdańsk/Sopot",
            capacity=11000,
            hourly_rental_rate=Decimal('2500.00')
        )
        self.sponsor = Sponsor.objects.create(
            name="TechCorp",
            sponsorship_amount=Decimal('50000.00')
        )
        self.start = timezone.now() + timedelta(days=14)
        self.end = self.start + timedelta(hours=4)
        self.concert = Concert.objects.create(
            title="Jesienna Trasa 2026",
            slug="jesienna-trasa-2026",
            stage=self.stage,
            organizer=self.organizer,
            start_time=self.start,
            end_time=self.end,
            status='CONFIRMED',
            is_published=True
        )
        self.concert.sponsors.add(self.sponsor)
    def test_create_concert_unauthenticated_returns_401(self):
        payload = {
            "title": "Nieautoryzowany Koncert",
            "slug": "nieautoryzowany-koncert",
            "stage": self.stage.id,
            "start_time": (timezone.now() + timedelta(days=20)).isoformat(),
            "end_time": (timezone.now() + timedelta(days=20, hours=3)).isoformat(),
        }
        response = self.client.post('/concerts/api/v1/concerts/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    def test_update_concert_by_non_organizer_returns_403(self):
        self.client.force_authenticate(user=self.other_user)
        url = f'/concerts/api/v1/concerts/{self.concert.id}/'
        response = self.client.patch(url, {"title": "Przejęty Koncert"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.concert.refresh_from_db()
        self.assertEqual(self.concert.title, "Jesienna Trasa 2026")
    def test_create_concert_invalid_duration_returns_400(self):
        self.client.force_authenticate(user=self.organizer)
        too_soon = timezone.now() + timedelta(days=2)
        payload = {
            "title": "Zbyt Szybki Koncert",
            "slug": "zbyt-szybki-koncert",
            "stage": self.stage.id,
            "start_time": too_soon.isoformat(),
            "end_time": (too_soon + timedelta(hours=1)).isoformat(),
        }
        response = self.client.post('/concerts/api/v1/concerts/', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
    def test_reschedule_concert_conflict_returns_409(self):
        second_start = timezone.now() + timedelta(days=30)
        second_end = second_start + timedelta(hours=3)
        Concert.objects.create(
            title="Drugi Koncert",
            slug="drugi-koncert",
            stage=self.stage,
            organizer=self.organizer,
            start_time=second_start,
            end_time=second_end,
            status='CONFIRMED',
            is_published=True
        )
        self.client.force_authenticate(user=self.organizer)
        url = f'/concerts/api/v1/concerts/{self.concert.id}/reschedule/'
        payload = {
            "new_start_time": (second_start + timedelta(hours=1)).isoformat(),
            "new_end_time": (second_end + timedelta(hours=2)).isoformat(),
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
    def test_financial_report_and_range_filtering(self):
        self.client.force_authenticate(user=self.organizer)
        report_url = f'/concerts/api/v1/concerts/{self.concert.id}/financial_report/'
        report_res = self.client.get(report_url)
        self.assertEqual(report_res.status_code, status.HTTP_200_OK)
        self.assertEqual(report_res.data['sponsors_count'], 1)
        self.assertEqual(report_res.data['total_sponsorship_pln'], 50000.0)
        filter_res = self.client.get('/concerts/api/v1/concerts/?min_capacity=5000&max_capacity=15000')
        self.assertEqual(filter_res.status_code, status.HTTP_200_OK)
        self.assertEqual(filter_res.data['count'], 1)