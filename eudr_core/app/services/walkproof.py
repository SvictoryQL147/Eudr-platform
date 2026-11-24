"""
WalkProof: did someone physically walk this farm's boundary?

A field agent walks the plot's edge with a phone recording GPS. This module
checks that walk against the boundary drawn in Ala Trace and returns a
verdict: verified, partial, failed or needs_review.

Two kinds of check:

1. Geometry (from the WalkProof service's boundary_verification.py):
   - overlap_ratio: shared area / combined area of the walked loop and the
     drawn plot. Catches a plot drawn bigger, smaller or shifted.
   - closure_gap_m: distance between where the walk started and ended.
     A real loop ends close to where it began.
   - mean_deviation_m: average distance from the walked points to the
     drawn edge. Catches a walk that cut across the middle.
   - perimeter_coverage: share of the drawn edge that the walk came within
     a few metres of. Catches a small loop walked in one corner.

2. Was it really walked (phone-only, no video, no GPU):
   - timestamps present, in order, without long gaps
   - walking speed realistic: no driving, no jumps across the map
   - GPS accuracy good enough (cocoa canopy degrades it; poor accuracy
     goes to a person instead of an automatic verdict)
   - the phone's "mock location" setting off, when the app reports it
   - step count matches the distance, when the app reports it

All distances are in local metres (equirectangular tangent plane, as in
WalkProof's geo_alignment.py), accurate well under a metre at farm scale.

This is deliberately separate from the readiness rules: a walk result is
shown on the farm and in the evidence pack, but never changes the score.
The video + 3D step from the WalkProof service can later supply the walked
path for the same check.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from datetime import datetime

from shapely.geometry import LineString, Point, Polygon

EARTH_RADIUS_M = 6_371_000.0


@dataclass
class WalkSettings:
    verified_overlap_ratio: float = 0.85
    partial_overlap_ratio: float = 0.60
    max_closure_gap_m: float = 15.0
    min_perimeter_coverage: float = 0.80
    coverage_tolerance_m: float = 15.0
    min_points: int = 20
    min_duration_s: float = 60.0
    max_gap_s: float = 120.0
    max_walking_speed_mps: float = 3.0  # brisk walk / light jog
    max_fast_segment_share: float = 0.10  # GPS jitter allowance
    jump_speed_mps: float = 15.0  # a vehicle, or a spoofed jump
    max_median_accuracy_m: float = 15.0


@dataclass
class TrackPoint:
    lat: float
    lon: float
    t: datetime | None = None
    accuracy_m: float | None = None


@dataclass
class WalkCheck:
    id: str
    label: str
    status: str  # "pass" | "warn" | "fail"
    detail: str


@dataclass
class WalkResult:
    verdict: str  # "verified" | "partial" | "failed" | "needs_review"
    summary: str
    overlap_ratio: float
    closure_gap_m: float
    mean_deviation_m: float
    perimeter_coverage: float
    walked_distance_m: float
    duration_s: float | None
    median_accuracy_m: float | None
    checks: list[WalkCheck] = field(default_factory=list)


def latlon_to_local_xy(lat: float, lon: float, ref_lat: float, ref_lon: float) -> tuple[float, float]:
    ref = math.radians(ref_lat)
    return (
        math.radians(lon - ref_lon) * EARTH_RADIUS_M * math.cos(ref),
        math.radians(lat - ref_lat) * EARTH_RADIUS_M,
    )


def _dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def verify_walk(
    track: list[TrackPoint],
    boundary_latlon: list[tuple[float, float]],
    settings: WalkSettings | None = None,
    mock_location: bool | None = None,
    step_count: int | None = None,
) -> WalkResult:
    s = settings or WalkSettings()
    if len(boundary_latlon) < 3:
        raise ValueError("The farm's boundary needs at least 3 points")
    if len(track) < 3:
        raise ValueError("The walk needs at least 3 GPS points")

    ref_lat, ref_lon = boundary_latlon[0]
    walked = [latlon_to_local_xy(p.lat, p.lon, ref_lat, ref_lon) for p in track]
    drawn = [latlon_to_local_xy(lat, lon, ref_lat, ref_lon) for lat, lon in boundary_latlon]
    checks: list[WalkCheck] = []

    # --- geometry --------------------------------------------------------
    walked_poly = Polygon(walked).buffer(0)
    drawn_poly = Polygon(drawn).buffer(0)
    union = walked_poly.union(drawn_poly).area
    overlap = walked_poly.intersection(drawn_poly).area / union if union > 0 else 0.0
    closure_gap = _dist(walked[0], walked[-1])
    edge = Polygon(drawn).exterior
    mean_dev = sum(edge.distance(Point(p)) for p in walked) / len(walked)

    # share of the drawn edge, sampled every ~2 m, that the walk passed near
    walk_line = LineString(walked)
    samples = max(20, int(edge.length / 2))
    near = sum(
        1 for i in range(samples) if walk_line.distance(edge.interpolate(i / samples, normalized=True)) <= s.coverage_tolerance_m
    )
    coverage = near / samples
    walked_distance = walk_line.length

    # --- was it really walked -------------------------------------------
    if len(track) < s.min_points:
        checks.append(WalkCheck("points", "Enough GPS points", "fail",
                                f"Only {len(track)} points; a real walk records at least {s.min_points}."))
    else:
        checks.append(WalkCheck("points", "Enough GPS points", "pass", f"{len(track)} points recorded."))

    times = [p.t for p in track]
    duration: float | None = None
    if any(t is None for t in times):
        checks.append(WalkCheck("timestamps", "Timestamps on every point", "warn",
                                "Some points have no time, so walking speed can't be checked. "
                                "A track drawn on a computer looks like this."))
    else:
        steps = [(times[i + 1] - times[i]).total_seconds() for i in range(len(times) - 1)]
        duration = (times[-1] - times[0]).total_seconds()
        if any(d <= 0 for d in steps):
            checks.append(WalkCheck("timestamps", "Timestamps in order", "fail",
                                    "Some points have the same or an earlier time than the point before."))
        else:
            checks.append(WalkCheck("timestamps", "Timestamps in order", "pass", "Every point is later than the last."))
            longest_gap = max(steps)
            if longest_gap > s.max_gap_s:
                checks.append(WalkCheck("gaps", "No long gaps", "warn",
                                        f"The phone stopped recording for {longest_gap:.0f} s at one point."))
            else:
                checks.append(WalkCheck("gaps", "No long gaps", "pass", f"Longest gap {longest_gap:.0f} s."))

            if duration < s.min_duration_s:
                checks.append(WalkCheck("duration", "Plausible walking time", "fail",
                                        f"The whole walk took {duration:.0f} s, too fast to walk a boundary."))
            else:
                checks.append(WalkCheck("duration", "Plausible walking time", "pass",
                                        f"{duration / 60:.1f} minutes for {walked_distance:.0f} m."))

            speeds = [_dist(walked[i], walked[i + 1]) / steps[i] for i in range(len(steps))]
            jumps = sum(1 for v in speeds if v > s.jump_speed_mps)
            fast = sum(1 for v in speeds if v > s.max_walking_speed_mps)
            if jumps:
                checks.append(WalkCheck("speed", "Walking speed", "fail",
                                        f"{jumps} jump(s) faster than {s.jump_speed_mps * 3.6:.0f} km/h: a vehicle or a faked location."))
            elif fast / len(speeds) > s.max_fast_segment_share:
                checks.append(WalkCheck("speed", "Walking speed", "warn",
                                        f"{fast / len(speeds):.0%} of the walk was faster than walking pace."))
            else:
                checks.append(WalkCheck("speed", "Walking speed", "pass",
                                        f"Median {statistics.median(speeds) * 3.6:.1f} km/h."))

    accuracies = [p.accuracy_m for p in track if p.accuracy_m is not None]
    median_acc = statistics.median(accuracies) if accuracies else None
    if median_acc is None:
        checks.append(WalkCheck("accuracy", "GPS accuracy", "warn", "The phone didn't report GPS accuracy."))
    elif median_acc > s.max_median_accuracy_m:
        checks.append(WalkCheck("accuracy", "GPS accuracy", "warn",
                                f"Typical accuracy {median_acc:.0f} m (often from heavy canopy). Too rough to judge automatically."))
    else:
        checks.append(WalkCheck("accuracy", "GPS accuracy", "pass", f"Typical accuracy {median_acc:.0f} m."))

    if mock_location is True:
        checks.append(WalkCheck("mock_location", "Real location (not faked)", "fail",
                                "The phone's mock-location setting was on during the walk."))
    elif mock_location is False:
        checks.append(WalkCheck("mock_location", "Real location (not faked)", "pass", "Mock location was off."))

    if step_count is not None and walked_distance > 0:
        stride = walked_distance / step_count if step_count > 0 else float("inf")
        if 0.3 <= stride <= 1.2:
            checks.append(WalkCheck("steps", "Steps match distance", "pass",
                                    f"{step_count} steps for {walked_distance:.0f} m."))
        else:
            checks.append(WalkCheck("steps", "Steps match distance", "fail",
                                    f"{step_count} steps for {walked_distance:.0f} m doesn't match walking."))

    # --- geometry checks, shown with the others --------------------------
    checks.append(WalkCheck("overlap", "Walk matches the drawn plot",
                            "pass" if overlap >= s.verified_overlap_ratio else ("warn" if overlap >= s.partial_overlap_ratio else "fail"),
                            f"{overlap:.0%} overlap between the walked loop and the drawn boundary."))
    checks.append(WalkCheck("coverage", "Whole edge walked",
                            "pass" if coverage >= s.min_perimeter_coverage else "warn",
                            f"The walk passed within {s.coverage_tolerance_m:.0f} m of {coverage:.0%} of the drawn edge."))
    checks.append(WalkCheck("closure", "Walk ends where it started",
                            "pass" if closure_gap <= s.max_closure_gap_m else "warn",
                            f"Start and end are {closure_gap:.0f} m apart."))

    # --- verdict --------------------------------------------------------
    trust_fail = [c for c in checks if c.status == "fail" and c.id not in ("overlap",)]
    trust_warn = [c for c in checks if c.status == "warn" and c.id in ("timestamps", "gaps", "speed", "accuracy")]
    geometry_ok = overlap >= s.verified_overlap_ratio and closure_gap <= s.max_closure_gap_m and coverage >= s.min_perimeter_coverage

    if trust_fail:
        verdict, summary = "failed", "The walk doesn't look genuine: " + trust_fail[0].detail
    elif trust_warn:
        verdict, summary = "needs_review", "A person should look at this walk: " + trust_warn[0].detail
    elif geometry_ok:
        verdict, summary = "verified", "The boundary was walked and matches the drawn plot."
    elif overlap >= s.partial_overlap_ratio:
        verdict, summary = "partial", "The walk only partly matches the drawn plot. Redraw the boundary or walk it again."
    else:
        verdict, summary = "failed", "The walked loop doesn't match the drawn plot."

    return WalkResult(
        verdict=verdict,
        summary=summary,
        overlap_ratio=round(overlap, 4),
        closure_gap_m=round(closure_gap, 1),
        mean_deviation_m=round(mean_dev, 1),
        perimeter_coverage=round(coverage, 4),
        walked_distance_m=round(walked_distance, 1),
        duration_s=round(duration, 1) if duration is not None else None,
        median_accuracy_m=round(median_acc, 1) if median_acc is not None else None,
        checks=checks,
    )
