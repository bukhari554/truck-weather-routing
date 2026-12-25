import logging

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .serializers import HeatmapRequestSerializer, PlanRequestSerializer
from .services import geocode, planner
from .services.http import UpstreamError

log = logging.getLogger(__name__)


def _upstream_failed(exc):
    log.warning("upstream error: %s", exc)
    return Response({"detail": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


@api_view(["GET"])
def health(request):
    return Response({"ok": True})


@api_view(["GET"])
def geocode_search(request):
    try:
        return Response(geocode.search(request.query_params.get("q", "")))
    except UpstreamError as exc:
        return _upstream_failed(exc)


@api_view(["POST"])
def plan(request):
    body = PlanRequestSerializer(data=request.data)
    body.is_valid(raise_exception=True)
    d = body.validated_data
    try:
        result = planner.plan_trip(
            d["origin"], d["destination"], d["departure"], d["load_lb"], int(d["interval_mi"])
        )
    except UpstreamError as exc:
        return _upstream_failed(exc)
    if not result["routes"]:
        return Response(
            {"detail": "No drivable route found between these places."},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    return Response(result)


@api_view(["GET"])
def heatmap(request):
    body = HeatmapRequestSerializer(data=request.query_params)
    body.is_valid(raise_exception=True)
    d = body.validated_data
    try:
        return Response(
            planner.corridor_heatmap(d["south"], d["west"], d["north"], d["east"], d["start"])
        )
    except UpstreamError as exc:
        return _upstream_failed(exc)
