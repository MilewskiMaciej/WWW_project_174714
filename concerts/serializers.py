from decimal import Decimal
from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Stage, Artist, Concert, LineupSlot, TicketTier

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
    stage_name = serializers.CharField(source='stage.name', read_only=True)
    organizer_username = serializers.CharField(source='organizer.username', read_only=True)
    lineup_slots = LineupSlotSerializer(many=True, read_only=True)
    ticket_tiers = TicketTierSerializer(many=True, read_only=True)

    class Meta:
        model = Concert
        fields = (
            'id', 'title', 'slug', 'stage', 'stage_name',
            'organizer', 'organizer_username', 'description',
            'start_time', 'end_time', 'status', 'is_published',
            'lineup_slots', 'ticket_tiers', 'created_at', 'updated_at'
        )
        read_only_fields = ('id', 'created_at', 'updated_at')

    def validate(self, attrs):
        start_time = attrs.get('start_time')
        end_time = attrs.get('end_time')
        if start_time and end_time and start_time >= end_time:
            raise serializers.ValidationError({
                'end_time': "Koniec rezerwacji sceny musi następować po dacie rozpoczęcia."
            })
        return attrs