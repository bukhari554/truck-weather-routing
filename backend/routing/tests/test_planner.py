from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import SimpleTestCase

from routing.services import planner


def straight_route(miles, mph=50, segments=100):
    """A fake route heading north, split into equal segments."""
    seg = miles / segments
    deg_per_mile = 1 / 69.0
    coords = [(30 + i * seg * deg_per_mile, -97.0) for i in range(segments + 1)]
    return {
        "coords": coords,
        "seg_miles": [seg] * segments,
        "seg_hours": [seg / mph] * segments,
        "distance_mi": miles,
        "duration_h": miles / mph,
    }


class Checkpoints(SimpleTestCase):
    def test_spacing_and_endpoints(self):
        cps = planner.sample_checkpoints(straight_route(120), 25)
        self.assertEqual([round(c["mile"], 3) for c in cps], [0, 25, 50, 75, 100, 120])
        self.assertAlmostEqual(cps[2]["hours"], 1.0)

    def test_no_duplicate_finish(self):
        cps = planner.sample_checkpoints(straight_route(100), 50)
        self.assertEqual([round(c["mile"], 3) for c in cps], [0, 50, 100])


class Ranking(SimpleTestCase):
    def _route(self, name, duration, severe=0, high=0, no_travel=0, avg=0.0):
        return {
            "name": name,
            "duration_h": duration,
            "avg_risk": avg,
            "miles_by_risk": {
                "Low": 100, "Moderate": 0, "High": high, "Severe": severe, "No Travel": no_travel,
            },
        }

    def test_priority_order(self):
        fast_but_severe = self._route("A", 5, severe=20)
        slow_but_high = self._route("B", 7, high=50)
        slowest_clean = self._route("C", 8)
        ranked = sorted([fast_but_severe, slow_but_high, slowest_clean], key=planner._rank_key)
        self.assertEqual([r["name"] for r in ranked], ["C", "B", "A"])

    def test_no_travel_always_last(self):
        blocked = self._route("A", 3, no_travel=5)
        risky = self._route("B", 9, severe=100)
        ranked = sorted([blocked, risky], key=planner._rank_key)
        self.assertEqual(ranked[0]["name"], "B")

    def test_time_breaks_ties(self):
        ranked = sorted([self._route("A", 6), self._route("B", 5)], key=planner._rank_key)
        self.assertEqual(ranked[0]["name"], "B")


class ScoreRoute(SimpleTestCase):
    def test_eta_drives_weather_lookup_and_risk_miles(self):
        departure = datetime(2027, 1, 5, 6, 0, tzinfo=timezone.utc)
        route = straight_route(100)

        def fake_at(forecast, point, when):
            # Windy from 7:30 onward, i.e. from mile 75 at 50 mph.
            windy = when >= departure + timedelta(hours=1.5)
            return {"wind_mph": 40 if windy else 5, "rain_in_hr": 0, "snow_in_hr": 0}

        with patch.object(planner.weather, "at", side_effect=fake_at):
            scored = planner._score_route(route, 25, departure, {}, load_lb=45_000)

        risks = [c["risk_label"] for c in scored["checkpoints"]]
        self.assertEqual(risks, ["Low", "Low", "Low", "Severe", "Severe"])
        self.assertEqual(scored["miles_by_risk"]["Severe"], 50)
        self.assertEqual(scored["miles_by_risk"]["Low"], 50)
