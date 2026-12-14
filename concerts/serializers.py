import datetime
from decimal import Decimal

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .models import Artist, Concert, LineupSlot, Sponsor, Stage, TicketOrder, TicketTier


class StageManualSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(required=True, max_length=120)
    slug = serializers.SlugField(required=True, max_length=140)
    location = serializers.CharField(required=True, max_length=255)
    capacity = serializers.IntegerField(min_value=10)
    hourly_rental_rate = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal('0.00'),
        min_value=Decimal('0.00')
    )
    created_at = serializers.DateTimeField(read_only=True)

    def create(self, validated_data):
        return Stage.objects.create(**validated_data)

    def update(self, instance, validated_data):
        instance.name = validated_data.get('name', instance.name)
        instance.slug = validated_data.get('slug', instance.slug)
        instance.location = validated_data.get('location', instance.location)
        instance.capacity = validated_data.get('capacity', instance.capacity)
        instance.hourly_rental_rate = validated_data.get('hourly_rental_rate', instance.hourly_rental_rate)
        instance.is_indoor = validated_data.get('is_indoor', instance.is_indoor)
        instance.save()
        return instance


class SponsorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sponsor
        fields = ['id', 'name', 'sponsorship_amount']
        read_only_fields = ['id']

class StageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stage
        fields = '__all__'
        read_only_fields = ('id', 'created_at')


class ArtistSerializer(serializers.ModelSerializer):
    class Meta:
        model = Artist
        fields = '__all__'
        read_only_fields = ('id', 'created_at')


class TicketTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketTier
        fields = ('id', 'concert', 'name', 'price', 'quantity_available', 'created_at')
        read_only_fields = ('id', 'created_at')

    def validate(self, attrs):
        concert = attrs.get('concert') or (self.instance.concert if self.instance else None)
        quantity = attrs.get('quantity_available')
        if concert and quantity and quantity > concert.stage.capacity:
            raise serializers.ValidationError({
                'quantity_available': f"Pula biletów ({quantity}) nie może przekraczać pojemności sceny ({concert.stage.capacity})."
            })
        return attrs


class LineupSlotSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source='artist.name', read_only=True)

    class Meta:
        model = LineupSlot
        fields = (
            'id', 'concert', 'artist', 'artist_name',
            'performance_start', 'performance_end', 'artist_fee'
        )
        read_only_fields = ('id',)

    def validate(self, attrs):
        start = attrs.get('performance_start')
        end = attrs.get('performance_end')
        concert = attrs.get('concert') or (self.instance.concert if self.instance else None)
        if start and end and start >= end:
            raise serializers.ValidationError({
                'performance_end': "Zakończenie występu nie może być wcześniej niż jego rozpoczęcie."
            })
        if concert and start and end:
            if start < concert.start_time or end > concert.end_time:
                raise serializers.ValidationError(
                    "Czas występu nie mieści się w ramach czasowych rezerwacji sceny."
                )
        return attrs


