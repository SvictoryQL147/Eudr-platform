from shapely.geometry import Polygon

from app.config import Settings
from app.services.rules.base import Finding
from app.services.rules.context import AssessmentContext


def missing_geolocation(ctx: AssessmentContext, settings: Settings) -> list[Finding]:
    return [
        Finding(
            rule_id="farm.missing_geolocation",
            severity="critical",
            title="Farm has no recorded geolocation",
            message=f"Farm {farm.id} has no polygon on file.",
            remediation="Send a field agent to map this farm's boundary before it can ship.",
            entity_type="farm",
            entity_id=farm.id,
        )
        for farm in ctx.farms.values()
        if not farm.has_geolocation
    ]


def invalid_polygon_geometry(ctx: AssessmentContext, settings: Settings) -> list[Finding]:
    return [
        Finding(
            rule_id="farm.invalid_polygon_geometry",
            severity="high",
            title="Farm polygon is self-intersecting or degenerate",
            message=f"Farm {farm.id}'s recorded boundary is not a valid simple polygon.",
            remediation="Re-map this farm's boundary — the current polygon crosses itself.",
            entity_type="farm",
            entity_id=farm.id,
        )
        for farm in ctx.farms.values()
        if farm.has_geolocation and not farm.polygon_is_valid
    ]


def implausible_polygon_area(ctx: AssessmentContext, settings: Settings) -> list[Finding]:
    findings = []
    for farm in ctx.farms.values():
        if farm.polygon_area_hectares is None:
            continue
        if farm.polygon_area_hectares < settings.min_plausible_farm_hectares:
            findings.append(
                Finding(
                    rule_id="farm.implausible_polygon_area",
                    severity="medium",
                    title="Farm area implausibly small",
                    message=(
                        f"Farm {farm.id} is recorded at {farm.polygon_area_hectares:.3f} ha, "
                        f"below the {settings.min_plausible_farm_hectares} ha floor."
                    ),
                    remediation="Confirm the mapped boundary actually covers the full plot.",
                    entity_type="farm",
                    entity_id=farm.id,
                )
            )
        elif farm.polygon_area_hectares > settings.max_plausible_farm_hectares:
            findings.append(
                Finding(
                    rule_id="farm.implausible_polygon_area",
                    severity="medium",
                    title="Farm area implausibly large for a smallholder plot",
                    message=(
                        f"Farm {farm.id} is recorded at {farm.polygon_area_hectares:.1f} ha, "
                        f"above the {settings.max_plausible_farm_hectares} ha ceiling."
                    ),
                    remediation="Verify this isn't several plots merged into one boundary by mistake.",
                    entity_type="farm",
                    entity_id=farm.id,
                )
            )
    return findings


def _shape(farm) -> Polygon:
    return Polygon([(lon, lat) for lat, lon in farm.polygon_coords]).buffer(0)


def _overlap_finding(farm_id: str, other_id: str, ratio: float, other_outside: bool) -> Finding:
    where = " (a farm that is not in this shipment)" if other_outside else ""
    return Finding(
        rule_id="farm.duplicate_farm_geometry",
        severity="critical",
        title="Farm boundary overlaps another registered farm",
        message=(
            f"Farm {farm_id} overlaps farm {other_id}{where}: the shared area is "
            f"{ratio:.0%} of the smaller plot."
        ),
        remediation=(
            "Confirm these are two distinct plots, not the same plot "
            "registered under two farms."
        ),
        entity_type="farm",
        entity_id=farm_id,
    )


def duplicate_farm_geometry(ctx: AssessmentContext, settings: Settings) -> list[Finding]:
    """Flags farms whose boundaries substantially overlap — the same
    physical plot registered twice (by different agents, or the same
    farmer under two identities) inflates traceable volume without any
    real production behind it.

    Compares each shipment farm with the other shipment farms AND with
    every other mapped farm in the organization that touches it
    (ctx.neighbour_farms, found with PostGIS), so a duplicate is caught even
    when only one copy is in this shipment.

    Overlap is measured against the SMALLER plot (shared area / smaller
    area). Shared / combined area would miss a small plot drawn inside a big
    one: 1 ha inside 10 ha scores only 0.1 that way. Areas are computed on
    raw lat/lon; both shapes sit in the same place, so the projection
    distortion mostly cancels in the ratio."""
    findings: list[Finding] = []
    farms_with_geo = [
        f for f in ctx.farms.values() if f.polygon_coords and len(f.polygon_coords) >= 3
    ]
    neighbours = [
        f for fid, f in ctx.neighbour_farms.items()
        if fid not in ctx.farms and f.polygon_coords and len(f.polygon_coords) >= 3
    ]
    shapes = {f.id: _shape(f) for f in farms_with_geo + neighbours}

    def ratio(a_id: str, b_id: str) -> float:
        a, b = shapes[a_id], shapes[b_id]
        smaller = min(a.area, b.area)
        if smaller == 0:
            return 0.0
        return a.intersection(b).area / smaller

    threshold = settings.farm_overlap_area_ratio_threshold
    for i in range(len(farms_with_geo)):
        for j in range(i + 1, len(farms_with_geo)):
            a, b = farms_with_geo[i], farms_with_geo[j]
            r = ratio(a.id, b.id)
            if r > threshold:
                findings.append(_overlap_finding(a.id, b.id, r, False))
                findings.append(_overlap_finding(b.id, a.id, r, False))
    for a in farms_with_geo:
        for n in neighbours:
            r = ratio(a.id, n.id)
            if r > threshold:
                findings.append(_overlap_finding(a.id, n.id, r, True))
    return findings


def missing_farmer_link(ctx: AssessmentContext, settings: Settings) -> list[Finding]:
    return [
        Finding(
            rule_id="farm.missing_farmer_link",
            severity="high",
            title="Farm has no linked farmer identity",
            message=f"Farm {farm.id} is not linked to any farmer record.",
            remediation="Link this farm to the farmer who owns/works it.",
            entity_type="farm",
            entity_id=farm.id,
        )
        for farm in ctx.farms.values()
        if farm.farmer_id is None
    ]


RULES = [
    missing_geolocation,
    invalid_polygon_geometry,
    implausible_polygon_area,
    duplicate_farm_geometry,
    missing_farmer_link,
]
