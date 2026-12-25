from django.test import SimpleTestCase

from routing.services.risk import Risk, apply_load_rules, assess, rain_risk, snow_risk, wind_risk


class WindThresholds(SimpleTestCase):
    def test_bands(self):
        cases = [
            (0, Risk.LOW), (24.9, Risk.LOW), (25, Risk.MODERATE), (34.9, Risk.MODERATE),
            (35, Risk.HIGH), (44.9, Risk.HIGH), (45, Risk.SEVERE), (54.9, Risk.SEVERE),
            (55, Risk.NO_TRAVEL), (80, Risk.NO_TRAVEL),
        ]
        for mph, expected in cases:
            with self.subTest(mph=mph):
                self.assertEqual(wind_risk(mph), expected)


class RainThresholds(SimpleTestCase):
    def test_bands(self):
        cases = [
            (0.09, Risk.LOW), (0.10, Risk.MODERATE), (0.25, Risk.HIGH), (0.50, Risk.SEVERE),
            (1.00, Risk.SEVERE), (1.01, Risk.NO_TRAVEL),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(rain_risk(value), expected)


class SnowThresholds(SimpleTestCase):
    def test_bands(self):
        cases = [
            (0.4, Risk.LOW), (0.5, Risk.MODERATE), (1.0, Risk.HIGH), (2.0, Risk.SEVERE),
            (3.0, Risk.SEVERE), (3.1, Risk.NO_TRAVEL),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(snow_risk(value), expected)


class LoadRules(SimpleTestCase):
    def test_extreme_wind_stops_any_load(self):
        self.assertEqual(apply_load_rules(Risk.NO_TRAVEL, 55, 0), Risk.NO_TRAVEL)

    def test_severe_wind_with_heavy_load(self):
        self.assertEqual(apply_load_rules(Risk.SEVERE, 50, 30_001), Risk.NO_TRAVEL)
        self.assertEqual(apply_load_rules(Risk.SEVERE, 50, 30_000), Risk.SEVERE)

    def test_high_wind_with_very_heavy_load(self):
        self.assertEqual(apply_load_rules(Risk.HIGH, 40, 40_001), Risk.SEVERE)
        self.assertEqual(apply_load_rules(Risk.HIGH, 40, 40_000), Risk.HIGH)

    def test_never_lowers_risk(self):
        # Heavy rain stays No Travel even though the wind rule only says Severe.
        self.assertEqual(apply_load_rules(Risk.NO_TRAVEL, 40, 45_000), Risk.NO_TRAVEL)


class Assess(SimpleTestCase):
    def test_worst_condition_wins(self):
        result = assess(wind_mph=10, rain_in_hr=0.3, snow_in_hr=1.5, load_lb=10_000)
        self.assertEqual(result.risk, Risk.HIGH)

    def test_load_rule_reason(self):
        result = assess(wind_mph=47, rain_in_hr=0, snow_in_hr=0, load_lb=36_000)
        self.assertEqual(result.risk, Risk.NO_TRAVEL)
        self.assertIn("load", result.reason)

    def test_missing_values_are_low(self):
        self.assertEqual(assess(None, None, None, 20_000).risk, Risk.LOW)
