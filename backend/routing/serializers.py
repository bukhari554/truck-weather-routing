from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers


class PlaceField(serializers.Field):
    """A place is either free text or {"label", "lat", "lon"} from autocomplete."""

    def to_internal_value(self, data):
        if isinstance(data, str) and data.strip():
            return data.strip()
        if isinstance(data, dict):
            try:
                lat, lon = float(data["lat"]), float(data["lon"])
            except (KeyError, TypeError, ValueError):
                raise serializers.ValidationError("Place needs numeric lat and lon.")
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise serializers.ValidationError("Coordinates out of range.")
            return {"label": str(data.get("label", ""))[:200], "lat": lat, "lon": lon}
        raise serializers.ValidationError("Enter a place name or pick one from the list.")

    def to_representation(self, value):
        return value


class PlanRequestSerializer(serializers.Serializer):
    origin = PlaceField()
    destination = PlaceField()
    departure = serializers.DateTimeField()
    load_lb = serializers.FloatField(min_value=0, max_value=200_000)
    interval_mi = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_departure(self, value):
        now = timezone.now()
        if value < now - timedelta(hours=6):
            raise serializers.ValidationError("Departure can't be in the past.")
        if value > now + timedelta(days=7):
            raise serializers.ValidationError("Forecasts are only reliable up to 7 days ahead.")
        return value.astimezone(timezone.UTC)


class HeatmapRequestSerializer(serializers.Serializer):
    south = serializers.FloatField(min_value=-90, max_value=90)
    west = serializers.FloatField(min_value=-180, max_value=180)
    north = serializers.FloatField(min_value=-90, max_value=90)
    east = serializers.FloatField(min_value=-180, max_value=180)
    start = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["south"] >= attrs["north"] or attrs["west"] >= attrs["east"]:
            raise serializers.ValidationError("Invalid bounding box.")
        if attrs["north"] - attrs["south"] > 30 or attrs["east"] - attrs["west"] > 60:
            raise serializers.ValidationError("Area too large.")
        attrs["start"] = attrs["start"].astimezone(timezone.UTC).replace(
            minute=0, second=0, microsecond=0
        )
        return attrs
