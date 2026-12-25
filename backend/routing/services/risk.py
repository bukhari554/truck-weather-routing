"""Weather risk classification for a single checkpoint.

Thresholds come straight from the assessment brief. Each condition is
classified on its own, the worst one wins, and then the load rules can
push the result higher (never lower).
"""

from dataclasses import dataclass
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self):
        return self.name.replace("_", " ").title()


# Lower bounds of Moderate, High, Severe and No Travel for each condition.
# Wind uses ">= bound"; rain and snow use the brief's ranges, where the top
# band is strictly greater than the last value (e.g. rain > 1.00 in/hr).
WIND_MPH = (25, 35, 45, 55)
RAIN_IN_HR = (0.10, 0.25, 0.50, 1.00)
SNOW_IN_HR = (0.5, 1.0, 2.0, 3.0)


def _band(value, bounds, strict_top):
    """Return the Risk band for value given four ascending bounds."""
    if value is None:
        return Risk.LOW
    moderate, high, severe, no_travel = bounds
    if (value > no_travel) if strict_top else (value >= no_travel):
        return Risk.NO_TRAVEL
    if value >= severe:
        return Risk.SEVERE
    if value >= high:
        return Risk.HIGH
    if value >= moderate:
        return Risk.MODERATE
    return Risk.LOW


def wind_risk(mph):
    return _band(mph, WIND_MPH, strict_top=False)


def rain_risk(in_per_hr):
    return _band(in_per_hr, RAIN_IN_HR, strict_top=True)


def snow_risk(in_per_hr):
    return _band(in_per_hr, SNOW_IN_HR, strict_top=True)


def apply_load_rules(risk, wind_mph, load_lb):
    """Heavier loads are less stable in strong wind."""
    if wind_mph is None:
        return risk
    if wind_mph >= 55:
        return Risk.NO_TRAVEL
    if 45 <= wind_mph < 55 and load_lb > 30_000:
        return Risk.NO_TRAVEL
    if 35 <= wind_mph < 45 and load_lb > 40_000:
        return max(risk, Risk.SEVERE)
    return risk


@dataclass(frozen=True)
class Assessment:
    risk: Risk
    reason: str


def assess(wind_mph, rain_in_hr, snow_in_hr, load_lb):
    parts = {
        "wind": wind_risk(wind_mph),
        "rain": rain_risk(rain_in_hr),
        "snow": snow_risk(snow_in_hr),
    }
    driver, base = max(parts.items(), key=lambda kv: kv[1])
    final = apply_load_rules(base, wind_mph, load_lb)

    if final == Risk.LOW:
        reason = "Clear conditions"
    elif final > base:
        reason = f"Wind {wind_mph:.0f} mph with {load_lb:,.0f} lb load"
    else:
        reason = f"{driver.title()} is {base.label.lower()}"
    return Assessment(final, reason)


def heat_score(wind_mph, rain_in_hr, snow_in_hr):
    """Continuous 0..1 score for the heatmap: how close any condition is to No Travel."""
    w = (wind_mph or 0) / WIND_MPH[-1]
    r = (rain_in_hr or 0) / RAIN_IN_HR[-1]
    s = (snow_in_hr or 0) / SNOW_IN_HR[-1]
    return round(min(1.0, max(w, r, s)), 3)