class ConcertSerializer(serializers.ModelSerializer):
    stage_name = serializers.ReadOnlyField(source='stage.name')
    organizer_username = serializers.ReadOnlyField(source='organizer.username')
    sponsors_details = SponsorSerializer(source='sponsors', many=True, read_only=True)
    sponsors_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Sponsor.objects.all(),
        source='sponsors',
        write_only=True,
        required=False
    )
    lineup_slots = LineupSlotSerializer(many=True, read_only=True)
    ticket_tiers = TicketTierSerializer(many=True, read_only=True)
    days_until_concert = serializers.SerializerMethodField()
    duration_hours = serializers.SerializerMethodField()

    class Meta:
        model = Concert
        fields = (
            'id', 'title', 'slug', 'stage', 'stage_name',
            'organizer', 'organizer_username', 'sponsors_details', 'sponsors_ids',
            'start_time', 'end_time', 'status', 'is_published',
            'days_until_concert', 'duration_hours',
            'lineup_slots', 'ticket_tiers', 'created_at', 'updated_at'
        )
        read_only_fields = ['id', 'organizer', 'created_at', 'updated_at']

    def get_days_until_concert(self, obj) -> int:
        delta = obj.start_time - timezone.now()
        return max(0, delta.days)

    def get_duration_hours(self, obj) -> float:
        delta = obj.end_time - obj.start_time
        return round(delta.total_seconds() / 3600.0, 1)

    def validate(self, attrs):
        start_time = attrs.get('start_time', getattr(self.instance, 'start_time', None))
        end_time = attrs.get('end_time', getattr(self.instance, 'end_time', None))
        stage = attrs.get('stage', getattr(self.instance, 'stage', None))
        if start_time and end_time:
            if start_time >= end_time:
                raise serializers.ValidationError({"end_time": "Koniec rezerwacji musi być późniejszy niż początek."})
            duration = (end_time - start_time).total_seconds() / 3600
            if duration < 2.0:
                raise serializers.ValidationError({"end_time": "Zarezerwowany blok czasowy musi wynosić co najmniej 2 godziny."})
        if start_time and start_time < timezone.now() + datetime.timedelta(days=7):
            raise serializers.ValidationError({
                 "start_time": "Rezerwacja sceny musi być dokonana co najmniej 7 dni przez wydarzeniem."
            })
        if stage and stage.capacity < 50:
            raise serializers.ValidationError({
                "stage": "Ta platforma nie obsługuje rezerwacji dla scen mniejszych niż 50 osób."
            })
        return attrs

class ConcertListSerializer(serializers.ModelSerializer):
    stage_name = serializers.ReadOnlyField(source='stage.name')
    organizer_username = serializers.ReadOnlyField(source='organizer.username')
    total_sponsors = serializers.IntegerField(source='sponsors.count', read_only=True)
    class Meta:
        model = Concert
        fields = [
            'id', 'title', 'slug', 'stage_name', 'organizer_username',
            'start_time', 'end_time', 'status', 'is_published', 'total_sponsors'
        ]

class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, required=True, validators=[validate_password], style={'input_type': 'password'}
    )
    password_confirm = serializers.CharField(
        write_only=True, required=True, style={'input_type': 'password'}
    )

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'password', 'password_confirm']

    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Użytkownik z tym adresem e-mail już istnieje.")
        return value

    def validate(self, attrs):
        if attrs['password'] != attrs['password_confirm']:
            raise serializers.ValidationError({"password_confirm": "Podane hasła nie są identyczne."})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm')
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data.get('email', ''),
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', '')
        )
        return user

class CurrentUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'date_joined']
        read_only_fields = ['id', 'username', 'date_joined']

class TicketOrderSerializer(serializers.ModelSerializer):
    concert_title = serializers.CharField(source='ticket_tier.concert.title', read_only=True)
    tier_name = serializers.CharField(source='ticket_tier.name', read_only=True)

    class Meta:
        model = TicketOrder
        fields = ['id', 'ticket_tier', 'concert_title', 'tier_name', 'quantity', 'total_price', 'purchased_at']
        read_only_fields = ['id', 'total_price', 'purchased_at']

    def create(self, validated_data):
        quantity = validated_data['quantity']
        tier_id = validated_data['ticket_tier'].id
        buyer = self.context['request'].user

        with transaction.atomic():
            tier = TicketTier.objects.select_for_update().select_related('concert').get(pk=tier_id)

            if not tier.concert.is_published:
                raise serializers.ValidationError("Nie można kupić biletów na nieopublikowany koncert.")

            if tier.concert.status in ['CANCELLED', 'COMPLETED']:
                raise serializers.ValidationError(
                    f"Nie można kupić biletów — koncert ma status: {tier.concert.get_status_display()}."
                )

            if tier.quantity_available < quantity:
                raise serializers.ValidationError(
                    f"Brak wystarczającej liczby biletów. Pozostało w puli: {tier.quantity_available}."
                )

            tier.quantity_available -= quantity
            tier.save(update_fields=['quantity_available'])

            return TicketOrder.objects.create(
                buyer=buyer,
                ticket_tier=tier,
                quantity=quantity,
                total_price=tier.price * quantity,
            )